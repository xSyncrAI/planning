DROP FUNCTION app.business_current(uuid,uuid);
DROP TRIGGER schedule_business_promotion ON app.sync_results;
DROP FUNCTION app.business_promote(uuid,uuid,bigint,text);
DROP FUNCTION app.business_observations(uuid,uuid,jsonb);
DROP FUNCTION app.business_complete(jsonb,jsonb);
DROP FUNCTION app.business_fail(uuid,uuid,bigint,text);
DROP FUNCTION app.business_renew(uuid,uuid,bigint);
DROP FUNCTION app.business_claim();
DROP FUNCTION app.business_schedule();
DROP FUNCTION app.business_uuid(uuid,text);
DROP TABLE app.business_explanations;
DROP TABLE app.business_shared_analyses;
DROP TABLE app.business_promotions;
ALTER TABLE app.sync_results DROP CONSTRAINT business_result_org;
ALTER TABLE app.check_results DROP CONSTRAINT business_check_subject;
ALTER TABLE app.check_results DROP COLUMN scope;
ALTER TABLE app.check_results DROP COLUMN canonical_check_id;
ALTER TABLE app.check_results DROP COLUMN subject_key;
ALTER TABLE app.check_results ADD CONSTRAINT check_results_organization_id_result_id_line_id_check_type_key UNIQUE NULLS NOT DISTINCT(organization_id,result_id,line_id,check_type);
ALTER TABLE app.sync_jobs DROP CONSTRAINT sync_jobs_disposition_check;
ALTER TABLE app.sync_jobs ADD CONSTRAINT sync_jobs_disposition_check CHECK(disposition IN ('stored_unpromoted','historical'));
CREATE OR REPLACE FUNCTION app.sync_freeze(p_request uuid,p_token uuid,p_generation bigint,p_payload jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE prior jsonb; r app.analysis_requests;
BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 IF NOT app.sync_authorized(p_request) THEN RAISE EXCEPTION 'evidence_unavailable' USING ERRCODE='22023'; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 IF p_payload->'request'<>r.input_payload OR p_payload->>'request_fingerprint'<>r.input_fingerprint::text OR p_payload->>'transport_version'<>'durable-business-v1' THEN RAISE EXCEPTION 'envelope_mismatch' USING ERRCODE='22023'; END IF;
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
 IF e.request_id IS NULL OR p_payload->>'envelope_fingerprint'<>e.fingerprint::text OR p_payload->>'request_fingerprint'<>r.input_fingerprint::text OR p_payload->>'transport_version'<>'durable-business-v1' OR p_payload->>'request_id'<>p_request::text OR p_payload->>'organization_id'<>r.organization_id::text OR p_payload->>'case_id'<>r.case_id::text OR p_payload->>'case_revision_id'<>r.case_revision_id::text OR p_payload->'configuration'<>r.input_payload->'configuration' THEN RAISE EXCEPTION 'result_mismatch' USING ERRCODE='22023'; END IF;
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
