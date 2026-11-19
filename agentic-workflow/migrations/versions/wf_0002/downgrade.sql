DROP FUNCTION workflow.fail(uuid,uuid,bigint,text,boolean);
DROP FUNCTION workflow.observe(uuid,uuid,bigint,jsonb);
DROP FUNCTION workflow.recover();
DROP FUNCTION workflow.heartbeat(uuid);
DROP TABLE workflow.workers;
ALTER TABLE workflow.job_attempts DROP COLUMN observations, DROP COLUMN lease_generation;
ALTER TABLE workflow.jobs DROP CONSTRAINT jobs_cap, DROP CONSTRAINT jobs_output, DROP CONSTRAINT jobs_progress_bound;
CREATE OR REPLACE FUNCTION workflow.claim(p_token uuid, p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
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
CREATE OR REPLACE FUNCTION workflow.finish(p_job uuid,p_token uuid,p_generation bigint,p_result jsonb,p_error text DEFAULT NULL) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 UPDATE workflow.jobs SET state=CASE WHEN p_error IS NULL THEN 'completed' ELSE 'failed' END,
 result=p_result,terminal_error=p_error,lease_token=NULL,lease_expires_at=NULL
 WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp();
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE workflow.job_attempts SET ended_at=clock_timestamp(),error_code=p_error WHERE job_id=p_job AND lease_token=p_token AND ended_at IS NULL;
 RETURN true;
END $$;

CREATE OR REPLACE FUNCTION workflow.renew(p_job uuid,p_token uuid,p_generation bigint,p_progress jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 UPDATE workflow.jobs SET progress=p_progress,lease_expires_at=clock_timestamp()+interval '60 seconds'
 WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp();
 RETURN FOUND;
END $$;
