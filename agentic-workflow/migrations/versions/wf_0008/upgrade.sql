CREATE TABLE workflow.stage_snapshots (
 job_id uuid NOT NULL REFERENCES workflow.jobs(id),
 generation bigint NOT NULL CHECK(generation BETWEEN 1 AND 3),
 sequence bigint NOT NULL CHECK(sequence BETWEEN 1 AND 1000000),
 stages jsonb NOT NULL CHECK(jsonb_typeof(stages)='array' AND jsonb_array_length(stages) BETWEEN 1 AND 4 AND octet_length(stages::text)<=8192),
 last_progress_at timestamptz NOT NULL,
 PRIMARY KEY(job_id,generation)
);
REVOKE ALL ON workflow.stage_snapshots FROM PUBLIC;
GRANT SELECT ON workflow.stage_snapshots TO xs_workflow;
CREATE FUNCTION workflow.record_progress(p_job uuid,p_token uuid,p_generation bigint,p_sequence bigint,p_stages jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF NOT EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND job_kind<>'skeleton' AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp()) THEN RETURN false; END IF;
 INSERT INTO workflow.stage_snapshots VALUES(p_job,p_generation,p_sequence,p_stages,clock_timestamp())
 ON CONFLICT(job_id,generation) DO UPDATE SET sequence=excluded.sequence,stages=excluded.stages,last_progress_at=excluded.last_progress_at
 WHERE workflow.stage_snapshots.sequence<excluded.sequence;
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION workflow.record_progress(uuid,uuid,bigint,bigint,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.record_progress(uuid,uuid,bigint,bigint,jsonb) TO xs_workflow;
