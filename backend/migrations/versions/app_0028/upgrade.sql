CREATE TABLE app.decision_receipts (
 organization_id uuid NOT NULL, case_id uuid NOT NULL, decision_id uuid NOT NULL,
 receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object'),
 PRIMARY KEY(organization_id,case_id,decision_id),
 FOREIGN KEY(organization_id,case_id,decision_id) REFERENCES app.case_decisions(organization_id,case_id,id)
);
CREATE TABLE app.decision_request_targets (
 organization_id uuid NOT NULL, case_id uuid NOT NULL, decision_id uuid NOT NULL,
 issue_id uuid NOT NULL, observation_id uuid NOT NULL,
 PRIMARY KEY(organization_id,case_id,decision_id,issue_id),
 FOREIGN KEY(organization_id,case_id,decision_id) REFERENCES app.case_decisions(organization_id,case_id,id),
 FOREIGN KEY(organization_id,case_id,issue_id,observation_id) REFERENCES app.issue_observations(organization_id,case_id,issue_id,id)
);
CREATE TABLE app.decision_resolution_bases (
 organization_id uuid NOT NULL, case_id uuid NOT NULL, decision_id uuid NOT NULL,
 issue_id uuid NOT NULL, observation_id uuid NOT NULL, basis jsonb NOT NULL,
 PRIMARY KEY(organization_id,case_id,decision_id,issue_id),
 FOREIGN KEY(organization_id,case_id,decision_id) REFERENCES app.case_decisions(organization_id,case_id,id),
 FOREIGN KEY(organization_id,case_id,issue_id,observation_id) REFERENCES app.issue_observations(organization_id,case_id,issue_id,id)
);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['decision_receipts','decision_request_targets','decision_resolution_bases'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY owner_read ON app.%I FOR SELECT TO xs_app USING(app.member_access(organization_id))',t);
  EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING(true) WITH CHECK(true)',t);
  EXECUTE format('GRANT SELECT ON app.%I TO xs_app',t);
  EXECUTE format('GRANT SELECT,INSERT ON app.%I TO xs_gate',t);
  EXECUTE format('CREATE TRIGGER immutable_decision BEFORE UPDATE OR DELETE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite()',t);
 END LOOP;
END $$;
GRANT INSERT ON app.case_decisions,app.decision_scopes,app.decision_evidence TO xs_gate;

-- Resolve provenance recursively to stable evidence rather than run-local IDs.
CREATE FUNCTION app.decision_lineage(p_nodes jsonb,p_key text,p_seen text[] DEFAULT '{}') RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog,app AS $$
DECLARE n jsonb; parents jsonb;
BEGIN
 IF p_key=ANY(p_seen) OR cardinality(p_seen)>128 THEN RETURN NULL; END IF;
 SELECT value INTO n FROM jsonb_array_elements(p_nodes) WHERE value->>'id'=p_key;
 IF n IS NULL THEN RETURN NULL; END IF;
 SELECT jsonb_agg(v ORDER BY v::text) INTO parents FROM (
  SELECT app.decision_lineage(p_nodes,value,p_seen||p_key) v FROM jsonb_array_elements_text(coalesce(n->'parents','[]'))
 ) q;
 IF parents @> '[null]'::jsonb THEN RETURN NULL; END IF;
 RETURN jsonb_build_object('kind',n->'kind','citation',n->'citation','authority_id',n->'authority_id','value',n->'value','parents',coalesce(parents,'[]'));
END $$;

CREATE FUNCTION app.decision_basis(p_check jsonb,p_payload jsonb,p_envelope jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog,app AS $$
DECLARE lineage jsonb;
BEGIN
 SELECT jsonb_agg(v ORDER BY v::text) INTO lineage FROM (
 SELECT app.decision_lineage(p_payload->'provenance',value) v FROM jsonb_array_elements_text(p_check->'provenance_ids')) q;
 IF lineage IS NULL OR lineage @> '[null]'::jsonb OR p_envelope->'request'->'configuration'->>'definition_fingerprint' IS NULL OR p_payload->'versions'->>'rule' IS NULL THEN RETURN NULL; END IF;
 RETURN jsonb_build_object('version','decision-scope-v1','rule',p_envelope->'request'->'configuration'->'definition_fingerprint','rule_version',p_payload->'versions'->'rule',
 'check',jsonb_build_object('scope',p_check->'scope','subject',p_check->'subject','check_type',p_check->'check_type','compared',p_check->'compared','issue_category',p_check->'issue_category','tolerance',p_check->'tolerance'),
 'codes',coalesce((SELECT jsonb_agg(value ORDER BY value::text) FROM jsonb_array_elements(p_check->'codes')),'[]'),
 'participants',(SELECT jsonb_agg(value ORDER BY value::text) FROM jsonb_array_elements(p_check->'participants')),'lineage',lineage);
END $$;

-- Private evaluator is also used at result promotion. Accepted transport
-- completeness is checked before any reviewer disposition can discharge a gate.
CREATE FUNCTION app.decision_evaluation(p_org uuid,p_case uuid,p_result uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE a app.analysis_results; env jsonb; item jsonb; v_basis jsonb; resolved boolean; eligible boolean;
 scope jsonb; scopes jsonb:='[]'; blocked integer:=0; n integer:=0; discharged text[]:='{}'; code text; oid uuid; iid uuid;
BEGIN
 SELECT * INTO a FROM app.analysis_results WHERE organization_id=p_org AND case_id=p_case AND id=p_result;
 SELECT payload INTO env FROM app.sync_envelopes WHERE request_id=a.request_id;
 IF env IS NULL OR NOT coalesce(app.business_complete(a.payload,env),false) THEN
  RETURN jsonb_build_object('items','[]'::jsonb,'blocker_count',1,'can_close',false);
 END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(a.payload->'checks') WHERE EXISTS(
 SELECT 1 FROM jsonb_array_elements(value->'participants') pt WHERE pt->>'case_id'=p_case::text) LOOP
  n:=n+1;
  IF item->>'execution_state'='completed' AND item->>'result'='pass' THEN CONTINUE; END IF;
  iid:=NULL; oid:=NULL;
  SELECT o.issue_id,o.id INTO iid,oid FROM app.issue_observations o JOIN app.check_results ck ON ck.organization_id=o.organization_id AND ck.id=o.check_result_id
   WHERE o.organization_id=p_org AND o.case_id=p_case AND ck.result_id=p_result AND ck.canonical_check_id=(item->>'id')::uuid;
  v_basis:=app.decision_basis(item,a.payload,env);
  eligible:=item->>'execution_state'='completed' AND item->>'result'='fail' AND item->>'issue_category'='business' AND iid IS NOT NULL AND v_basis IS NOT NULL;
  IF eligible AND item->>'check_type'='duplicate_detection' THEN
   eligible:=coalesce(length(item->'compared'->>'candidate_case_ids')>0,false) AND NOT EXISTS(
    SELECT 1 FROM unnest(string_to_array(item->'compared'->>'candidate_case_ids',',')) candidate
    WHERE NOT EXISTS(SELECT 1 FROM jsonb_array_elements(env->'context'->'registry') r WHERE r->>'case_id'=candidate AND r->>'rejected_at' IS NOT NULL AND r->'rejection'->>'disposition_id' IS NOT NULL));
  END IF;
  resolved:=eligible AND EXISTS(SELECT 1 FROM app.decision_resolution_bases r WHERE r.organization_id=p_org AND r.case_id=p_case AND r.issue_id=iid AND r.basis=v_basis);
  IF resolved THEN discharged:=discharged||((item->>'check_type')||':'||(item->>'subject')); ELSE blocked:=blocked+1; END IF;
  IF oid IS NOT NULL THEN
   scope:=jsonb_build_object('issue_id',iid,'observation_id',oid,'check_type',item->>'check_type','category',coalesce(item->>'issue_category','input'),'eligible',eligible AND NOT resolved,'resolved',resolved,'blocked_reason',CASE WHEN resolved OR eligible THEN NULL ELSE 'required_evidence_or_scope' END);
   scopes:=scopes||jsonb_build_array(scope);
  END IF;
 END LOOP;
 FOR code IN SELECT value FROM jsonb_array_elements_text(a.payload->'blockers'->p_case::text) LOOP
  IF NOT code=ANY(discharged) AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(a.payload->'checks') x WHERE (x->>'check_type')||':'||(x->>'subject')=code AND EXISTS(SELECT 1 FROM jsonb_array_elements(x->'participants') pt WHERE pt->>'case_id'=p_case::text)) THEN blocked:=blocked+1; END IF;
 END LOOP;
 RETURN jsonb_build_object('items',scopes,'blocker_count',blocked,'can_close',blocked=0 AND n>0);
END $$;

CREATE FUNCTION app.owner_decision_context(p_org uuid,p_case uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE c app.cases; e jsonb; fresh boolean; g bigint;
BEGIN
 IF NOT app.member_access(p_org,false) OR NOT EXISTS(SELECT 1 FROM app.memberships WHERE organization_id=p_org AND user_id=app.context_uuid('xsyncrai.user_id') AND role='owner' AND revoked_at IS NULL) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 SELECT * INTO c FROM app.cases WHERE organization_id=p_org AND id=p_case;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 SELECT context_generation INTO g FROM app.batches WHERE organization_id=p_org AND id=c.batch_id;
 fresh:=c.accepted_result_id IS NOT NULL AND app.business_current(p_org,p_case);
 e:=app.decision_evaluation(p_org,p_case,c.accepted_result_id);
 RETURN e||jsonb_build_object('case_id',p_case,'case_version',c.version::text,'input_revision',c.input_revision::text,'batch_context_generation',g::text,'accepted_result_id',c.accepted_result_id,
 'analysis_freshness',CASE WHEN c.accepted_result_id IS NULL THEN NULL WHEN fresh THEN 'current' ELSE 'stale' END,
 'can_resolve',c.rejected_at IS NULL AND fresh AND c.last_accepted_outcome='awaiting_review' AND EXISTS(SELECT 1 FROM jsonb_array_elements(e->'items') x WHERE (x->>'eligible')::boolean),
 'can_reject',c.rejected_at IS NULL,'can_request_more',coalesce(c.rejected_at IS NULL AND c.last_accepted_outcome='awaiting_review',false));
END $$;

CREATE FUNCTION app.publish_owner_decision(p_org uuid,p_case uuid,p_cmd jsonb,p_fingerprint text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE c app.cases; prior app.case_decisions; actor uuid; did uuid:=gen_random_uuid(); j jsonb; ctx jsonb; scope jsonb; ob app.issue_observations; v_checkrow app.check_results; a app.analysis_results; env jsonb; basis jsonb; pid uuid; docs uuid[]; stamp timestamptz:=clock_timestamp(); result jsonb; outcome text; fresh boolean;
BEGIN
 j:=app.lock_case_correction(p_org,p_case);
 IF j ? 'error' THEN RETURN j; END IF;
 SELECT * INTO c FROM app.cases WHERE organization_id=p_org AND id=p_case;
 actor:=app.context_uuid('xsyncrai.user_id');
 SELECT * INTO prior FROM app.case_decisions WHERE organization_id=p_org AND case_id=p_case AND idempotency_key=p_cmd->>'idempotency_key';
 IF FOUND THEN
  IF prior.payload_fingerprint<>p_fingerprint THEN RETURN jsonb_build_object('error','idempotency_conflict'); END IF;
  SELECT receipt INTO result FROM app.decision_receipts WHERE organization_id=p_org AND case_id=p_case AND decision_id=prior.id;
  IF result IS NULL THEN RETURN jsonb_build_object('error','idempotency_conflict'); END IF;
  RETURN result;
 END IF;
 IF c.version::text<>p_cmd->>'expected_case_version' THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
 IF c.rejected_at IS NOT NULL THEN RETURN jsonb_build_object('error','case_not_editable'); END IF;
 IF p_cmd->>'kind' NOT IN ('resolve','reject','request_more') OR length(btrim(p_cmd->>'rationale')) NOT BETWEEN 12 AND 4096 OR length(btrim(p_cmd->>'authority_basis')) NOT BETWEEN 1 AND 4096 OR jsonb_array_length(p_cmd->'scopes')>100 OR jsonb_array_length(p_cmd->'provenance_ids')>32 THEN RAISE EXCEPTION 'invalid command' USING ERRCODE='22023'; END IF;
 ctx:=app.owner_decision_context(p_org,p_case);
 IF p_cmd->>'kind'='resolve' AND ctx->>'analysis_freshness' IS DISTINCT FROM 'current' THEN RETURN jsonb_build_object('error','stale_analysis'); END IF;
 IF p_cmd->>'kind'='resolve' AND (NOT (ctx->>'can_resolve')::boolean OR jsonb_array_length(p_cmd->'scopes')=0) OR p_cmd->>'kind'='request_more' AND NOT (ctx->>'can_request_more')::boolean OR p_cmd->>'kind'='reject' AND jsonb_array_length(p_cmd->'scopes')<>0 THEN RETURN jsonb_build_object('error','decision_blocked'); END IF;
 FOR scope IN SELECT value FROM jsonb_array_elements(p_cmd->'scopes') LOOP
  IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(ctx->'items') x WHERE x->>'issue_id'=scope->>'issue_id' AND x->>'observation_id'=scope->>'observation_id' AND (p_cmd->>'kind'<>'resolve' OR (x->>'eligible')::boolean)) THEN RETURN jsonb_build_object('error','invalid_decision_scope'); END IF;
 END LOOP;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements_text(p_cmd->'provenance_ids') x WHERE NOT EXISTS(
  SELECT 1 FROM app.field_provenance p WHERE p.organization_id=p_org AND p.id=x::uuid AND p.document_id IS NOT NULL AND (
   EXISTS(SELECT 1 FROM app.check_results selected WHERE selected.organization_id=p_org AND selected.case_id=p_case AND selected.result_id=c.accepted_result_id
    AND (p.check_result_id=selected.id OR p.shared_check_id=selected.canonical_check_id)
    AND (p_cmd->>'kind'<>'resolve' OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_cmd->'scopes') chosen JOIN app.issue_observations observation ON observation.organization_id=p_org AND observation.case_id=p_case AND observation.id=(chosen->>'observation_id')::uuid WHERE observation.check_result_id=selected.id)))
   OR (p_cmd->>'kind'<>'resolve' AND EXISTS(SELECT 1 FROM app.case_revisions r WHERE r.organization_id=p_org AND r.case_id=p_case AND r.id=p.case_revision_id AND r.revision=c.input_revision))
  ))) THEN RETURN jsonb_build_object('error','invalid_decision_scope'); END IF;
 SELECT array_agg(document_id) INTO docs FROM app.field_provenance WHERE organization_id=p_org AND id IN(SELECT value::uuid FROM jsonb_array_elements_text(p_cmd->'provenance_ids'));
 IF docs IS NOT NULL AND NOT app.correction_evidence_ready(p_org,c.batch_id,docs) THEN RETURN jsonb_build_object('error','decision_blocked'); END IF;
 INSERT INTO app.case_decisions(id,organization_id,case_id,actor_id,kind,authority_basis,rationale,expected_version,idempotency_key,payload_fingerprint,created_at)
 VALUES(did,p_org,p_case,actor,p_cmd->>'kind',p_cmd->>'authority_basis',p_cmd->>'rationale',c.version,p_cmd->>'idempotency_key',p_fingerprint,stamp);
 FOR scope IN SELECT value FROM jsonb_array_elements(p_cmd->'scopes') LOOP
  IF p_cmd->>'kind'='resolve' THEN
   INSERT INTO app.decision_scopes(id,organization_id,case_id,decision_id,issue_id,observation_id) VALUES(gen_random_uuid(),p_org,p_case,did,(scope->>'issue_id')::uuid,(scope->>'observation_id')::uuid);
   SELECT * INTO ob FROM app.issue_observations WHERE organization_id=p_org AND id=(scope->>'observation_id')::uuid;
   SELECT * INTO v_checkrow FROM app.check_results WHERE organization_id=p_org AND id=ob.check_result_id;
   SELECT * INTO a FROM app.analysis_results WHERE organization_id=p_org AND id=v_checkrow.result_id;
   SELECT payload INTO env FROM app.sync_envelopes WHERE request_id=a.request_id;
   basis:=app.decision_basis(ob.scope_content,a.payload,env);
   IF basis IS NULL THEN RAISE EXCEPTION 'unprovable decision scope' USING ERRCODE='22023'; END IF;
   INSERT INTO app.decision_resolution_bases VALUES(p_org,p_case,did,ob.issue_id,ob.id,basis);
  ELSE INSERT INTO app.decision_request_targets VALUES(p_org,p_case,did,(scope->>'issue_id')::uuid,(scope->>'observation_id')::uuid);
  END IF;
 END LOOP;
 FOR pid IN SELECT value::uuid FROM jsonb_array_elements_text(p_cmd->'provenance_ids') LOOP
  INSERT INTO app.decision_evidence(id,organization_id,case_id,decision_id,provenance_id) VALUES(gen_random_uuid(),p_org,p_case,did,pid);
 END LOOP;
 outcome:=c.last_accepted_outcome;
 IF p_cmd->>'kind'='resolve' AND (app.decision_evaluation(p_org,p_case,c.accepted_result_id)->>'can_close')::boolean THEN outcome:='human_resolved'; END IF;
 IF p_cmd->>'kind'='reject' THEN
  UPDATE app.batches SET context_generation=context_generation+1 WHERE organization_id=p_org AND id=c.batch_id;
  UPDATE app.cases SET version=version+1,accepted_is_stale=accepted_result_id IS NOT NULL OR accepted_is_stale WHERE organization_id=p_org AND batch_id=c.batch_id AND id<>p_case AND rejected_at IS NULL;
  INSERT INTO app.case_events(id,organization_id,case_id,event_type,actor_id,metadata) SELECT gen_random_uuid(),p_org,id,'batch_context_invalidated',actor,jsonb_build_object('decision_id',did) FROM app.cases WHERE organization_id=p_org AND batch_id=c.batch_id AND id<>p_case AND rejected_at IS NULL;
 END IF;
 UPDATE app.cases SET version=version+1,last_accepted_outcome=outcome,rejected_at=CASE WHEN p_cmd->>'kind'='reject' THEN stamp ELSE rejected_at END WHERE organization_id=p_org AND id=p_case;
 fresh:=c.accepted_result_id IS NOT NULL AND app.business_current(p_org,p_case);
 result:=jsonb_build_object('decision_id',did,'case_id',p_case,'actor_id',actor,'kind',p_cmd->>'kind','rationale',p_cmd->>'rationale','authority_basis',p_cmd->>'authority_basis','scopes',p_cmd->'scopes','provenance_ids',p_cmd->'provenance_ids','created_at',stamp,'expected_case_version',c.version::text,'resulting_case_version',(c.version+1)::text,
 'committed_state',jsonb_build_object('processing',c.processing,'analysis_freshness',CASE WHEN c.accepted_result_id IS NULL THEN NULL WHEN fresh THEN 'current' ELSE 'stale' END,'current_outcome',CASE WHEN p_cmd->>'kind'='reject' THEN 'rejected' WHEN c.accepted_result_id IS NULL THEN 'pending' WHEN NOT fresh THEN NULL ELSE outcome END,'last_accepted_outcome',outcome,'can_close',fresh AND outcome IN ('auto_cleared','human_resolved') AND p_cmd->>'kind'<>'reject'));
 INSERT INTO app.decision_receipts VALUES(p_org,p_case,did,result);
 INSERT INTO app.case_events(id,organization_id,case_id,event_type,actor_id,decision_id) VALUES(gen_random_uuid(),p_org,p_case,'reviewer_decision',actor,did);
 RETURN result;
END $$;

DO $$ DECLARE f record; BEGIN
 FOR f IN SELECT p.oid::regprocedure AS signature FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='app' AND p.proname IN('decision_lineage','decision_basis','decision_evaluation','owner_decision_context','publish_owner_decision') LOOP
  EXECUTE format('ALTER FUNCTION %s OWNER TO xs_gate',f.signature);
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC',f.signature);
 END LOOP;
END $$;
GRANT EXECUTE ON FUNCTION app.owner_decision_context(uuid,uuid),app.publish_owner_decision(uuid,uuid,jsonb,text) TO xs_app;

-- Extend the latest v2/v3/v4 promoter before publication so event, receipt and
-- effective case outcome agree. Existing lease, authority and PDF guards remain.
CREATE OR REPLACE FUNCTION app.business_promote(p_request uuid,p_token uuid,p_generation bigint,p_fingerprint text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; c app.cases; b app.batches; p app.business_promotions; output jsonb; envelope jsonb;
 fingerprint text; chosen_disposition text; outcome text; rid uuid; rule uuid; doc uuid; effective jsonb; interpretation jsonb; preparation uuid; prior_interpretation jsonb;
BEGIN
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 PERFORM id FROM app.organizations WHERE id=r.organization_id FOR SHARE;
 PERFORM organization_id FROM app.analysis_selections WHERE organization_id=r.organization_id FOR SHARE;
 SELECT * INTO b FROM app.batches WHERE organization_id=r.organization_id AND id=r.batch_id FOR UPDATE;
 PERFORM id FROM app.cases WHERE organization_id=r.organization_id AND batch_id=r.batch_id ORDER BY id FOR UPDATE;
 SELECT * INTO c FROM app.cases WHERE organization_id=r.organization_id AND id=r.case_id;
 SELECT * INTO p FROM app.business_promotions WHERE request_id=p_request FOR UPDATE;
 IF p.state IN ('accepted','historical') THEN
  IF NOT EXISTS(SELECT 1 FROM app.sync_results WHERE request_id=p_request AND app.sync_results.fingerprint::text=p_fingerprint) THEN RAISE EXCEPTION 'result_fingerprint_mismatch' USING ERRCODE='22023'; END IF;
  RETURN jsonb_build_object('result_id',p.result_id,'disposition',p.state,'outcome',(SELECT metadata->>'outcome' FROM app.case_events WHERE organization_id=r.organization_id AND case_id=r.case_id AND request_id=p_request AND event_type='analysis_accepted' ORDER BY created_at,id LIMIT 1));
 END IF;
 IF p.state<>'running' OR p.lease_token IS DISTINCT FROM p_token OR p.generation<>p_generation OR p.lease_expires_at<=clock_timestamp() THEN RETURN NULL; END IF;
 SELECT payload,sr.fingerprint INTO output,fingerprint FROM app.sync_results sr WHERE request_id=p_request;
 SELECT payload INTO envelope FROM app.sync_envelopes WHERE request_id=p_request;
 IF fingerprint IS DISTINCT FROM p_fingerprint OR NOT app.business_complete(output,envelope) THEN RAISE EXCEPTION 'invalid_business_result' USING ERRCODE='22023'; END IF;
 rule:=(r.input_payload->'configuration'->>'rule_set_id')::uuid;
 -- Serialize security/normalization authority with revocation before accepting.
 FOR doc IN SELECT (value->>'document_id')::uuid FROM jsonb_array_elements(envelope->'documents') ORDER BY value->>'document_id' LOOP
  PERFORM document_id FROM app.document_validations WHERE organization_id=r.organization_id AND document_id=doc FOR SHARE;
  PERFORM id FROM app.document_normalizations WHERE organization_id=r.organization_id AND document_id=doc FOR SHARE;
  PERFORM id FROM app.documents WHERE organization_id=r.organization_id AND id=doc FOR SHARE;
 END LOOP;
 chosen_disposition:='historical';
 IF c.active_request_id=r.id AND c.version=r.expected_case_version AND c.input_revision=(r.input_payload->>'input_revision')::bigint AND c.rejected_at IS NULL AND b.context_generation=(r.input_payload->>'context_generation')::bigint
 AND app.sync_authorized(p_request) AND EXISTS(SELECT 1 FROM app.analysis_selections WHERE organization_id=r.organization_id AND rule_set_id=rule)
 AND NOT EXISTS(SELECT 1 FROM app.case_decisions WHERE organization_id=r.organization_id AND case_id=r.case_id AND created_at>r.created_at)
 THEN chosen_disposition:='accepted'; END IF;
 IF p.lease_expires_at<=clock_timestamp() THEN RETURN NULL; END IF;
 effective:=CASE WHEN output->>'transport_version'='durable-business-v4' THEN app.pdf_effective_input(output,envelope,r.case_id::text) ELSE r.input_payload->'case_input' END;
 rid:=app.business_uuid(r.id,CASE WHEN output->>'transport_version'='durable-business-v4' THEN 'accepted-analysis-v4' ELSE 'accepted-analysis-v2' END);
 INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition,model_version,prompt_version,graph_version)
 VALUES(rid,r.organization_id,r.case_id,r.id,output,fingerprint,chosen_disposition,CASE WHEN output->>'transport_version'='durable-business-v4' THEN output->>'model_version' END,CASE WHEN output->>'transport_version'='durable-business-v4' THEN output->>'prompt_version' END,output->>'graph_version');
 IF output->>'transport_version'='durable-business-v4' THEN
  FOR interpretation IN SELECT value FROM jsonb_array_elements(output->'extractions') LOOP
   SELECT id INTO preparation FROM app.pdf_preparations WHERE organization_id=r.organization_id AND document_id=(interpretation->>'document_id')::uuid;
   SELECT payload INTO prior_interpretation FROM app.pdf_interpretations WHERE id=(interpretation->>'id')::uuid;
   IF prior_interpretation IS NOT NULL AND prior_interpretation<>interpretation THEN RAISE EXCEPTION 'interpretation_conflict' USING ERRCODE='23505'; END IF;
   INSERT INTO app.pdf_interpretations(id,organization_id,document_id,preparation_id,content_fingerprint,payload) VALUES((interpretation->>'id')::uuid,r.organization_id,(interpretation->>'document_id')::uuid,preparation,app.analysis_fingerprint(interpretation),interpretation) ON CONFLICT DO NOTHING;
   INSERT INTO app.analysis_pdf_interpretations VALUES(r.organization_id,rid,(interpretation->>'id')::uuid);
  END LOOP;
 END IF;
 IF chosen_disposition='accepted' THEN
  outcome:='awaiting_review';
  IF jsonb_array_length(output->'blockers'->r.case_id::text)=0 AND NOT EXISTS(
   SELECT 1 FROM jsonb_array_elements(output->'checks') item,jsonb_array_elements(item->'participants') pt
   WHERE pt->>'case_id'=r.case_id::text AND (item->>'execution_state'<>'completed' OR item->>'result'<>'pass'))
   AND NOT EXISTS(SELECT 1 FROM unnest(ARRAY['invoice_number','invoice_date','currency','tax','shipping','discount','invoice_total']) name WHERE effective->'header'->>name IS NULL)
   AND effective->'header'->>'currency'='USD'
   AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(effective->'lines') ln,unnest(ARRAY['line_number','po_line_number','item_code','quantity','unit','unit_price','line_amount']) name WHERE ln->>name IS NULL)
   AND (SELECT count(*)=count(DISTINCT ln->>'line_number') FROM jsonb_array_elements(effective->'lines') ln)
   AND EXISTS(SELECT 1 FROM jsonb_array_elements(envelope->'context'->'reference_records') ref WHERE ref ? 'supplier_name' AND ref->>'supplier_id'=effective->'header'->>'supplier_id')
   AND EXISTS(SELECT 1 FROM jsonb_array_elements(envelope->'context'->'reference_records') ref WHERE ref ? 'po_date' AND ref->>'po_number'=effective->'header'->>'po_number' AND ref->>'supplier_id'=effective->'header'->>'supplier_id')
   AND (output->>'transport_version'<>'durable-business-v4' OR app.pdf_clearance_guard(output,envelope,r.case_id::text))
  THEN outcome:='auto_cleared'; END IF;
  PERFORM app.business_observations(p_request,rid,output);
  INSERT INTO app.business_explanations VALUES(r.organization_id,rid,r.case_id,jsonb_build_object('renderer_version',output->'versions'->>'renderer','findings',output->'explanations','notices',output->'notices','case_findings',output->'case_findings'->r.case_id::text));
  IF output->>'transport_version'='durable-business-v3' THEN
   INSERT INTO app.matching_recommendations(organization_id,result_id,case_id,investigation_id,payload)
   SELECT r.organization_id,rid,r.case_id,(v->>'investigation_id')::uuid,
     (v-'tools'-'calls')||jsonb_build_object(
      'requested_model',output->'configuration'->'matching'->'model',
      'returned_model',v->'calls'->-1->'returned_model',
      'prompt_version',output->'configuration'->'matching'->'prompt_version',
      'tool_version',output->'configuration'->'matching'->'tool_version',
      'call_count',jsonb_array_length(v->'calls'))
   FROM jsonb_array_elements(output->'investigations') v WHERE v->>'case_id'=r.case_id::text;
  END IF;

  IF outcome='awaiting_review' AND EXISTS(SELECT 1 FROM app.decision_resolution_bases WHERE organization_id=r.organization_id AND case_id=r.case_id) AND (app.decision_evaluation(r.organization_id,r.case_id,rid)->>'can_close')::boolean THEN outcome:='human_resolved'; END IF;
  UPDATE app.cases SET accepted_result_id=rid,last_accepted_outcome=outcome,accepted_is_stale=false,processing='completed',version=version+1 WHERE id=r.case_id;
  INSERT INTO app.case_events(id,organization_id,case_id,event_type,request_id,metadata) VALUES(gen_random_uuid(),r.organization_id,r.case_id,'analysis_accepted',r.id,jsonb_build_object('outcome',outcome,'evaluator','application-clearance-v1'));
 END IF;
 IF output->>'transport_version'='durable-business-v4' AND p.lease_expires_at<=clock_timestamp() THEN RAISE EXCEPTION 'pdf_promotion_lost_lease' USING ERRCODE='22023'; END IF;
 UPDATE app.business_promotions SET state=chosen_disposition,result_id=rid,evaluator_version='application-clearance-v1',lease_token=NULL,lease_expires_at=NULL WHERE request_id=p_request;
 UPDATE app.sync_jobs SET disposition=chosen_disposition WHERE request_id=p_request;
 RETURN jsonb_build_object('result_id',rid,'disposition',chosen_disposition,'outcome',outcome);
END $$;

-- Issue category is historical; the selected observation owns current classification.
CREATE OR REPLACE FUNCTION app.validate_resolution_scope() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,app AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM app.issue_observations o JOIN app.case_decisions d ON d.organization_id=o.organization_id AND d.case_id=o.case_id
 WHERE o.organization_id=NEW.organization_id AND o.case_id=NEW.case_id AND o.issue_id=NEW.issue_id AND o.id=NEW.observation_id AND d.id=NEW.decision_id AND d.kind='resolve'
 AND o.scope_content->>'issue_category'='business' AND o.scope_content->>'execution_state'='completed' AND o.scope_content->>'result'='fail' AND NOT o.uncertain)
 THEN RAISE EXCEPTION 'only certain business observations have resolution effects' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
