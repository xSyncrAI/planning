CREATE SEQUENCE app.progress_revision;
GRANT USAGE ON SEQUENCE app.progress_revision TO xs_gate;
ALTER TABLE app.sync_jobs ADD COLUMN progress_revision bigint NOT NULL DEFAULT 0;
CREATE FUNCTION app.advance_progress_revision() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$ BEGIN
 NEW.progress_revision:=nextval('app.progress_revision'); RETURN NEW;
END $$;
ALTER FUNCTION app.advance_progress_revision() OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.advance_progress_revision() FROM PUBLIC;
CREATE TRIGGER advance_progress_revision BEFORE INSERT OR UPDATE ON app.sync_jobs FOR EACH ROW EXECUTE FUNCTION app.advance_progress_revision();
CREATE TABLE app.stage_projections (
 organization_id uuid NOT NULL, request_id uuid PRIMARY KEY,
 workflow_job_id uuid NOT NULL, generation bigint NOT NULL CHECK(generation BETWEEN 1 AND 3),
 sequence bigint NOT NULL CHECK(sequence BETWEEN 1 AND 1000000),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object' AND octet_length(payload::text)<=16384),
 last_progress_at timestamptz NOT NULL,
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(organization_id,request_id) REFERENCES app.sync_jobs(organization_id,request_id)
);
ALTER TABLE app.stage_projections ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.stage_projections FORCE ROW LEVEL SECURITY;
CREATE POLICY gate_access ON app.stage_projections TO xs_gate USING(true) WITH CHECK(true);
CREATE POLICY owner_read ON app.stage_projections FOR SELECT TO xs_app USING(app.member_access(organization_id,false));
GRANT SELECT,INSERT,UPDATE ON app.stage_projections TO xs_gate;
GRANT SELECT ON app.stage_projections TO xs_app;
CREATE FUNCTION app.sync_progress(p_request uuid,p_token uuid,p_generation bigint,p_payload jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE j app.sync_jobs; e app.sync_envelopes;
BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 SELECT * INTO j FROM app.sync_jobs WHERE request_id=p_request;
 SELECT * INTO e FROM app.sync_envelopes WHERE request_id=p_request;
 IF p_payload->>'progress_version' IS DISTINCT FROM 'stage-observation-v1' OR p_payload->>'request_id' IS DISTINCT FROM p_request::text OR p_payload->>'organization_id' IS DISTINCT FROM j.organization_id::text OR p_payload->>'job_id' IS DISTINCT FROM j.workflow_job_id::text OR p_payload->>'envelope_fingerprint' IS DISTINCT FROM e.fingerprint::text THEN RAISE EXCEPTION 'progress_identity_mismatch' USING ERRCODE='22023'; END IF;
 INSERT INTO app.stage_projections(organization_id,request_id,workflow_job_id,generation,sequence,payload,last_progress_at)
 VALUES(j.organization_id,p_request,j.workflow_job_id,(p_payload->>'attempt_generation')::bigint,(p_payload->>'sequence')::bigint,p_payload,(p_payload->>'last_progress_at')::timestamptz)
 ON CONFLICT(request_id) DO UPDATE SET generation=excluded.generation,sequence=excluded.sequence,payload=excluded.payload,last_progress_at=excluded.last_progress_at,observed_at=clock_timestamp()
 WHERE (app.stage_projections.generation,app.stage_projections.sequence)<(excluded.generation,excluded.sequence);
 UPDATE app.sync_jobs SET observed_at=clock_timestamp() WHERE request_id=p_request;
 RETURN true;
END $$;
ALTER FUNCTION app.sync_progress(uuid,uuid,bigint,jsonb) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.sync_progress(uuid,uuid,bigint,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.sync_progress(uuid,uuid,bigint,jsonb) TO xs_sync;
CREATE INDEX analysis_progress_discovery ON app.analysis_submissions(organization_id,id);
