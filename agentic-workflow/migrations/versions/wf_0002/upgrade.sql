-- Durable workflow transitions. Published wf_0001 remains immutable.
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM workflow.jobs WHERE attempt_limit>3) THEN
  RAISE EXCEPTION 'Workflow preflight: attempt limits exceed three';
 END IF;
END $$;
ALTER TABLE workflow.jobs ADD CONSTRAINT jobs_cap CHECK (attempt_limit<=3);
ALTER TABLE workflow.jobs ADD CONSTRAINT jobs_output CHECK (
 (state='completed' AND result IS NOT NULL AND terminal_error IS NULL) OR
 (state='failed' AND result IS NULL AND terminal_error IS NOT NULL) OR
 (state IN ('queued','running') AND result IS NULL AND terminal_error IS NULL));
ALTER TABLE workflow.jobs ADD CONSTRAINT jobs_progress_bound CHECK (progress IS NULL OR (jsonb_typeof(progress)='object' AND octet_length(progress::text)<=4096));
ALTER TABLE workflow.job_attempts ADD COLUMN lease_generation bigint NOT NULL DEFAULT 0;
ALTER TABLE workflow.job_attempts ADD COLUMN observations jsonb NOT NULL DEFAULT '{"complete":false,"attempts":[]}';
ALTER TABLE workflow.job_attempts ADD CONSTRAINT attempts_observations_bound CHECK
 (jsonb_typeof(observations)='object' AND octet_length(observations::text)<=16384);
CREATE TABLE workflow.workers (id uuid PRIMARY KEY, heartbeat_at timestamptz NOT NULL);
ALTER TABLE workflow.workers ENABLE ROW LEVEL SECURITY;
ALTER TABLE workflow.workers FORCE ROW LEVEL SECURITY;
CREATE POLICY workflow_service ON workflow.workers TO xs_workflow_owner,xs_workflow USING(true) WITH CHECK(true);
GRANT SELECT ON workflow.workers TO xs_workflow;
CREATE FUNCTION workflow.heartbeat(p_worker uuid) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 INSERT INTO workflow.workers VALUES(p_worker,clock_timestamp()) ON CONFLICT(id) DO UPDATE SET heartbeat_at=excluded.heartbeat_at;
 DELETE FROM workflow.workers WHERE heartbeat_at<clock_timestamp()-interval '1 day';
$$;
CREATE OR REPLACE FUNCTION workflow.claim(p_token uuid,p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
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
CREATE FUNCTION workflow.recover() RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs; n integer:=0;
BEGIN
 FOR j IN SELECT * FROM workflow.jobs WHERE state='running' AND lease_expires_at<=clock_timestamp()
 ORDER BY lease_expires_at,id FOR UPDATE SKIP LOCKED LIMIT 20 LOOP
  UPDATE workflow.job_attempts SET ended_at=clock_timestamp(),error_code='lease_expired'
   WHERE job_id=j.id AND attempt_number=j.attempt_count AND ended_at IS NULL;
  UPDATE workflow.jobs SET state=CASE WHEN attempt_count>=attempt_limit THEN 'failed' ELSE 'queued' END,
   terminal_error=CASE WHEN attempt_count>=attempt_limit THEN 'lease_expired_attempt_limit' ELSE NULL END,
   available_at=clock_timestamp()+CASE WHEN attempt_count=1 THEN interval '5 seconds' ELSE interval '15 seconds' END,
   lease_token=NULL,lease_expires_at=NULL,progress=NULL WHERE id=j.id;
  n:=n+1;
 END LOOP;
 RETURN n;
END $$;
CREATE FUNCTION workflow.observe(p_job uuid,p_token uuid,p_generation bigint,p_observations jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp() FOR UPDATE;
 IF NOT FOUND THEN RETURN false; END IF;
 IF NOT EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND lease_expires_at>clock_timestamp()) THEN RETURN false; END IF;
 UPDATE workflow.job_attempts SET observations=p_observations WHERE job_id=p_job AND lease_token=p_token AND lease_generation=p_generation AND ended_at IS NULL;
 RETURN FOUND;
END $$;
CREATE FUNCTION workflow.fail(p_job uuid,p_token uuid,p_generation bigint,p_error text,p_retryable boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs; retry boolean;
BEGIN
 IF p_error IS NULL OR p_error !~ '^[a-z][a-z0-9_]{0,79}$' THEN RAISE EXCEPTION 'invalid error'; END IF;
 SELECT * INTO j FROM workflow.jobs WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp() FOR UPDATE;
 IF NOT FOUND OR j.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 retry:=p_retryable IS TRUE AND p_error IN ('provider_unavailable','retry_wait_exceeds_deadline','transient_evidence_failure') AND j.attempt_count<j.attempt_limit;
 UPDATE workflow.jobs SET state=CASE WHEN retry THEN 'queued' ELSE 'failed' END,
 terminal_error=CASE WHEN retry THEN NULL ELSE p_error END,
 available_at=clock_timestamp()+CASE WHEN attempt_count=1 THEN interval '5 seconds' ELSE interval '15 seconds' END,
 progress=NULL,lease_token=NULL,lease_expires_at=NULL WHERE id=j.id;
 UPDATE workflow.job_attempts SET ended_at=clock_timestamp(),error_code=p_error WHERE job_id=j.id AND attempt_number=j.attempt_count AND ended_at IS NULL;
 RETURN true;
END $$;
CREATE OR REPLACE FUNCTION workflow.finish(p_job uuid,p_token uuid,p_generation bigint,p_result jsonb,p_error text DEFAULT NULL) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF p_error IS NOT NULL THEN RETURN workflow.fail(p_job,p_token,p_generation,p_error,false); END IF;
 IF p_result IS NULL OR jsonb_typeof(p_result)<>'object' OR octet_length(p_result::text)>4194304 THEN RAISE EXCEPTION 'invalid output'; END IF;
 UPDATE workflow.jobs SET state='completed',result=p_result,terminal_error=NULL,lease_token=NULL,lease_expires_at=NULL
 WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp();
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE workflow.job_attempts SET ended_at=clock_timestamp() WHERE job_id=p_job AND lease_token=p_token AND ended_at IS NULL;
 RETURN true;
END $$;
REVOKE EXECUTE ON FUNCTION workflow.heartbeat(uuid),workflow.recover(),workflow.observe(uuid,uuid,bigint,jsonb),workflow.fail(uuid,uuid,bigint,text,boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.heartbeat(uuid),workflow.recover(),workflow.observe(uuid,uuid,bigint,jsonb),workflow.fail(uuid,uuid,bigint,text,boolean) TO xs_workflow;

CREATE OR REPLACE FUNCTION workflow.renew(p_job uuid,p_token uuid,p_generation bigint,p_progress jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 UPDATE workflow.jobs SET progress=p_progress,lease_expires_at=clock_timestamp()+interval '60 seconds'
 WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp();
 RETURN FOUND;
END $$;
