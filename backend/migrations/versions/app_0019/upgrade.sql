CREATE OR REPLACE FUNCTION app.submit_owner_analysis(p_org uuid,p_batch uuid,p_case uuid,p_key text,p_cmd jsonb,p_caps jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
#variable_conflict use_column
DECLARE b app.batches; c app.cases; h app.normalized_invoice_headers; l app.normalized_invoice_lines;
 rev app.case_revisions; ln app.case_line_revisions; pr app.field_provenance;
 ready jsonb; cfg jsonb; prior app.analysis_submissions; scope_key text; fp text; docs uuid[];
 sid uuid:=gen_random_uuid(); aid uuid:=gen_random_uuid(); snap uuid; cid uuid; rid uuid; lid uuid; req uuid;
 composition jsonb; old_comp jsonb; payload jsonb; ids uuid[]:='{}'; receipt jsonb; rawcfg jsonb;
 now_at timestamptz:=clock_timestamp(); references_json jsonb; links_json jsonb; registry_json jsonb; prov jsonb; original_provenance uuid; context_fp text; context_wire text;
BEGIN
 IF NOT app.member_access(p_org,true) OR NOT EXISTS(SELECT 1 FROM app.memberships WHERE organization_id=p_org AND user_id=app.context_uuid('xsyncrai.user_id') AND role='owner' AND revoked_at IS NULL) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 -- Configuration selection and installation use the same organization lock.
 PERFORM id FROM app.organizations WHERE id=p_org FOR SHARE;
 SELECT * INTO b FROM app.batches WHERE organization_id=p_org AND id=p_batch FOR UPDATE;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 IF p_case IS NOT NULL AND NOT EXISTS(SELECT 1 FROM app.cases WHERE organization_id=p_org AND batch_id=p_batch AND id=p_case) THEN RETURN jsonb_build_object('error','not_found'); END IF;
 PERFORM id FROM app.cases WHERE organization_id=p_org AND batch_id=p_batch ORDER BY id FOR UPDATE;
 scope_key:=CASE WHEN p_case IS NULL THEN 'batch:'||p_batch::text ELSE 'case:'||p_case::text END;
 fp:=app.analysis_fingerprint(p_cmd);
 SELECT * INTO prior FROM app.analysis_submissions WHERE organization_id=p_org AND scope=scope_key AND idempotency_key=p_key;
 IF FOUND THEN
  IF prior.command_fingerprint<>fp THEN RETURN jsonb_build_object('error','idempotency_conflict'); END IF;
  RETURN prior.receipt;
 END IF;
 IF p_key IS NULL OR length(p_key) NOT BETWEEN 1 AND 256 THEN RETURN jsonb_build_object('error','validation_error'); END IF;
 IF p_case IS NULL AND EXISTS(SELECT 1 FROM app.analysis_submissions WHERE organization_id=p_org AND batch_id=p_batch AND case_id IS NULL) THEN RETURN jsonb_build_object('error','batch_analysis_started'); END IF;
 ready:=app.analysis_readiness(p_org,p_batch); cfg:=ready->'configuration';
 IF cfg='null'::jsonb OR cfg IS NULL THEN RETURN jsonb_build_object('error','dependency_unavailable'); END IF;
 rawcfg:=p_cmd-'expected_context_generation'-'expected_case_version';
 IF rawcfg<>cfg OR p_cmd->>'expected_context_generation'<>b.context_generation::text THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
 -- Only the application server supplies matching through the private capability
 -- argument. It is absent from the public command and pinned into the immutable
 -- payload before requests are inserted. Idempotent retries return above this line.
 IF p_caps ? 'matching' THEN
  IF p_caps->'matching'->>'mode' IS DISTINCT FROM 'openai'
   OR jsonb_typeof(p_caps->'matching') IS DISTINCT FROM 'object'
   OR coalesce((p_caps->'matching'->'limits'->>'registry_cases')::integer,0) NOT BETWEEN 1 AND 3
   OR (ready->>'invoice_count')::integer > (p_caps->'matching'->'limits'->>'registry_cases')::integer
  THEN RETURN jsonb_build_object('error','analysis_capacity_exceeded'); END IF;
  cfg:=cfg||jsonb_build_object('matching',p_caps->'matching');
 END IF;
 IF ready->'reason_codes' ? 'unsupported_origin' THEN RETURN jsonb_build_object('error','unsupported_origin'); END IF;
 IF jsonb_array_length(ready->'reason_codes')>0 THEN RETURN jsonb_build_object('error','batch_not_ready'); END IF;
 IF (ready->>'invoice_count')::integer>(p_caps->>'cases')::integer THEN RAISE EXCEPTION 'capacity' USING ERRCODE='54000'; END IF;
 SELECT array_agg(document_id ORDER BY document_id) INTO docs FROM app.batch_finalization_documents WHERE organization_id=p_org AND batch_id=p_batch AND disposition='included';
 IF (SELECT count(*) FROM app.normalized_invoice_lines l JOIN app.normalized_invoice_headers h ON h.organization_id=l.organization_id AND h.id=l.invoice_header_id JOIN app.document_normalizations n ON n.organization_id=h.organization_id AND n.id=h.normalization_id WHERE h.organization_id=p_org AND n.document_id=ANY(docs))>(p_caps->>'lines')::integer THEN RAISE EXCEPTION 'capacity' USING ERRCODE='54000'; END IF;
 IF p_case IS NULL THEN
  IF EXISTS(SELECT 1 FROM app.cases WHERE organization_id=p_org AND batch_id=p_batch) THEN RETURN jsonb_build_object('error','batch_analysis_started'); END IF;
  FOR h IN SELECT x.* FROM app.normalized_invoice_headers x JOIN app.document_normalizations n ON n.organization_id=x.organization_id AND n.id=x.normalization_id WHERE x.organization_id=p_org AND n.document_id=ANY(docs) ORDER BY x.source_record_id LOOP
   cid:=gen_random_uuid(); rid:=gen_random_uuid();
   INSERT INTO app.cases(id,organization_id,batch_id,source_record_id,business_pack_id,pack_version) VALUES(cid,p_org,p_batch,h.source_record_id,cfg->>'business_pack_id',cfg->>'pack_version');
   INSERT INTO app.case_revisions(id,organization_id,case_id,revision,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,classifications,changed_by)
   VALUES(rid,p_org,cid,1,h.invoice_number,h.supplier_id,h.supplier_name,h.remit_to_address,h.po_number,h.invoice_date,h.currency,h.tax,h.shipping,h.discount,h.invoice_total,h.classifications,app.context_uuid('xsyncrai.user_id'));
   INSERT INTO app.case_revision_link_sets VALUES(p_org,cid,rid,'current');
   FOR l IN SELECT * FROM app.normalized_invoice_lines WHERE organization_id=p_org AND invoice_header_id=h.id ORDER BY source_row_id LOOP
    lid:=gen_random_uuid();
    INSERT INTO app.case_lines(id,organization_id,case_id,source_row_id) VALUES(lid,p_org,cid,l.source_row_id);
    INSERT INTO app.case_line_revisions(id,organization_id,case_id,case_revision_id,line_id,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount,classifications)
    VALUES(gen_random_uuid(),p_org,cid,rid,lid,l.line_number,l.po_line_number,l.item_code,l.quantity,l.unit,l.unit_price,l.line_amount,l.classifications);
   END LOOP;
   FOR pr IN SELECT x.* FROM app.field_provenance x JOIN app.source_rows s ON s.organization_id=x.organization_id AND s.id=x.source_row_id WHERE x.organization_id=p_org AND s.source_record_id=h.source_record_id AND x.normalization_reference_id IS NOT NULL ORDER BY x.id LOOP
    original_provenance:=pr.id; pr.id:=gen_random_uuid(); pr.normalization_reference_id:=NULL; pr.case_revision_id:=rid; pr.created_at:=now_at;
    SELECT x.id INTO pr.line_revision_id FROM app.case_lines s JOIN app.case_line_revisions x ON x.organization_id=s.organization_id AND x.line_id=s.id WHERE s.organization_id=p_org AND s.case_id=cid AND s.source_row_id=pr.source_row_id AND x.case_revision_id=rid;
    INSERT INTO app.field_provenance SELECT pr.*;
    INSERT INTO app.provenance_inputs(id,organization_id,derived_id,input_id) VALUES(gen_random_uuid(),p_org,pr.id,original_provenance);
   END LOOP;
   INSERT INTO app.case_events(id,organization_id,case_id,event_type,actor_id,metadata) VALUES(gen_random_uuid(),p_org,cid,'case_created',app.context_uuid('xsyncrai.user_id'),jsonb_build_object('input_revision','1'));
  END LOOP;
 ELSE
  SELECT * INTO c FROM app.cases WHERE organization_id=p_org AND id=p_case;
  IF c.rejected_at IS NOT NULL THEN RETURN jsonb_build_object('error','case_not_editable'); END IF;
  IF c.version::text<>p_cmd->>'expected_case_version' THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
 END IF;
 -- All source versions are bounded to finalized included document membership.
 SELECT coalesce(jsonb_agg(v ORDER BY v->>'id'),'[]') INTO references_json FROM (
 SELECT to_jsonb(s) AS v FROM app.supplier_versions s JOIN app.source_records r ON r.organization_id=s.organization_id AND r.id=s.source_record_id WHERE s.organization_id=p_org AND r.document_id=ANY(docs)
 UNION ALL SELECT to_jsonb(s) FROM app.purchase_order_versions s JOIN app.source_records r ON r.organization_id=s.organization_id AND r.id=s.source_record_id WHERE s.organization_id=p_org AND r.document_id=ANY(docs)
 UNION ALL SELECT to_jsonb(s)||jsonb_build_object('ordered_quantity',s.ordered_quantity::text,'unit_price',s.unit_price::text) FROM app.purchase_order_line_versions s JOIN app.source_rows r ON r.organization_id=s.organization_id AND r.id=s.source_row_id JOIN app.source_records t ON t.organization_id=r.organization_id AND t.id=r.source_record_id WHERE s.organization_id=p_org AND t.document_id=ANY(docs)
 UNION ALL SELECT to_jsonb(s)||jsonb_build_object('received_quantity',s.received_quantity::text) FROM app.receipt_line_versions s JOIN app.source_rows r ON r.organization_id=s.organization_id AND r.id=s.source_row_id JOIN app.source_records t ON t.organization_id=r.organization_id AND t.id=r.source_record_id WHERE s.organization_id=p_org AND t.document_id=ANY(docs)
 UNION ALL SELECT to_jsonb(s) FROM app.email_versions s JOIN app.source_records r ON r.organization_id=s.organization_id AND r.id=s.source_record_id WHERE s.organization_id=p_org AND r.document_id=ANY(docs)
 ) vals;
 SELECT coalesce(jsonb_agg(to_jsonb(e) ORDER BY e.id),'[]') INTO links_json FROM app.evidence_links e JOIN app.cases t ON t.organization_id=e.organization_id AND t.id=e.case_id JOIN app.case_revisions r ON r.organization_id=t.organization_id AND r.case_id=t.id AND r.revision=t.input_revision JOIN app.case_revision_evidence_links m ON m.organization_id=e.organization_id AND m.revision_id=r.id AND m.link_id=e.id WHERE t.organization_id=p_org AND t.batch_id=p_batch;
 SELECT coalesce(jsonb_agg(jsonb_build_object('case_id',t.id,'source_record_id',t.source_record_id,'input_revision',t.input_revision::text,'revision_id',r.id,'rejected_at',t.rejected_at,'header',to_jsonb(r)||jsonb_build_object('tax',r.tax::text,'shipping',r.shipping::text,'discount',r.discount::text,'invoice_total',r.invoice_total::text),'lines',(SELECT coalesce(jsonb_agg(to_jsonb(x)||jsonb_build_object('quantity',x.quantity::text,'unit_price',x.unit_price::text,'line_amount',x.line_amount::text) ORDER BY x.line_id),'[]') FROM app.case_line_revisions x WHERE x.organization_id=p_org AND x.case_revision_id=r.id)) ORDER BY t.id),'[]') INTO registry_json FROM app.cases t JOIN app.case_revisions r ON r.organization_id=t.organization_id AND r.case_id=t.id AND r.revision=t.input_revision WHERE t.organization_id=p_org AND t.batch_id=p_batch;
 registry_json:=app.freeze_registry_rejections(p_org,registry_json);
 SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') INTO prov FROM app.field_provenance x WHERE x.organization_id=p_org AND x.check_result_id IS NULL AND x.shared_check_id IS NULL AND (x.document_id=ANY(docs) OR x.case_revision_id IN(SELECT r.id FROM app.case_revisions r JOIN app.cases t ON t.organization_id=r.organization_id AND t.id=r.case_id WHERE t.organization_id=p_org AND t.batch_id=p_batch AND r.revision=t.input_revision));
 composition:=jsonb_build_object('schema_version','application-analysis-v1','context_generation',b.context_generation::text,'registry',registry_json,'reference_records',references_json,'receipts',(SELECT coalesce(jsonb_agg(value ORDER BY value->>'id'),'[]') FROM jsonb_array_elements(references_json) WHERE value ? 'received_quantity'),'links',links_json,'findings',(SELECT coalesce(jsonb_agg(to_jsonb(f) ORDER BY f.id),'[]') FROM app.source_findings f JOIN app.source_rows r ON r.organization_id=f.organization_id AND r.id=f.source_row_id JOIN app.source_records t ON t.organization_id=r.organization_id AND t.id=r.source_record_id WHERE f.organization_id=p_org AND t.document_id=ANY(docs)),'completeness',jsonb_build_object('included_document_ids',docs,'evidence',(SELECT jsonb_agg(jsonb_build_object('document_id',d.id,'occurrence_id',d.occurrence_id,'content_hash',d.content_hash,'normalization_id',n.id,'adapter_version',n.adapter_version,'schema_version',n.schema_version,'validation_policy',v.policy_version) ORDER BY d.id) FROM app.documents d JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id WHERE d.organization_id=p_org AND d.id=ANY(docs))),'provenance',prov);
 IF composition::text ~ '(?i)"(password|token|secret|credentials|storage_key|private_path|fixture_id|family_id|split|generator_seed|expected_outcome|ground_truth|labels)"[[:space:]]*:' THEN RAISE EXCEPTION 'invalid runtime snapshot' USING ERRCODE='22023'; END IF;
 context_wire:=app.analysis_canonical(composition);
 IF octet_length(context_wire)>(p_caps->>'snapshot_bytes')::integer THEN RAISE EXCEPTION 'capacity' USING ERRCODE='54000'; END IF;
 context_fp:=encode(sha256(convert_to(context_wire,'UTF8')),'hex');
 SELECT id,composition INTO snap,old_comp FROM app.batch_snapshots WHERE organization_id=p_org AND batch_id=p_batch AND context_version=b.context_generation;
 IF snap IS NOT NULL AND old_comp<>composition THEN RAISE EXCEPTION 'context mismatch' USING ERRCODE='22023'; END IF;
 IF snap IS NULL THEN
  snap:=gen_random_uuid(); INSERT INTO app.batch_snapshots(id,organization_id,batch_id,context_version,schema_version,composition,content_fingerprint) VALUES(snap,p_org,p_batch,b.context_generation,'application-analysis-v1',composition,context_fp);
 END IF;
 INSERT INTO app.snapshot_analyses(id,organization_id,batch_id,snapshot_id,rule_set_id,execution_key,evaluator_version) VALUES(aid,p_org,p_batch,snap,(cfg->>'rule_set_id')::uuid,sid::text,cfg->>'evaluator_version');
 FOR c IN SELECT * FROM app.cases WHERE organization_id=p_org AND batch_id=p_batch AND (p_case IS NULL OR id=p_case) ORDER BY id LOOP
  SELECT * INTO rev FROM app.case_revisions WHERE organization_id=p_org AND case_id=c.id AND revision=c.input_revision;
  req:=gen_random_uuid();
  payload:=jsonb_build_object('schema_version','application-analysis-v1','request_id',req,'organization_id',p_org,'case_id',c.id,'batch_id',p_batch,'case_revision_id',rev.id,'input_revision',c.input_revision::text,'expected_case_version',(c.version+CASE WHEN p_case IS NULL THEN 0 ELSE 1 END)::text,'snapshot_id',snap,'snapshot_analysis_id',aid,'context_generation',b.context_generation::text,'configuration',cfg,'rule_definition',(SELECT definition FROM app.rule_sets WHERE organization_id=p_org AND id=(cfg->>'rule_set_id')::uuid),'case_input',(SELECT value FROM jsonb_array_elements(registry_json) WHERE value->>'case_id'=c.id::text),'context_fingerprint',context_fp);
  IF octet_length(app.analysis_canonical(payload))>(p_caps->>'request_bytes')::integer THEN RAISE EXCEPTION 'capacity' USING ERRCODE='54000'; END IF;
  INSERT INTO app.analysis_requests(id,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,idempotency_key,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version) VALUES(req,p_org,c.id,p_batch,rev.id,aid,sid::text,payload,app.analysis_fingerprint(payload),'application-analysis-v1',cfg->>'business_pack_id',cfg->>'pack_version',(payload->>'expected_case_version')::bigint);
  INSERT INTO app.analysis_deliveries(id,organization_id,request_id) VALUES(gen_random_uuid(),p_org,req);
  UPDATE app.cases SET active_request_id=req,processing='queued',version=(payload->>'expected_case_version')::bigint,accepted_is_stale=accepted_is_stale OR (accepted_result_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM app.analysis_results z JOIN app.analysis_requests q ON q.organization_id=z.organization_id AND q.id=z.request_id JOIN app.snapshot_analyses a ON a.organization_id=q.organization_id AND a.id=q.snapshot_analysis_id WHERE z.organization_id=p_org AND z.id=c.accepted_result_id AND q.case_revision_id=rev.id AND a.snapshot_id=snap AND a.rule_set_id=(cfg->>'rule_set_id')::uuid)) WHERE organization_id=p_org AND id=c.id;
  INSERT INTO app.case_events(id,organization_id,case_id,event_type,actor_id,request_id,metadata) VALUES(gen_random_uuid(),p_org,c.id,'analysis_requested',app.context_uuid('xsyncrai.user_id'),req,jsonb_build_object('submission_id',sid,'context_generation',b.context_generation::text));
  ids:=array_append(ids,req);
 END LOOP;
 receipt:=jsonb_build_object('id',sid,'batch_id',p_batch,'case_id',p_case,'context_generation',b.context_generation::text,'created_at',now_at,'request_count',cardinality(ids),'requests_url','/api/v1/organizations/'||p_org::text||'/batches/'||p_batch::text||'/analysis-submissions/'||sid::text||'/requests');
 INSERT INTO app.analysis_submissions VALUES(sid,p_org,p_batch,p_case,scope_key,p_key,fp,receipt,app.context_uuid('xsyncrai.user_id'),now_at);
 INSERT INTO app.analysis_submission_requests SELECT p_org,sid,unnest(ids);
 UPDATE app.batches SET state='analyzing' WHERE organization_id=p_org AND id=p_batch;
 RETURN receipt;
EXCEPTION WHEN program_limit_exceeded THEN RETURN jsonb_build_object('error','analysis_capacity_exceeded');
END $$;
ALTER FUNCTION app.submit_owner_analysis(uuid,uuid,uuid,text,jsonb,jsonb) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.submit_owner_analysis(uuid,uuid,uuid,text,jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.submit_owner_analysis(uuid,uuid,uuid,text,jsonb,jsonb) TO xs_app;

CREATE TABLE app.matching_recommendations (
 organization_id uuid NOT NULL,result_id uuid NOT NULL,case_id uuid NOT NULL,
 investigation_id uuid NOT NULL,payload jsonb NOT NULL,
 PRIMARY KEY(organization_id,result_id,investigation_id),
 FOREIGN KEY(organization_id,case_id,result_id) REFERENCES app.analysis_results(organization_id,case_id,id)
);
ALTER TABLE app.matching_recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.matching_recommendations FORCE ROW LEVEL SECURITY;
CREATE POLICY gate_access ON app.matching_recommendations TO xs_gate USING(true) WITH CHECK(true);
GRANT SELECT,INSERT ON app.matching_recommendations TO xs_gate;
CREATE POLICY owner_read ON app.matching_recommendations FOR SELECT TO xs_app USING(app.member_access(organization_id,false));
GRANT SELECT ON app.matching_recommendations TO xs_app;
CREATE TRIGGER immutable_matching_recommendation BEFORE UPDATE OR DELETE ON app.matching_recommendations FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();
CREATE OR REPLACE FUNCTION app.business_schedule() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF NEW.payload->>'transport_version' IN ('durable-business-v2','durable-business-v3') THEN
 INSERT INTO app.business_promotions(request_id,organization_id) VALUES(NEW.request_id,NEW.organization_id) ON CONFLICT DO NOTHING;
 END IF; RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION app.business_current(p_org uuid,p_case uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE c app.cases; r app.analysis_requests; a app.analysis_results;
BEGIN
 IF NOT app.member_access(p_org,false) THEN RETURN false; END IF;
 SELECT * INTO c FROM app.cases WHERE organization_id=p_org AND id=p_case;
 IF c.id IS NULL OR c.accepted_is_stale THEN RETURN false; END IF;
 IF c.accepted_result_id IS NULL THEN RETURN true; END IF;
 SELECT * INTO a FROM app.analysis_results WHERE organization_id=p_org AND id=c.accepted_result_id;
 IF a.payload->>'transport_version' NOT IN ('durable-business-v2','durable-business-v3') THEN RETURN true; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE organization_id=p_org AND id=a.request_id;
 RETURN app.sync_authorized(r.id) AND c.input_revision=(r.input_payload->>'input_revision')::bigint
 AND EXISTS(SELECT 1 FROM app.batches WHERE organization_id=p_org AND id=c.batch_id AND context_generation=(r.input_payload->>'context_generation')::bigint)
 AND EXISTS(SELECT 1 FROM app.analysis_selections WHERE organization_id=p_org AND rule_set_id=(r.input_payload->'configuration'->>'rule_set_id')::uuid);
END $$;

CREATE OR REPLACE FUNCTION app.sync_freeze(p_request uuid,p_token uuid,p_generation bigint,p_payload jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE prior jsonb; r app.analysis_requests;
BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 IF NOT app.sync_authorized(p_request) THEN RAISE EXCEPTION 'evidence_unavailable' USING ERRCODE='22023'; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 IF p_payload->'request'<>r.input_payload OR p_payload->>'request_fingerprint'<>r.input_fingerprint::text OR p_payload->>'transport_version' NOT IN ('durable-business-v1','durable-business-v2','durable-business-v3') THEN RAISE EXCEPTION 'envelope_mismatch' USING ERRCODE='22023'; END IF;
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
 IF e.request_id IS NULL OR p_payload->>'envelope_fingerprint'<>e.fingerprint::text OR p_payload->>'request_fingerprint'<>r.input_fingerprint::text OR p_payload->>'transport_version' NOT IN ('durable-business-v1','durable-business-v2','durable-business-v3') OR p_payload->>'request_id'<>p_request::text OR p_payload->>'organization_id'<>r.organization_id::text OR p_payload->>'case_id'<>r.case_id::text OR p_payload->>'case_revision_id'<>r.case_revision_id::text OR p_payload->'configuration'<>r.input_payload->'configuration' THEN RAISE EXCEPTION 'result_mismatch' USING ERRCODE='22023'; END IF;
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

CREATE OR REPLACE FUNCTION app.business_complete(p_payload jsonb,p_envelope jsonb) RETURNS boolean LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog,app AS $$
DECLARE member jsonb; ln jsonb; src jsonb; typ text; subject text; identity_field text;
BEGIN
 IF NOT coalesce((
  (p_payload->>'transport_version'='durable-business-v2' AND p_payload->>'execution_kind'='deterministic-business'
   AND p_payload->>'graph_version'='business-pipeline-v1' AND p_payload->>'mapping_version'='application-source-v2'
   AND p_payload->'model_version'='null'::jsonb AND p_payload->'prompt_version'='null'::jsonb AND p_payload->>'provider_attempts'='0')
  OR (p_payload->>'transport_version'='durable-business-v3' AND p_payload->>'execution_kind'='assisted-business'
   AND p_payload->>'graph_version'='business-pipeline-v2' AND p_payload->>'mapping_version'='application-source-v3'
   AND p_payload->'model_version'=p_envelope->'request'->'configuration'->'matching'->'model'
   AND p_payload->>'prompt_version'='matching-prompt-v1'
   AND (p_payload->>'provider_attempts')::integer BETWEEN 0 AND 6
   AND jsonb_typeof(p_payload->'investigations')='array'
   AND jsonb_array_length(p_payload->'investigations')=jsonb_array_length(p_envelope->'context'->'registry'))
 ),false) OR p_payload->'versions'->>'evaluator' IS DISTINCT FROM 'application-clearance-v1'
 OR p_payload->'configuration' IS DISTINCT FROM p_envelope->'request'->'configuration'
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

CREATE OR REPLACE FUNCTION app.business_promote(p_request uuid,p_token uuid,p_generation bigint,p_fingerprint text) RETURNS jsonb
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

  UPDATE app.cases SET accepted_result_id=rid,last_accepted_outcome=outcome,accepted_is_stale=false,processing='completed',version=version+1 WHERE id=r.case_id;
  INSERT INTO app.case_events(id,organization_id,case_id,event_type,request_id,metadata) VALUES(gen_random_uuid(),r.organization_id,r.case_id,'analysis_accepted',r.id,jsonb_build_object('outcome',outcome,'evaluator','application-clearance-v1'));
 END IF;
 UPDATE app.business_promotions SET state=chosen_disposition,result_id=rid,evaluator_version='application-clearance-v1',lease_token=NULL,lease_expires_at=NULL WHERE request_id=p_request;
 UPDATE app.sync_jobs SET disposition=chosen_disposition WHERE request_id=p_request;
 RETURN jsonb_build_object('result_id',rid,'disposition',chosen_disposition,'outcome',outcome);
END $$;
