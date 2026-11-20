-- Forward-only runtime activation; never grants business outcome authority.
CREATE TABLE app.sync_jobs (
 request_id uuid PRIMARY KEY REFERENCES app.analysis_requests(id),
 organization_id uuid NOT NULL REFERENCES app.organizations(id),
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','running','failed','completed')),
 workflow_job_id uuid,
 action text NOT NULL DEFAULT 'submit' CHECK(action IN ('submit','poll')),
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 5),
 generation bigint NOT NULL DEFAULT 0, lease_token uuid, lease_expires_at timestamptz,
 next_attempt_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 started_at timestamptz, observed_at timestamptz, deadline timestamptz,
 last_error text CHECK(last_error ~ '^[a-z][a-z0-9_]{0,79}$'),
 disposition text CHECK(disposition IN ('stored_unpromoted','historical')),
 UNIQUE(organization_id,request_id),
 FOREIGN KEY(organization_id,request_id) REFERENCES app.analysis_requests(organization_id,id)
);
CREATE INDEX sync_due ON app.sync_jobs(next_attempt_at,request_id) WHERE state IN ('pending','running');
CREATE TABLE app.sync_envelopes (
 request_id uuid PRIMARY KEY REFERENCES app.sync_jobs(request_id),
 organization_id uuid NOT NULL, payload jsonb NOT NULL,
 fingerprint app.fingerprint NOT NULL,
 FOREIGN KEY(organization_id,request_id) REFERENCES app.sync_jobs(organization_id,request_id)
);
CREATE TABLE app.sync_results (
 request_id uuid PRIMARY KEY REFERENCES app.sync_jobs(request_id),
 organization_id uuid NOT NULL, payload jsonb NOT NULL,
 fingerprint app.fingerprint NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(organization_id,request_id) REFERENCES app.sync_jobs(organization_id,request_id)
);
CREATE TABLE app.sync_shared_checks (
 organization_id uuid NOT NULL, snapshot_id uuid NOT NULL, rule_set_id uuid NOT NULL,
 check_id uuid NOT NULL, payload jsonb NOT NULL, fingerprint app.fingerprint NOT NULL,
 PRIMARY KEY(organization_id,snapshot_id,rule_set_id,check_id),
 FOREIGN KEY(organization_id,snapshot_id) REFERENCES app.batch_snapshots(organization_id,id),
 FOREIGN KEY(organization_id,rule_set_id) REFERENCES app.rule_sets(organization_id,id)
);
CREATE UNIQUE INDEX sync_shared_scope ON app.sync_shared_checks(organization_id,snapshot_id,rule_set_id,(payload->>'check_type'),(payload->>'subject')) WHERE payload->>'scope'='po_line';
CREATE TABLE app.sync_heartbeats (worker_id uuid PRIMARY KEY, observed_at timestamptz NOT NULL);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['sync_jobs','sync_envelopes','sync_results','sync_shared_checks','sync_heartbeats'] LOOP
 EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING (true) WITH CHECK (true)',t);
 EXECUTE format('GRANT SELECT,INSERT,UPDATE ON app.%I TO xs_gate',t);
 END LOOP;
 FOREACH t IN ARRAY ARRAY['sync_envelopes','sync_results','sync_shared_checks'] LOOP
 EXECUTE format('CREATE TRIGGER immutable_sync BEFORE UPDATE OR DELETE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite()',t);
 END LOOP;
 CREATE POLICY owner_read ON app.sync_jobs FOR SELECT TO xs_app USING(app.member_access(organization_id,false));
 GRANT SELECT ON app.sync_jobs TO xs_app;
END $$;
-- Retire the reference helper that accepts caller-supplied derived outcomes.
REVOKE EXECUTE ON FUNCTION app.import_result(uuid,uuid,uuid,app.fingerprint,jsonb,text) FROM xs_sync;
REVOKE EXECUTE ON FUNCTION app.dispatch_candidates(integer) FROM xs_sync;

CREATE FUNCTION app.sync_heartbeat(p_worker uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$ BEGIN
 INSERT INTO app.sync_heartbeats VALUES(p_worker,clock_timestamp()) ON CONFLICT(worker_id) DO UPDATE SET observed_at=excluded.observed_at;
 RETURN true;
END $$;
CREATE FUNCTION app.sync_ready() RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT EXISTS(SELECT 1 FROM app.sync_heartbeats WHERE observed_at>clock_timestamp()-interval '45 seconds')
$$;
CREATE FUNCTION app.sync_claim() RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE j app.sync_jobs;
BEGIN
 INSERT INTO app.sync_jobs(request_id,organization_id)
 SELECT d.request_id,d.organization_id FROM app.analysis_deliveries d WHERE d.state IN ('pending','submitted') AND NOT EXISTS(SELECT 1 FROM app.sync_jobs existing_job WHERE existing_job.request_id=d.request_id) ORDER BY d.next_attempt_at,d.id LIMIT 1000 FOR UPDATE OF d SKIP LOCKED ON CONFLICT DO NOTHING;
 SELECT * INTO j FROM app.sync_jobs WHERE state IN ('pending','running') AND next_attempt_at<=clock_timestamp() AND (lease_expires_at IS NULL OR lease_expires_at<=clock_timestamp()) ORDER BY next_attempt_at,request_id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN NULL; END IF;
 UPDATE app.sync_jobs SET generation=generation+1,lease_token=gen_random_uuid(),lease_expires_at=clock_timestamp()+interval '60 seconds', started_at=coalesce(started_at,clock_timestamp()),deadline=coalesce(deadline,clock_timestamp()+interval '30 minutes') WHERE request_id=j.request_id RETURNING * INTO j;
 RETURN to_jsonb(j);
END $$;
CREATE FUNCTION app.sync_owned(p_request uuid,p_token uuid,p_generation bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE j app.sync_jobs;
BEGIN
 SELECT * INTO j FROM app.sync_jobs WHERE request_id=p_request FOR UPDATE;
 RETURN FOUND AND j.state IN ('pending','running') AND j.lease_token=p_token AND j.generation=p_generation AND j.lease_expires_at>clock_timestamp();
END $$;
CREATE FUNCTION app.sync_renew(p_request uuid,p_token uuid,p_generation bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$ BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 UPDATE app.sync_jobs SET lease_expires_at=clock_timestamp()+interval '60 seconds' WHERE request_id=p_request;
 RETURN true;
END $$;
CREATE FUNCTION app.sync_authorized(p_request uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; s app.batch_snapshots; ids uuid[]; did uuid;
BEGIN
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 SELECT b.* INTO s FROM app.snapshot_analyses a JOIN app.batch_snapshots b ON b.organization_id=a.organization_id AND b.id=a.snapshot_id WHERE a.organization_id=r.organization_id AND a.id=r.snapshot_analysis_id;
 SELECT array_agg(value::uuid) INTO ids FROM jsonb_array_elements_text(s.composition->'completeness'->'included_document_ids');
 PERFORM id FROM app.organizations WHERE id=r.organization_id FOR SHARE;
 FOREACH did IN ARRAY coalesce(ids,'{}'::uuid[]) LOOP
  PERFORM document_id FROM app.document_validations WHERE organization_id=r.organization_id AND document_id=did FOR SHARE;
  PERFORM id FROM app.document_normalizations WHERE organization_id=r.organization_id AND document_id=did FOR SHARE;
  PERFORM id FROM app.documents WHERE organization_id=r.organization_id AND id=did FOR SHARE;
 END LOOP;

 RETURN cardinality(ids)>0 AND EXISTS(SELECT 1 FROM app.organizations WHERE id=r.organization_id AND validation_enabled) AND NOT EXISTS(
 SELECT 1 FROM unnest(ids) wanted LEFT JOIN app.documents d ON d.organization_id=r.organization_id AND d.id=wanted
 LEFT JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 LEFT JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id
 LEFT JOIN app.intake_operations op ON op.organization_id=d.organization_id AND op.occurrence_id=d.occurrence_id
 WHERE d.id IS NULL OR d.state<>'finalized' OR v.state IS DISTINCT FROM 'succeeded' OR v.policy_version IS DISTINCT FROM 'evidence-v1' OR v.validated_hash IS DISTINCT FROM d.content_hash OR n.state IS DISTINCT FROM 'succeeded' OR n.validated_hash IS DISTINCT FROM d.content_hash OR n.policy_version IS DISTINCT FROM v.policy_version OR op.state IS DISTINCT FROM 'admitted'
 OR NOT EXISTS(SELECT 1 FROM app.batch_finalization_documents f WHERE f.organization_id=r.organization_id AND f.batch_id=r.batch_id AND f.document_id=d.id AND f.disposition='included')
 OR NOT EXISTS(SELECT 1 FROM app.owner_occurrence_origins o WHERE o.organization_id=r.organization_id AND o.batch_id=r.batch_id AND o.occurrence_id=d.occurrence_id)) AND NOT EXISTS(
 SELECT 1 FROM jsonb_array_elements(s.composition->'completeness'->'evidence') e LEFT JOIN app.documents d ON d.organization_id=r.organization_id AND d.id=(e->>'document_id')::uuid LEFT JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id
 WHERE d.id IS NULL OR d.content_hash::text<>e->>'content_hash' OR n.id::text IS DISTINCT FROM e->>'normalization_id' OR n.state<>'succeeded');
END $$;
CREATE FUNCTION app.sync_sources(p_request uuid,p_token uuid,p_generation bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; s app.batch_snapshots; docs jsonb; corrections jsonb; lines jsonb; env jsonb;
BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN NULL; END IF;
 IF NOT app.sync_authorized(p_request) THEN RAISE EXCEPTION 'evidence_unavailable' USING ERRCODE='22023'; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 SELECT b.* INTO s FROM app.snapshot_analyses a JOIN app.batch_snapshots b ON b.organization_id=a.organization_id AND b.id=a.snapshot_id WHERE a.organization_id=r.organization_id AND a.id=r.snapshot_analysis_id;
 IF jsonb_array_length(s.composition->'registry')>100 OR jsonb_array_length(s.composition->'completeness'->'included_document_ids')>16 OR
 (SELECT coalesce(sum(d.byte_count),0) FROM app.documents d WHERE d.organization_id=r.organization_id AND d.id IN(SELECT value::uuid FROM jsonb_array_elements_text(s.composition->'completeness'->'included_document_ids')))>10000000 OR
 (SELECT count(*) FROM app.source_rows x JOIN app.source_records z ON z.organization_id=x.organization_id AND z.id=x.source_record_id WHERE x.organization_id=r.organization_id AND z.document_id IN(SELECT value::uuid FROM jsonb_array_elements_text(s.composition->'completeness'->'included_document_ids')))*jsonb_array_length(s.composition->'registry')>1000
 THEN RAISE EXCEPTION 'workflow_capacity_exceeded' USING ERRCODE='54000'; END IF;
 SELECT payload INTO env FROM app.sync_envelopes WHERE request_id=p_request;
 IF env IS NOT NULL THEN RETURN jsonb_build_object('envelope',env); END IF;
 SELECT jsonb_agg(jsonb_build_object('document_id',d.id,'occurrence_id',d.occurrence_id,'content_hash',d.content_hash,'normalization_id',n.id,'profile',v.detected_profile,'storage_key',d.storage_key,'byte_count',d.byte_count,
 'source_records',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') FROM app.source_records x WHERE x.organization_id=r.organization_id AND x.document_id=d.id),
 'source_rows',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.record_number,x.id),'[]') FROM app.source_rows x JOIN app.source_records z ON z.organization_id=x.organization_id AND z.id=x.source_record_id WHERE x.organization_id=r.organization_id AND z.document_id=d.id),
 'normalization_references',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') FROM app.normalization_references x WHERE x.organization_id=r.organization_id AND x.normalization_id=n.id)) ORDER BY d.id) INTO docs
 FROM app.documents d JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 WHERE d.organization_id=r.organization_id AND d.id IN(SELECT value::uuid FROM jsonb_array_elements_text(s.composition->'completeness'->'included_document_ids'));
 SELECT coalesce(jsonb_agg(to_jsonb(cmd)||jsonb_build_object('operations',(SELECT jsonb_agg(to_jsonb(op) ORDER BY ordinal) FROM app.case_correction_operations op WHERE op.organization_id=cmd.organization_id AND op.command_id=cmd.id)) ORDER BY cmd.created_at,cmd.id),'[]') INTO corrections
 FROM app.case_correction_commands cmd JOIN app.case_revisions rev ON rev.organization_id=cmd.organization_id AND rev.id=cmd.revision_id
 JOIN jsonb_array_elements(s.composition->'registry') member ON member->>'case_id'=cmd.case_id::text
 WHERE cmd.organization_id=r.organization_id AND cmd.changed AND rev.revision<=(member->>'input_revision')::bigint;
 SELECT coalesce(jsonb_agg(jsonb_build_object('line_id',l.id::text,'source_row_id',l.source_row_id::text,'case_id',l.case_id::text) ORDER BY l.id),'[]') INTO lines
 FROM app.case_lines l JOIN jsonb_array_elements(s.composition->'registry') member ON member->>'case_id'=l.case_id::text
 WHERE l.organization_id=r.organization_id AND EXISTS(SELECT 1 FROM jsonb_array_elements(member->'lines') x WHERE x->>'line_id'=l.id::text);
 RETURN jsonb_build_object('request',r.input_payload,'request_fingerprint',r.input_fingerprint,'context',s.composition,'documents',docs,'corrections',corrections,'line_sources',lines);
END $$;
CREATE FUNCTION app.sync_freeze(p_request uuid,p_token uuid,p_generation bigint,p_payload jsonb) RETURNS boolean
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
CREATE FUNCTION app.sync_observe(p_request uuid,p_token uuid,p_generation bigint,p_job uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE previous uuid;
BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 SELECT workflow_job_id INTO previous FROM app.sync_jobs WHERE request_id=p_request;
 IF p_job IS NULL OR (previous IS NOT NULL AND previous<>p_job) THEN RAISE EXCEPTION 'workflow_job_conflict' USING ERRCODE='22023'; END IF;
 UPDATE app.sync_jobs SET workflow_job_id=p_job WHERE request_id=p_request;
 RETURN true;
END $$;
CREATE FUNCTION app.sync_dispatch(p_request uuid,p_token uuid,p_generation bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$ BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 IF NOT app.sync_authorized(p_request) THEN RAISE EXCEPTION 'evidence_unavailable' USING ERRCODE='22023'; END IF;
 UPDATE app.sync_jobs SET attempts=attempts+1 WHERE request_id=p_request AND attempts<5 AND deadline>clock_timestamp();
 RETURN FOUND;
END $$;
CREATE FUNCTION app.sync_transition(p_request uuid,p_token uuid,p_generation bigint,p_state text,p_action text,p_error text,p_delay integer,p_count boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; j app.sync_jobs;
BEGIN
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 -- All business writers acquire batch/case authority before the delivery lock.
 PERFORM id FROM app.batches WHERE organization_id=r.organization_id AND id=r.batch_id FOR UPDATE;
 PERFORM id FROM app.cases WHERE organization_id=r.organization_id AND id=r.case_id FOR UPDATE;
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 SELECT * INTO j FROM app.sync_jobs WHERE request_id=p_request;
 IF p_count OR p_state NOT IN ('pending','running','failed') OR p_action NOT IN ('submit','poll') OR p_delay NOT BETWEEN 0 AND 60 OR (p_error IS NOT NULL AND p_error !~ '^[a-z][a-z0-9_]{0,79}$') THEN RAISE EXCEPTION 'invalid_transition'; END IF;
 UPDATE app.sync_jobs SET state=p_state,action=p_action,last_error=p_error,attempts=attempts+CASE WHEN p_count THEN 1 ELSE 0 END,observed_at=clock_timestamp(),next_attempt_at=clock_timestamp()+make_interval(secs=>p_delay),lease_token=NULL,lease_expires_at=NULL WHERE request_id=p_request;
 UPDATE app.analysis_deliveries SET state=CASE WHEN p_state='failed' THEN 'failed' WHEN p_action='poll' THEN 'submitted' ELSE 'pending' END,attempts=j.attempts+CASE WHEN p_count THEN 1 ELSE 0 END,last_error=p_error,next_attempt_at=clock_timestamp()+make_interval(secs=>p_delay) WHERE request_id=p_request;
 UPDATE app.cases SET processing=CASE WHEN p_state='failed' THEN 'failed' WHEN p_state='running' THEN 'running' ELSE 'queued' END WHERE organization_id=r.organization_id AND id=r.case_id AND active_request_id=p_request AND version=r.expected_case_version AND rejected_at IS NULL;
 RETURN true;
END $$;
CREATE FUNCTION app.sync_import(p_request uuid,p_token uuid,p_generation bigint,p_payload jsonb) RETURNS boolean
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
CREATE FUNCTION app.sync_pending_promotion(p_limit integer) RETURNS SETOF uuid
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT request_id FROM app.sync_jobs WHERE state='completed' AND disposition='stored_unpromoted' ORDER BY observed_at,request_id LIMIT least(greatest(p_limit,0),100)
$$;
DO $$ DECLARE f regprocedure; BEGIN
 FOR f IN SELECT p.oid::regprocedure FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='app' AND p.proname LIKE 'sync_%' LOOP
 EXECUTE format('ALTER FUNCTION %s OWNER TO xs_gate',f);
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC',f);
 IF f::text NOT LIKE '%sync_owned%' THEN EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO xs_sync',f); END IF;
 END LOOP;
END $$;
GRANT EXECUTE ON FUNCTION app.sync_ready() TO xs_app;
