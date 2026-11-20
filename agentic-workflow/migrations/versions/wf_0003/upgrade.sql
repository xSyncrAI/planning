ALTER TABLE workflow.jobs ADD COLUMN job_kind text GENERATED ALWAYS AS
 (CASE WHEN input_payload->>'transport_version'='durable-business-v2' THEN 'business' ELSE 'skeleton' END) STORED;
ALTER TABLE workflow.workers ADD COLUMN business_version text CHECK(business_version='business-pipeline-v1');
CREATE FUNCTION workflow.business_heartbeat(p_worker uuid) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 INSERT INTO workflow.workers(id,heartbeat_at,business_version) VALUES(p_worker,clock_timestamp(),'business-pipeline-v1')
 ON CONFLICT(id) DO UPDATE SET heartbeat_at=excluded.heartbeat_at,business_version=excluded.business_version;
 DELETE FROM workflow.workers WHERE heartbeat_at<clock_timestamp()-interval '1 day';
$$;
REVOKE ALL ON FUNCTION workflow.business_heartbeat(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.business_heartbeat(uuid) TO xs_workflow;
CREATE OR REPLACE FUNCTION workflow.finish(p_job uuid,p_token uuid,p_generation bigint,p_result jsonb,p_error text DEFAULT NULL) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF p_error IS NOT NULL THEN RETURN workflow.fail(p_job,p_token,p_generation,p_error,false); END IF;
 IF EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND job_kind='business' AND (p_result->>'transport_version' IS DISTINCT FROM 'durable-business-v2' OR p_result->>'request_id' IS DISTINCT FROM request_id::text OR p_result->>'organization_id' IS DISTINCT FROM organization_id::text OR p_result->>'case_id' IS DISTINCT FROM case_id::text)) THEN RAISE EXCEPTION 'business_result_identity_mismatch'; END IF;
 IF p_result IS NULL OR jsonb_typeof(p_result)<>'object' OR octet_length(p_result::text)>(SELECT CASE WHEN job_kind='business' THEN 33554432 ELSE 4194304 END FROM workflow.jobs WHERE id=p_job) THEN RAISE EXCEPTION 'invalid output'; END IF;
 UPDATE workflow.jobs SET state='completed',result=p_result,terminal_error=NULL,lease_token=NULL,lease_expires_at=NULL
 WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp();
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE workflow.job_attempts SET ended_at=clock_timestamp() WHERE job_id=p_job AND lease_token=p_token AND ended_at IS NULL;
 RETURN true;
END $$;
CREATE OR REPLACE FUNCTION workflow.claim(p_token uuid,p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs;
BEGIN
 IF p_token IS NULL OR p_lease IS DISTINCT FROM interval '60 seconds' THEN RAISE EXCEPTION 'invalid lease'; END IF;
 SELECT * INTO j FROM workflow.jobs WHERE job_kind='skeleton' AND state='queued' AND available_at<=clock_timestamp() AND attempt_count<attempt_limit
 ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN; END IF;
 UPDATE workflow.jobs SET state='running',lease_token=p_token,lease_generation=lease_generation+1,
 lease_expires_at=clock_timestamp()+p_lease,attempt_count=attempt_count+1,progress=NULL WHERE id=j.id RETURNING * INTO j;
 INSERT INTO workflow.job_attempts(id,job_id,attempt_number,lease_token,started_at,lease_generation)
 VALUES(gen_random_uuid(),j.id,j.attempt_count,p_token,clock_timestamp(),j.lease_generation);
 RETURN NEXT j;
END $$;
CREATE FUNCTION workflow.claim_business(p_token uuid,p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs;
BEGIN
 IF p_token IS NULL OR p_lease IS DISTINCT FROM interval '60 seconds' THEN RAISE EXCEPTION 'invalid lease'; END IF;
 SELECT * INTO j FROM workflow.jobs WHERE state='queued' AND available_at<=clock_timestamp() AND attempt_count<attempt_limit
 ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN; END IF;
 UPDATE workflow.jobs SET state='running',lease_token=p_token,lease_generation=lease_generation+1,
 lease_expires_at=clock_timestamp()+p_lease,attempt_count=attempt_count+1,progress=NULL WHERE id=j.id RETURNING * INTO j;
 INSERT INTO workflow.job_attempts(id,job_id,attempt_number,lease_token,started_at,lease_generation)
 VALUES(gen_random_uuid(),j.id,j.attempt_count,p_token,clock_timestamp(),j.lease_generation);
 RETURN NEXT j;
END $$;
REVOKE ALL ON FUNCTION workflow.claim_business(uuid,interval) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.claim_business(uuid,interval) TO xs_workflow;
