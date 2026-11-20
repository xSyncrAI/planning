-- Forward-only integrated outcome activation. Legacy transport rows stay unpromoted.
ALTER TABLE app.sync_jobs DROP CONSTRAINT sync_jobs_disposition_check;
ALTER TABLE app.sync_jobs ADD CONSTRAINT sync_jobs_disposition_check CHECK(disposition IN ('stored_unpromoted','historical','accepted','invalid'));
ALTER TABLE app.check_results ADD COLUMN subject_key text NOT NULL DEFAULT '';
ALTER TABLE app.check_results ADD COLUMN canonical_check_id uuid;
ALTER TABLE app.check_results ADD COLUMN scope text;
ALTER TABLE app.sync_results ADD CONSTRAINT business_result_org UNIQUE(organization_id,request_id);
ALTER TABLE app.check_results DROP CONSTRAINT check_results_organization_id_result_id_line_id_check_type_key;
ALTER TABLE app.check_results ADD CONSTRAINT business_check_subject UNIQUE NULLS NOT DISTINCT(organization_id,result_id,line_id,check_type,subject_key);
CREATE TABLE app.business_promotions (
 request_id uuid PRIMARY KEY REFERENCES app.sync_results(request_id), organization_id uuid NOT NULL,
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','running','accepted','historical','invalid')),
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 5), generation bigint NOT NULL DEFAULT 0,
 lease_token uuid, lease_expires_at timestamptz, next_attempt_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 last_error text, result_id uuid, evaluator_version text,
 FOREIGN KEY(organization_id,request_id) REFERENCES app.sync_results(organization_id,request_id)
);
CREATE TABLE app.business_shared_analyses (
 organization_id uuid NOT NULL, snapshot_analysis_id uuid NOT NULL, check_id uuid NOT NULL,
 PRIMARY KEY(organization_id,snapshot_analysis_id,check_id),
 FOREIGN KEY(organization_id,snapshot_analysis_id) REFERENCES app.snapshot_analyses(organization_id,id),
 FOREIGN KEY(organization_id,check_id) REFERENCES app.po_line_check_results(organization_id,id)
);
CREATE TABLE app.business_explanations (
 organization_id uuid NOT NULL, result_id uuid NOT NULL, case_id uuid NOT NULL,
 payload jsonb NOT NULL, PRIMARY KEY(organization_id,result_id),
 FOREIGN KEY(organization_id,case_id,result_id) REFERENCES app.analysis_results(organization_id,case_id,id)
);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['business_promotions','business_shared_analyses','business_explanations'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING(true) WITH CHECK(true)',t);
  EXECUTE format('GRANT SELECT,INSERT,UPDATE ON app.%I TO xs_gate',t);
  EXECUTE format('CREATE POLICY owner_read ON app.%I FOR SELECT TO xs_app USING(app.member_access(organization_id,false))',t);
  EXECUTE format('GRANT SELECT ON app.%I TO xs_app',t);
 END LOOP;
END $$;
CREATE TRIGGER immutable_business_explanation BEFORE UPDATE OR DELETE ON app.business_explanations FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();
GRANT SELECT,INSERT ON app.po_line_check_results,app.check_participations,app.check_results,app.issues,app.issue_observations,app.analysis_results,app.field_provenance,app.provenance_inputs TO xs_gate;
CREATE FUNCTION app.business_uuid(p_scope uuid,p_key text) RETURNS uuid LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT substr(encode(sha256(convert_to(jsonb_build_array(p_scope,p_key)::text,'UTF8')),'hex'),1,32)::uuid
$$;
CREATE FUNCTION app.business_schedule() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF NEW.payload->>'transport_version'='durable-business-v2' THEN
 INSERT INTO app.business_promotions(request_id,organization_id) VALUES(NEW.request_id,NEW.organization_id) ON CONFLICT DO NOTHING;
 END IF; RETURN NEW;
END $$;
CREATE TRIGGER schedule_business_promotion AFTER INSERT ON app.sync_results FOR EACH ROW EXECUTE FUNCTION app.business_schedule();
CREATE FUNCTION app.business_claim() RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE p app.business_promotions; token uuid:=gen_random_uuid();
BEGIN
 UPDATE app.business_promotions SET state='invalid',last_error='promotion_budget_exhausted'
 WHERE attempts>=5 AND state IN ('pending','running') AND (lease_expires_at IS NULL OR lease_expires_at<=clock_timestamp());
 UPDATE app.sync_jobs j SET disposition='invalid',last_error='promotion_budget_exhausted' FROM app.business_promotions exhausted WHERE j.request_id=exhausted.request_id AND exhausted.state='invalid' AND exhausted.last_error='promotion_budget_exhausted' AND j.disposition='stored_unpromoted';
 SELECT * INTO p FROM app.business_promotions WHERE attempts<5 AND next_attempt_at<=clock_timestamp()
 AND (state='pending' OR (state='running' AND lease_expires_at<=clock_timestamp()))
 ORDER BY next_attempt_at,request_id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN NULL; END IF;
 UPDATE app.business_promotions SET state='running',attempts=attempts+1,generation=generation+1,lease_token=token,lease_expires_at=clock_timestamp()+interval '60 seconds'
 WHERE request_id=p.request_id RETURNING * INTO p;
 RETURN to_jsonb(p)||jsonb_build_object('envelope',(SELECT payload FROM app.sync_envelopes WHERE request_id=p.request_id),'payload',(SELECT payload FROM app.sync_results WHERE request_id=p.request_id),'fingerprint',(SELECT fingerprint FROM app.sync_results WHERE request_id=p.request_id));
END $$;
CREATE FUNCTION app.business_renew(p_request uuid,p_token uuid,p_generation bigint) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 PERFORM 1 FROM app.business_promotions WHERE request_id=p_request FOR UPDATE;
 UPDATE app.business_promotions SET lease_expires_at=clock_timestamp()+interval '60 seconds'
 WHERE request_id=p_request AND state='running' AND lease_token=p_token AND generation=p_generation AND lease_expires_at>clock_timestamp();
 RETURN FOUND;
END $$;
CREATE FUNCTION app.business_fail(p_request uuid,p_token uuid,p_generation bigint,p_error text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests;
BEGIN
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 PERFORM id FROM app.organizations WHERE id=r.organization_id FOR SHARE;
 PERFORM id FROM app.batches WHERE organization_id=r.organization_id AND id=r.batch_id FOR UPDATE;
 PERFORM id FROM app.cases WHERE organization_id=r.organization_id AND batch_id=r.batch_id ORDER BY id FOR UPDATE;
 PERFORM 1 FROM app.business_promotions WHERE request_id=p_request FOR UPDATE;
 IF p_error !~ '^[a-z][a-z0-9_]{0,79}$' THEN RAISE EXCEPTION 'invalid promotion error'; END IF;
 UPDATE app.business_promotions SET state='invalid',last_error=p_error,lease_token=NULL,lease_expires_at=NULL
 WHERE request_id=p_request AND state='running' AND lease_token=p_token AND generation=p_generation AND lease_expires_at>clock_timestamp();
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE app.sync_jobs SET disposition='invalid',last_error=p_error WHERE request_id=p_request;
 UPDATE app.cases SET processing='failed' WHERE id=r.case_id AND organization_id=r.organization_id AND active_request_id=r.id AND version=r.expected_case_version AND rejected_at IS NULL;
 RETURN true;
END $$;
CREATE FUNCTION app.business_complete(p_payload jsonb,p_envelope jsonb) RETURNS boolean LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog,app AS $$
DECLARE member jsonb; ln jsonb; src jsonb; typ text; subject text; identity_field text;
BEGIN
 IF p_payload->>'transport_version' IS DISTINCT FROM 'durable-business-v2' OR p_payload->>'execution_kind' IS DISTINCT FROM 'deterministic-business'
 OR p_payload->'versions'->>'evaluator' IS DISTINCT FROM 'application-clearance-v1'
 OR p_payload->>'graph_version' IS DISTINCT FROM 'business-pipeline-v1'
 OR p_payload->>'mapping_version' IS DISTINCT FROM 'application-source-v2'
 OR p_payload->'configuration' IS DISTINCT FROM p_envelope->'request'->'configuration'
 OR p_payload->'model_version' IS DISTINCT FROM 'null'::jsonb OR p_payload->'prompt_version' IS DISTINCT FROM 'null'::jsonb
 OR p_payload->>'provider_attempts' IS DISTINCT FROM '0'
 OR jsonb_typeof(p_payload->'checks') IS DISTINCT FROM 'array' OR jsonb_array_length(p_payload->'checks')=0 THEN RETURN false; END IF;
 FOREACH identity_field IN ARRAY ARRAY['request_id','organization_id','batch_id','case_id','case_revision_id','input_revision','expected_case_version','snapshot_id','context_generation'] LOOP
  IF p_payload->identity_field IS DISTINCT FROM p_envelope->'request'->identity_field THEN RETURN false; END IF;
 END LOOP;
 IF p_payload->>'request_fingerprint' IS DISTINCT FROM p_envelope->>'request_fingerprint' OR p_payload->>'envelope_fingerprint' IS DISTINCT FROM app.analysis_fingerprint(p_envelope)::text THEN RETURN false; END IF;
 IF (SELECT count(*)<>count(DISTINCT value->>'id') FROM jsonb_array_elements(p_payload->'checks')) THEN RETURN false; END IF;
 FOR member IN SELECT value FROM jsonb_array_elements(p_envelope->'context'->'registry') LOOP
  FOREACH typ IN ARRAY ARRAY['record_structure','required_fields','currency_supported','supplier_identity','po_link','invoice_total_arithmetic','duplicate_detection'] LOOP
   IF (SELECT count(*) FROM jsonb_array_elements(p_payload->'checks') c WHERE c->>'scope'='invoice' AND c->>'subject'=member->>'case_id' AND c->>'check_type'=typ AND c->>'execution_state'='completed')<>1 THEN RETURN false; END IF;
  END LOOP;
  FOR ln IN SELECT value FROM jsonb_array_elements(member->'lines') LOOP
   SELECT value INTO src FROM jsonb_array_elements(p_envelope->'line_sources') WHERE value->>'line_id'=ln->>'line_id' AND value->>'case_id'=member->>'case_id';
   IF src IS NULL THEN RETURN false; END IF;
   subject:=(member->>'case_id')||':records.'||(src->>'source_row_id');
   FOREACH typ IN ARRAY ARRAY['required_fields','line_arithmetic','po_line_link','unit_compatibility','unit_price_vs_po'] LOOP
    IF (SELECT count(*) FROM jsonb_array_elements(p_payload->'checks') c WHERE c->>'scope'='line' AND c->>'subject'=subject AND c->>'check_type'=typ AND c->>'execution_state'='completed')<>1 THEN RETURN false; END IF;
   END LOOP;
   IF member->>'rejected_at' IS NULL THEN
    FOREACH typ IN ARRAY ARRAY['receipt_coverage','po_quantity_ceiling'] LOOP
     IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_payload->'checks') c, jsonb_array_elements(c->'participants') pt WHERE c->>'check_type'=typ AND c->>'execution_state'='completed' AND pt->>'case_id'=member->>'case_id' AND pt->>'line_id'=ln->>'line_id') THEN RETURN false; END IF;
    END LOOP;
   END IF;
  END LOOP;
 END LOOP;
 RETURN true;
END $$;
CREATE FUNCTION app.business_observations(p_request uuid,p_result uuid,p_payload jsonb) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; item jsonb; pt jsonb; node jsonb; parent text; node_key text; selected_nodes jsonb;
 ck uuid; shared uuid; local_line uuid; issue uuid; source uuid; doc uuid; loc jsonb; kind text; pid uuid; scope_id uuid;
 rule uuid; snap uuid; qty numeric; applies boolean;
BEGIN
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 rule:=(r.input_payload->'configuration'->>'rule_set_id')::uuid; snap:=(r.input_payload->>'snapshot_id')::uuid;
 FOR item IN SELECT value FROM jsonb_array_elements(p_payload->'checks') LOOP
  applies:=EXISTS(SELECT 1 FROM jsonb_array_elements(item->'participants') p WHERE p->>'case_id'=r.case_id::text);
  IF NOT applies AND item->>'scope'<>'po_line' THEN CONTINUE; END IF;
  shared:=NULL; ck:=NULL; local_line:=NULL;
  IF item->>'scope'='po_line' THEN
   shared:=(item->>'id')::uuid;
   INSERT INTO app.po_line_check_results(id,organization_id,snapshot_analysis_id,po_line_key,check_type,execution_state,result,reason_code,compared_values)
   VALUES(shared,r.organization_id,r.snapshot_analysis_id,item->>'subject',item->>'check_type',item->>'execution_state',item->>'result',item->'codes'->>0,item->'compared') ON CONFLICT(id) DO NOTHING;
   INSERT INTO app.business_shared_analyses VALUES(r.organization_id,r.snapshot_analysis_id,shared) ON CONFLICT DO NOTHING;
   FOR pt IN SELECT value FROM jsonb_array_elements(item->'participants') LOOP
    IF pt->>'line_id' IS NULL OR pt->>'role' NOT IN ('confirmed','potential','unbounded') THEN RAISE EXCEPTION 'invalid shared participation'; END IF;
    SELECT (ln->>'quantity')::numeric INTO qty FROM app.sync_envelopes e,
      jsonb_array_elements(e.payload->'context'->'registry') member,jsonb_array_elements(member->'lines') ln
      WHERE e.request_id=p_request AND member->>'case_id'=pt->>'case_id' AND ln->>'line_id'=pt->>'line_id';
    INSERT INTO app.check_participations(id,organization_id,shared_check_id,case_id,line_id,demand_class,quantity,uncertainty_scope)
    VALUES(app.business_uuid(shared,pt::text),r.organization_id,shared,(pt->>'case_id')::uuid,(pt->>'line_id')::uuid,pt->>'role',CASE WHEN pt->>'role'='unbounded' THEN NULL ELSE qty END,jsonb_build_object('subject',item->>'subject')) ON CONFLICT DO NOTHING;
   END LOOP;
  END IF;
  IF applies THEN
   ck:=app.business_uuid(r.id,item->>'id');
   IF shared IS NULL THEN SELECT (p->>'line_id')::uuid INTO local_line FROM jsonb_array_elements(item->'participants') p WHERE p->>'case_id'=r.case_id::text LIMIT 1; END IF;
   INSERT INTO app.check_results(id,organization_id,case_id,result_id,line_id,check_type,execution_state,result,reason_code,compared_values,subject_key,canonical_check_id,scope)
   VALUES(ck,r.organization_id,r.case_id,p_result,local_line,item->>'check_type',item->>'execution_state',item->>'result',item->'codes'->>0,item->'compared',item->>'subject',(item->>'id')::uuid,CASE WHEN shared IS NULL THEN item->>'scope' ELSE 'po_line_projection' END);
   IF item->>'result'<>'pass' THEN
    INSERT INTO app.issues(id,organization_id,case_id,line_id,check_type,subject_key,category)
    VALUES(gen_random_uuid(),r.organization_id,r.case_id,local_line,item->>'check_type',item->>'subject',coalesce(item->>'issue_category','input')) ON CONFLICT(organization_id,case_id,check_type,subject_key) DO NOTHING;
    SELECT id INTO issue FROM app.issues WHERE organization_id=r.organization_id AND case_id=r.case_id AND check_type=item->>'check_type' AND subject_key=item->>'subject';
    INSERT INTO app.issue_observations(id,organization_id,case_id,issue_id,check_result_id,scope_fingerprint,scope_version,scope_content,uncertain)
    VALUES(gen_random_uuid(),r.organization_id,r.case_id,issue,ck,app.analysis_fingerprint(item),'application-clearance-v1',item,item->>'result'='unable_to_evaluate');
   END IF;
  END IF;
  scope_id:=coalesce(shared,ck);
  WITH RECURSIVE needed(key) AS (
   SELECT value FROM jsonb_array_elements_text(item->'provenance_ids')
   UNION SELECT parent.value FROM needed n,jsonb_array_elements(p_payload->'provenance') p,
       jsonb_array_elements_text(p->'parents') parent WHERE p->>'id'=n.key
  ) SELECT coalesce(jsonb_agg(p),'[]') INTO selected_nodes FROM jsonb_array_elements(p_payload->'provenance') p WHERE p->>'id' IN(SELECT key FROM needed);
  FOR node IN SELECT value FROM jsonb_array_elements(selected_nodes) LOOP
   pid:=app.business_uuid(scope_id,node->>'id');
   IF EXISTS(SELECT 1 FROM app.field_provenance WHERE id=pid) THEN CONTINUE; END IF;
   doc:=NULL; source:=NULL; loc:=NULL; kind:='derived';
   IF node->>'kind'='source' THEN
    loc:=node->'citation'->'location'; doc:=(node->'citation'->>'document_id')::uuid;
    IF EXISTS(SELECT 1 FROM app.source_rows WHERE organization_id=r.organization_id AND id=(node->'citation'->>'source_record_id')::uuid) THEN source:=(node->'citation'->>'source_record_id')::uuid; END IF;
    kind:=CASE WHEN loc->>'kind'='eml' THEN 'eml_'||(loc->>'part') ELSE loc->>'kind' END;
   END IF;
   INSERT INTO app.field_provenance(id,organization_id,document_id,source_row_id,check_result_id,shared_check_id,snapshot_id,rule_set_id,field_path,location_kind,record_number,column_name,page,header_name,char_start,char_end,text_raw,text_normalized,method)
   VALUES(pid,r.organization_id,doc,source,CASE WHEN shared IS NULL THEN ck ELSE NULL END,shared,snap,rule,item->>'check_type'||':'||(node->>'id'),kind,(loc->>'record')::integer,loc->>'column',(loc->>'page')::integer,loc->>'header_name',(loc->>'start')::integer,(loc->>'end')::integer,node->'citation'->>'text_raw',node->>'value',CASE WHEN node->>'kind' IN ('correction','confirmation') THEN node->>'kind' ELSE 'business_'||(node->>'kind') END);
  END LOOP;
  FOR node IN SELECT value FROM jsonb_array_elements(selected_nodes) LOOP
   FOR parent IN SELECT value FROM jsonb_array_elements_text(node->'parents') LOOP
    INSERT INTO app.provenance_inputs(id,organization_id,derived_id,input_id)
    VALUES(gen_random_uuid(),r.organization_id,app.business_uuid(scope_id,node->>'id'),app.business_uuid(scope_id,parent)) ON CONFLICT(organization_id,derived_id,input_id) DO NOTHING;
   END LOOP;
  END LOOP;
 END LOOP;
END $$;
CREATE FUNCTION app.business_promote(p_request uuid,p_token uuid,p_generation bigint,p_fingerprint text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; c app.cases; b app.batches; p app.business_promotions; output jsonb; envelope jsonb;
 fingerprint text; chosen_disposition text; outcome text; rid uuid; rule uuid; doc uuid;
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
 rid:=app.business_uuid(r.id,'accepted-analysis-v2');
 INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition,model_version,prompt_version,graph_version)
 VALUES(rid,r.organization_id,r.case_id,r.id,output,fingerprint,chosen_disposition,NULL,NULL,output->>'graph_version');
 IF chosen_disposition='accepted' THEN
  outcome:='awaiting_review';
  IF jsonb_array_length(output->'blockers'->r.case_id::text)=0 AND NOT EXISTS(
   SELECT 1 FROM jsonb_array_elements(output->'checks') item,jsonb_array_elements(item->'participants') pt
   WHERE pt->>'case_id'=r.case_id::text AND (item->>'execution_state'<>'completed' OR item->>'result'<>'pass'))
   AND NOT EXISTS(SELECT 1 FROM unnest(ARRAY['invoice_number','invoice_date','currency','tax','shipping','discount','invoice_total']) name WHERE r.input_payload->'case_input'->'header'->>name IS NULL)
   AND r.input_payload->'case_input'->'header'->>'currency'='USD'
   AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(r.input_payload->'case_input'->'lines') ln,unnest(ARRAY['line_number','po_line_number','item_code','quantity','unit','unit_price','line_amount']) name WHERE ln->>name IS NULL)
   AND (SELECT count(*)=count(DISTINCT ln->>'line_number') FROM jsonb_array_elements(r.input_payload->'case_input'->'lines') ln)
   AND EXISTS(SELECT 1 FROM jsonb_array_elements(envelope->'context'->'reference_records') ref WHERE ref ? 'supplier_name' AND ref->>'supplier_id'=r.input_payload->'case_input'->'header'->>'supplier_id')
   AND EXISTS(SELECT 1 FROM jsonb_array_elements(envelope->'context'->'reference_records') ref WHERE ref ? 'po_date' AND ref->>'po_number'=r.input_payload->'case_input'->'header'->>'po_number' AND ref->>'supplier_id'=r.input_payload->'case_input'->'header'->>'supplier_id')
  THEN outcome:='auto_cleared'; END IF;
  PERFORM app.business_observations(p_request,rid,output);
  INSERT INTO app.business_explanations VALUES(r.organization_id,rid,r.case_id,jsonb_build_object('renderer_version',output->'versions'->>'renderer','findings',output->'explanations','notices',output->'notices','case_findings',output->'case_findings'->r.case_id::text));
  UPDATE app.cases SET accepted_result_id=rid,last_accepted_outcome=outcome,accepted_is_stale=false,processing='completed',version=version+1 WHERE id=r.case_id;
  INSERT INTO app.case_events(id,organization_id,case_id,event_type,request_id,metadata) VALUES(gen_random_uuid(),r.organization_id,r.case_id,'analysis_accepted',r.id,jsonb_build_object('outcome',outcome,'evaluator','application-clearance-v1'));
 END IF;
 UPDATE app.business_promotions SET state=chosen_disposition,result_id=rid,evaluator_version='application-clearance-v1',lease_token=NULL,lease_expires_at=NULL WHERE request_id=p_request;
 UPDATE app.sync_jobs SET disposition=chosen_disposition WHERE request_id=p_request;
 RETURN jsonb_build_object('result_id',rid,'disposition',chosen_disposition,'outcome',outcome);
END $$;
CREATE FUNCTION app.business_current(p_org uuid,p_case uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE c app.cases; r app.analysis_requests; a app.analysis_results;
BEGIN
 IF NOT app.member_access(p_org,false) THEN RETURN false; END IF;
 SELECT * INTO c FROM app.cases WHERE organization_id=p_org AND id=p_case;
 IF c.id IS NULL OR c.accepted_is_stale THEN RETURN false; END IF;
 IF c.accepted_result_id IS NULL THEN RETURN true; END IF;
 SELECT * INTO a FROM app.analysis_results WHERE organization_id=p_org AND id=c.accepted_result_id;
 IF a.payload->>'transport_version' IS DISTINCT FROM 'durable-business-v2' THEN RETURN true; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE organization_id=p_org AND id=a.request_id;
 RETURN app.sync_authorized(r.id) AND c.input_revision=(r.input_payload->>'input_revision')::bigint
 AND EXISTS(SELECT 1 FROM app.batches WHERE organization_id=p_org AND id=c.batch_id AND context_generation=(r.input_payload->>'context_generation')::bigint)
 AND EXISTS(SELECT 1 FROM app.analysis_selections WHERE organization_id=p_org AND rule_set_id=(r.input_payload->'configuration'->>'rule_set_id')::uuid);
END $$;
DO $$ DECLARE f regprocedure; BEGIN
 FOR f IN SELECT p.oid::regprocedure FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='app' AND p.proname LIKE 'business_%' LOOP
  EXECUTE format('ALTER FUNCTION %s OWNER TO xs_gate',f);
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC',f);
 END LOOP;
END $$;
GRANT EXECUTE ON FUNCTION app.business_current(uuid,uuid) TO xs_app;
GRANT EXECUTE ON FUNCTION app.business_claim(),app.business_renew(uuid,uuid,bigint),app.business_fail(uuid,uuid,bigint,text),app.business_promote(uuid,uuid,bigint,text) TO xs_sync;
CREATE OR REPLACE FUNCTION app.sync_freeze(p_request uuid,p_token uuid,p_generation bigint,p_payload jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE prior jsonb; r app.analysis_requests;
BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 IF NOT app.sync_authorized(p_request) THEN RAISE EXCEPTION 'evidence_unavailable' USING ERRCODE='22023'; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 IF p_payload->'request'<>r.input_payload OR p_payload->>'request_fingerprint'<>r.input_fingerprint::text OR p_payload->>'transport_version' NOT IN ('durable-business-v1','durable-business-v2') THEN RAISE EXCEPTION 'envelope_mismatch' USING ERRCODE='22023'; END IF;
 SELECT payload INTO prior FROM app.sync_envelopes WHERE request_id=p_request;
 IF prior IS NOT NULL AND prior<>p_payload THEN RAISE EXCEPTION 'envelope_conflict' USING ERRCODE='23505'; END IF;
 INSERT INTO app.sync_envelopes VALUES(p_request,r.organization_id,p_payload,app.analysis_fingerprint(p_payload)) ON CONFLICT DO NOTHING;
 RETURN true;
END $$;
CREATE OR REPLACE FUNCTION app.sync_import(p_request uuid,p_token uuid,p_generation bigint,p_payload jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; c app.cases; b app.batches; e app.sync_envelopes; prior app.sync_results; disp text; item jsonb; previous jsonb; rule uuid;
BEGIN
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 PERFORM id FROM app.organizations WHERE id=r.organization_id FOR SHARE;
 SELECT * INTO b FROM app.batches WHERE organization_id=r.organization_id AND id=r.batch_id FOR UPDATE;
 PERFORM id FROM app.cases WHERE organization_id=r.organization_id AND batch_id=r.batch_id ORDER BY id FOR UPDATE;
 SELECT * INTO c FROM app.cases WHERE organization_id=r.organization_id AND id=r.case_id;
 SELECT * INTO prior FROM app.sync_results WHERE request_id=p_request;
 IF FOUND THEN
  IF prior.payload<>p_payload THEN RAISE EXCEPTION 'result_conflict' USING ERRCODE='23505'; END IF;
  RETURN true;
 END IF;
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 SELECT * INTO e FROM app.sync_envelopes WHERE request_id=p_request;
 IF e.request_id IS NULL OR p_payload->>'envelope_fingerprint'<>e.fingerprint::text OR p_payload->>'request_fingerprint'<>r.input_fingerprint::text OR p_payload->>'transport_version' NOT IN ('durable-business-v1','durable-business-v2') OR p_payload->>'request_id'<>p_request::text OR p_payload->>'organization_id'<>r.organization_id::text OR p_payload->>'case_id'<>r.case_id::text OR p_payload->>'case_revision_id'<>r.case_revision_id::text OR p_payload->'configuration'<>r.input_payload->'configuration' THEN RAISE EXCEPTION 'result_mismatch' USING ERRCODE='22023'; END IF;
 rule:=(r.input_payload->'configuration'->>'rule_set_id')::uuid;
 disp:='historical';
 IF c.active_request_id=r.id AND c.version=r.expected_case_version AND c.input_revision=(r.input_payload->>'input_revision')::bigint AND c.rejected_at IS NULL AND b.context_generation=(r.input_payload->>'context_generation')::bigint AND app.sync_authorized(p_request) AND EXISTS(SELECT 1 FROM app.analysis_selections WHERE organization_id=r.organization_id AND rule_set_id=rule) THEN disp:='stored_unpromoted'; END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(p_payload->'checks') LOOP
  SELECT payload INTO previous FROM app.sync_shared_checks WHERE organization_id=r.organization_id AND snapshot_id=(r.input_payload->>'snapshot_id')::uuid AND rule_set_id=rule AND check_id=(item->>'id')::uuid;
  IF previous IS NOT NULL AND previous<>item THEN RAISE EXCEPTION 'shared_result_conflict' USING ERRCODE='23505'; END IF;
  INSERT INTO app.sync_shared_checks VALUES(r.organization_id,(r.input_payload->>'snapshot_id')::uuid,rule,(item->>'id')::uuid,item,app.analysis_fingerprint(item)) ON CONFLICT DO NOTHING;
 END LOOP;
 INSERT INTO app.sync_results(request_id,organization_id,payload,fingerprint) VALUES(p_request,r.organization_id,p_payload,app.analysis_fingerprint(p_payload));
 UPDATE app.sync_jobs SET state='completed',disposition=disp,last_error=NULL,observed_at=clock_timestamp(),lease_token=NULL,lease_expires_at=NULL WHERE request_id=p_request;
 UPDATE app.analysis_deliveries SET state='imported',last_error=NULL WHERE request_id=p_request;
 IF disp='stored_unpromoted' THEN UPDATE app.cases SET processing='completed' WHERE organization_id=r.organization_id AND id=r.case_id; END IF;
 INSERT INTO app.case_events(id,organization_id,case_id,event_type,request_id,metadata) VALUES(gen_random_uuid(),r.organization_id,r.case_id,'analysis_transport_stored',p_request,jsonb_build_object('disposition',disp));
 RETURN true;
END $$;
