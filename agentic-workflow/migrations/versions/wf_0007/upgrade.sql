ALTER TABLE workflow.jobs ALTER COLUMN job_kind SET EXPRESSION AS
 (CASE WHEN input_payload->>'transport_version'='durable-business-v2' THEN 'business'
       WHEN input_payload->>'transport_version'='durable-business-v3' THEN 'matching'
       WHEN input_payload->>'transport_version'='durable-business-v4' THEN 'pdf' ELSE 'skeleton' END);
ALTER TABLE workflow.workers ADD COLUMN extraction_version text CHECK(extraction_version='business-pipeline-v3');
CREATE FUNCTION workflow.pdf_heartbeat(p_worker uuid,p_matching boolean DEFAULT false) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 INSERT INTO workflow.workers(id,heartbeat_at,business_version,matching_version,extraction_version) VALUES(p_worker,clock_timestamp(),'business-pipeline-v1',CASE WHEN p_matching THEN 'business-pipeline-v2' END,'business-pipeline-v3')
 ON CONFLICT(id) DO UPDATE SET heartbeat_at=excluded.heartbeat_at,business_version=excluded.business_version,matching_version=excluded.matching_version,extraction_version=excluded.extraction_version;
 DELETE FROM workflow.workers WHERE heartbeat_at<clock_timestamp()-interval '1 day';
$$;

CREATE OR REPLACE FUNCTION workflow.claim_business(p_token uuid,p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs;
BEGIN
 IF p_token IS NULL OR p_lease IS DISTINCT FROM interval '60 seconds' THEN RAISE EXCEPTION 'invalid lease'; END IF;
 SELECT * INTO j FROM workflow.jobs WHERE job_kind NOT IN ('matching','pdf') AND state='queued' AND available_at<=clock_timestamp() AND attempt_count<attempt_limit
 ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN; END IF;
 UPDATE workflow.jobs SET state='running',lease_token=p_token,lease_generation=lease_generation+1,
 lease_expires_at=clock_timestamp()+p_lease,attempt_count=attempt_count+1,progress=NULL WHERE id=j.id RETURNING * INTO j;
 INSERT INTO workflow.job_attempts(id,job_id,attempt_number,lease_token,started_at,lease_generation)
 VALUES(gen_random_uuid(),j.id,j.attempt_count,p_token,clock_timestamp(),j.lease_generation);
 RETURN NEXT j;
END $$;
CREATE OR REPLACE FUNCTION workflow.claim_matching(p_token uuid,p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs;
BEGIN
 IF p_token IS NULL OR p_lease IS DISTINCT FROM interval '60 seconds' THEN RAISE EXCEPTION 'invalid lease'; END IF;
 SELECT * INTO j FROM workflow.jobs WHERE job_kind<>'pdf' AND state='queued' AND available_at<=clock_timestamp() AND attempt_count<attempt_limit
 ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN; END IF;
 UPDATE workflow.jobs SET state='running',lease_token=p_token,lease_generation=lease_generation+1,
 lease_expires_at=clock_timestamp()+p_lease,attempt_count=attempt_count+1,progress=NULL WHERE id=j.id RETURNING * INTO j;
 INSERT INTO workflow.job_attempts(id,job_id,attempt_number,lease_token,started_at,lease_generation)
 VALUES(gen_random_uuid(),j.id,j.attempt_count,p_token,clock_timestamp(),j.lease_generation);
 RETURN NEXT j;
END $$;
CREATE FUNCTION workflow.claim_pdf(p_token uuid,p_matching boolean DEFAULT false,p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs;
BEGIN
 IF p_token IS NULL OR p_lease IS DISTINCT FROM interval '60 seconds' THEN RAISE EXCEPTION 'invalid lease'; END IF;
 SELECT * INTO j FROM workflow.jobs WHERE (job_kind<>'matching' OR p_matching) AND state='queued' AND available_at<=clock_timestamp() AND attempt_count<attempt_limit
 ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN; END IF;
 UPDATE workflow.jobs SET state='running',lease_token=p_token,lease_generation=lease_generation+1,
 lease_expires_at=clock_timestamp()+p_lease,attempt_count=attempt_count+1,progress=NULL WHERE id=j.id RETURNING * INTO j;
 INSERT INTO workflow.job_attempts(id,job_id,attempt_number,lease_token,started_at,lease_generation)
 VALUES(gen_random_uuid(),j.id,j.attempt_count,p_token,clock_timestamp(),j.lease_generation);
 RETURN NEXT j;
END $$;
CREATE OR REPLACE FUNCTION workflow.finish(p_job uuid,p_token uuid,p_generation bigint,p_result jsonb,p_error text DEFAULT NULL) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF p_error IS NOT NULL THEN RETURN workflow.fail(p_job,p_token,p_generation,p_error,false); END IF;
 IF EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND job_kind IN('business','matching','pdf') AND (p_result->>'transport_version' IS DISTINCT FROM input_payload->>'transport_version' OR p_result->>'request_id' IS DISTINCT FROM request_id::text OR p_result->>'organization_id' IS DISTINCT FROM organization_id::text OR p_result->>'case_id' IS DISTINCT FROM case_id::text)) THEN RAISE EXCEPTION 'business_result_identity_mismatch'; END IF;
 IF p_result IS NULL OR jsonb_typeof(p_result)<>'object' OR octet_length(p_result::text)>(SELECT CASE WHEN job_kind IN('business','matching','pdf') THEN 33554432 ELSE 4194304 END FROM workflow.jobs WHERE id=p_job) THEN RAISE EXCEPTION 'invalid output'; END IF;
 UPDATE workflow.jobs SET state='completed',result=p_result,terminal_error=NULL,lease_token=NULL,lease_expires_at=NULL
 WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp();
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE workflow.job_attempts SET ended_at=clock_timestamp() WHERE job_id=p_job AND lease_token=p_token AND ended_at IS NULL;
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION workflow.claim_pdf(uuid,boolean,interval),workflow.pdf_heartbeat(uuid,boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.claim_pdf(uuid,boolean,interval),workflow.pdf_heartbeat(uuid,boolean) TO xs_workflow;
