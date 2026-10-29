-- Reference job storage and fenced SQL operations; not a worker implementation.
SET ROLE xs_workflow_owner;
CREATE TABLE workflow.jobs (
    id uuid PRIMARY KEY,
    request_id uuid NOT NULL UNIQUE,
    organization_id uuid NOT NULL,
    case_id uuid NOT NULL,
    input_payload jsonb NOT NULL,
    input_fingerprint text NOT NULL CHECK (input_fingerprint ~ '^[0-9a-f]{64}$'),
    schema_version text NOT NULL,
    business_pack_id text NOT NULL,
    pack_version text NOT NULL,
    state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','running','completed','failed')),
    available_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count>=0),
    attempt_limit integer NOT NULL DEFAULT 3 CHECK (attempt_limit>0 AND attempt_count<=attempt_limit),
    lease_token uuid,
    lease_generation bigint NOT NULL DEFAULT 0 CHECK (lease_generation>=0),
    lease_expires_at timestamptz,
    progress jsonb,
    result jsonb,
    terminal_error text,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (state<>'running' OR (lease_token IS NOT NULL AND lease_expires_at IS NOT NULL))
);
CREATE TABLE workflow.job_attempts (
    id uuid PRIMARY KEY,
    job_id uuid NOT NULL REFERENCES workflow.jobs(id),
    attempt_number integer NOT NULL CHECK (attempt_number>0),
    lease_token uuid NOT NULL,
    started_at timestamptz NOT NULL,
    ended_at timestamptz,
    error_code text,
    UNIQUE (job_id,attempt_number)
);
CREATE INDEX jobs_ready ON workflow.jobs(available_at,id) WHERE state='queued';
CREATE INDEX jobs_expired ON workflow.jobs(lease_expires_at,id) WHERE state='running';
ALTER TABLE workflow.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE workflow.jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY workflow_service ON workflow.jobs TO xs_workflow_owner, xs_workflow USING (true) WITH CHECK (true);
ALTER TABLE workflow.job_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE workflow.job_attempts FORCE ROW LEVEL SECURITY;
CREATE POLICY workflow_service ON workflow.job_attempts TO xs_workflow_owner, xs_workflow USING (true) WITH CHECK (true);
CREATE FUNCTION workflow.protect_input() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF ROW(NEW.id,NEW.request_id,NEW.organization_id,NEW.case_id,NEW.input_payload,NEW.input_fingerprint,NEW.schema_version,NEW.business_pack_id,NEW.pack_version)
 IS DISTINCT FROM ROW(OLD.id,OLD.request_id,OLD.organization_id,OLD.case_id,OLD.input_payload,OLD.input_fingerprint,OLD.schema_version,OLD.business_pack_id,OLD.pack_version)
 THEN RAISE EXCEPTION 'immutable job input' USING ERRCODE='55000'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER immutable_job_input BEFORE UPDATE ON workflow.jobs FOR EACH ROW EXECUTE FUNCTION workflow.protect_input();
CREATE FUNCTION workflow.claim(p_token uuid, p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs;
BEGIN
 IF p_token IS NULL OR p_lease<=interval '0 seconds' OR p_lease>interval '5 minutes' THEN RAISE EXCEPTION 'invalid lease'; END IF;
 -- Exhausted expired jobs become terminal, not permanently unclaimable running jobs.
 UPDATE workflow.job_attempts a SET ended_at=clock_timestamp(),error_code='lease_expired_attempt_limit' FROM workflow.jobs expired WHERE a.job_id=expired.id AND a.ended_at IS NULL AND expired.state='running' AND expired.lease_expires_at<=clock_timestamp() AND expired.attempt_count>=expired.attempt_limit;
 UPDATE workflow.jobs SET state='failed',terminal_error='lease_expired_attempt_limit',lease_token=NULL,lease_expires_at=NULL
 WHERE state='running' AND lease_expires_at<=clock_timestamp() AND attempt_count>=attempt_limit;
 SELECT * INTO j FROM workflow.jobs
 WHERE attempt_count<attempt_limit AND ((state='queued' AND available_at<=clock_timestamp()) OR (state='running' AND lease_expires_at<=clock_timestamp()))
 ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN; END IF;
 UPDATE workflow.job_attempts SET ended_at=clock_timestamp(),error_code='lease_expired' WHERE job_id=j.id AND ended_at IS NULL;
 UPDATE workflow.jobs SET state='running',lease_token=p_token,lease_generation=lease_generation+1,
 lease_expires_at=clock_timestamp()+p_lease,attempt_count=attempt_count+1 WHERE id=j.id RETURNING * INTO j;
 INSERT INTO workflow.job_attempts VALUES (gen_random_uuid(),j.id,j.attempt_count,p_token,clock_timestamp(),NULL,NULL);
 RETURN NEXT j;
END $$;
CREATE FUNCTION workflow.renew(p_job uuid,p_token uuid,p_generation bigint,p_progress jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 UPDATE workflow.jobs SET progress=p_progress,lease_expires_at=clock_timestamp()+interval '60 seconds'
 WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp();
 RETURN FOUND;
END $$;
CREATE FUNCTION workflow.finish(p_job uuid,p_token uuid,p_generation bigint,p_result jsonb,p_error text DEFAULT NULL) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 UPDATE workflow.jobs SET state=CASE WHEN p_error IS NULL THEN 'completed' ELSE 'failed' END,
 result=p_result,terminal_error=p_error,lease_token=NULL,lease_expires_at=NULL
 WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp();
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE workflow.job_attempts SET ended_at=clock_timestamp(),error_code=p_error WHERE job_id=p_job AND lease_token=p_token AND ended_at IS NULL;
 RETURN true;
END $$;
RESET ROLE;
GRANT USAGE ON SCHEMA workflow TO xs_workflow;
GRANT SELECT ON ALL TABLES IN SCHEMA workflow TO xs_workflow;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA workflow FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.claim(uuid,interval),workflow.renew(uuid,uuid,bigint,jsonb),workflow.finish(uuid,uuid,bigint,jsonb,text) TO xs_workflow;
-- HTTP submission/retry adapter (045) inserts as a separate controlled capability;
-- no runtime receives unguarded UPDATE or DELETE on jobs.

CREATE FUNCTION workflow.enqueue(p_job uuid,p_request uuid,p_org uuid,p_case uuid,p_payload jsonb,p_fingerprint text,p_schema text,p_pack text,p_version text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE prior workflow.jobs;
BEGIN
 INSERT INTO workflow.jobs(id,request_id,organization_id,case_id,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version)
 VALUES(p_job,p_request,p_org,p_case,p_payload,p_fingerprint,p_schema,p_pack,p_version) ON CONFLICT(request_id) DO NOTHING;
 SELECT * INTO prior FROM workflow.jobs WHERE request_id=p_request;
 IF ROW(prior.organization_id,prior.case_id,prior.input_payload,prior.input_fingerprint,prior.schema_version,prior.business_pack_id,prior.pack_version)
 IS DISTINCT FROM ROW(p_org,p_case,p_payload,p_fingerprint,p_schema,p_pack,p_version)
 THEN RAISE EXCEPTION 'request payload conflict' USING ERRCODE='23505'; END IF;
 RETURN prior.id;
END $$;
ALTER FUNCTION workflow.enqueue(uuid,uuid,uuid,uuid,jsonb,text,text,text,text) OWNER TO xs_workflow_owner;
REVOKE ALL ON FUNCTION workflow.enqueue(uuid,uuid,uuid,uuid,jsonb,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.enqueue(uuid,uuid,uuid,uuid,jsonb,text,text,text,text) TO xs_workflow;
