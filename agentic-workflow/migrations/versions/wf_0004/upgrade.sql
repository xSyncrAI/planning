-- Live matching shares reservations across jobs for the same frozen case.
CREATE TABLE workflow.matching_runs (
 organization_id uuid NOT NULL, run_id uuid NOT NULL, configuration jsonb NOT NULL,
 request_limit integer NOT NULL CHECK(request_limit BETWEEN 1 AND 100),
 spend_limit numeric NOT NULL CHECK(spend_limit>0),
 requests integer NOT NULL DEFAULT 0 CHECK(requests>=0),
 reserved numeric NOT NULL DEFAULT 0 CHECK(reserved>=0),
 PRIMARY KEY(organization_id,run_id), CHECK(requests<=request_limit AND reserved<=spend_limit)
);
CREATE TABLE workflow.matching_batches (
 organization_id uuid NOT NULL, snapshot_id uuid NOT NULL, configuration_hash text NOT NULL,
 run_id uuid NOT NULL, request_limit integer NOT NULL CHECK(request_limit BETWEEN 1 AND 6),
 spend_limit numeric NOT NULL CHECK(spend_limit>0), requests integer NOT NULL DEFAULT 0,
 reserved numeric NOT NULL DEFAULT 0,
 PRIMARY KEY(organization_id,snapshot_id,configuration_hash),
 FOREIGN KEY(organization_id,run_id) REFERENCES workflow.matching_runs,
 CHECK(requests BETWEEN 0 AND request_limit AND reserved BETWEEN 0 AND spend_limit)
);
CREATE TABLE workflow.matching_investigations (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), organization_id uuid NOT NULL,
 snapshot_id uuid NOT NULL, configuration_hash text NOT NULL, case_id uuid NOT NULL,
 input_revision text NOT NULL, context_hash text NOT NULL, view_hash text NOT NULL,
 owner_job uuid NOT NULL REFERENCES workflow.jobs(id), owner_token uuid NOT NULL,
 owner_generation bigint NOT NULL, state text NOT NULL DEFAULT 'running'
 CHECK(state IN('running','indeterminate','completed')),
 result jsonb, UNIQUE(organization_id,snapshot_id,configuration_hash,case_id,input_revision,context_hash),
 FOREIGN KEY(organization_id,snapshot_id,configuration_hash) REFERENCES workflow.matching_batches,
 CHECK((state='completed')=(result IS NOT NULL))
);
CREATE TABLE workflow.matching_calls (
 investigation_id uuid NOT NULL REFERENCES workflow.matching_investigations(id),
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 4),
 job_id uuid NOT NULL REFERENCES workflow.jobs(id), lease_generation bigint NOT NULL,
 reserved numeric NOT NULL CHECK(reserved>0), response jsonb,
 PRIMARY KEY(investigation_id,ordinal)
);
REVOKE ALL ON workflow.matching_runs,workflow.matching_batches,workflow.matching_investigations,workflow.matching_calls FROM PUBLIC,xs_workflow;

CREATE FUNCTION workflow.matching_canonical(v jsonb) RETURNS text
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog,workflow AS $$
 SELECT CASE jsonb_typeof(v)
 WHEN 'object' THEN '{'||coalesce((SELECT string_agg(to_jsonb(key)::text||':'||workflow.matching_canonical(value),',' ORDER BY key COLLATE "C") FROM jsonb_each(v)),'')||'}'
 WHEN 'array' THEN '['||coalesce((SELECT string_agg(workflow.matching_canonical(value),',' ORDER BY ord) FROM jsonb_array_elements(v) WITH ORDINALITY x(value,ord)),'')||']'
 ELSE v::text END;
$$;
REVOKE ALL ON FUNCTION workflow.matching_canonical(jsonb) FROM PUBLIC;

CREATE FUNCTION workflow.matching_claim(p_job uuid,p_token uuid,p_generation bigint,p_case uuid,p_view text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs; cfg jsonb; h text; member jsonb; inv workflow.matching_investigations; prior workflow.jobs;
BEGIN
 SELECT * INTO j FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF j.state IS DISTINCT FROM 'running' OR j.lease_token IS DISTINCT FROM p_token OR j.lease_generation IS DISTINCT FROM p_generation OR j.lease_expires_at<=clock_timestamp() THEN RETURN jsonb_build_object('error','lost_lease'); END IF;
 cfg:=j.input_payload->'request'->'configuration'->'matching';
 IF j.input_payload->>'transport_version' IS DISTINCT FROM 'durable-business-v3' OR cfg->>'mode' IS DISTINCT FROM 'openai' OR p_view !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'invalid matching request'; END IF;
 SELECT value INTO member FROM jsonb_array_elements(j.input_payload->'context'->'registry') WHERE value->>'case_id'=p_case::text;
 IF member IS NULL THEN RAISE EXCEPTION 'foreign matching case'; END IF;
 h:=encode(sha256(convert_to(workflow.matching_canonical(cfg),'UTF8')),'hex');
 INSERT INTO workflow.matching_runs(organization_id,run_id,configuration,request_limit,spend_limit)
 VALUES(j.organization_id,(cfg->>'authorized_run_id')::uuid,cfg,(cfg->>'run_requests')::integer,(cfg->>'run_spend_usd')::numeric) ON CONFLICT DO NOTHING;
 PERFORM 1 FROM workflow.matching_runs WHERE organization_id=j.organization_id AND run_id=(cfg->>'authorized_run_id')::uuid AND configuration=cfg FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'matching run configuration conflict'; END IF;
 INSERT INTO workflow.matching_batches(organization_id,snapshot_id,configuration_hash,run_id,request_limit,spend_limit)
 VALUES(j.organization_id,(j.input_payload->'request'->>'snapshot_id')::uuid,h,(cfg->>'authorized_run_id')::uuid,(cfg->'limits'->>'batch_requests')::integer,(cfg->>'batch_spend_usd')::numeric) ON CONFLICT DO NOTHING;
 PERFORM 1 FROM workflow.matching_batches WHERE organization_id=j.organization_id AND snapshot_id=(j.input_payload->'request'->>'snapshot_id')::uuid AND configuration_hash=h FOR UPDATE;
 INSERT INTO workflow.matching_investigations(organization_id,snapshot_id,configuration_hash,case_id,input_revision,context_hash,view_hash,owner_job,owner_token,owner_generation)
 VALUES(j.organization_id,(j.input_payload->'request'->>'snapshot_id')::uuid,h,p_case,member->>'input_revision',j.input_payload->'request'->>'context_fingerprint',p_view,j.id,p_token,p_generation) ON CONFLICT DO NOTHING;
 SELECT * INTO inv FROM workflow.matching_investigations WHERE organization_id=j.organization_id AND snapshot_id=(j.input_payload->'request'->>'snapshot_id')::uuid AND configuration_hash=h AND case_id=p_case AND input_revision=member->>'input_revision' AND context_hash=j.input_payload->'request'->>'context_fingerprint' FOR UPDATE;
 IF inv.view_hash<>p_view THEN RAISE EXCEPTION 'matching view conflict'; END IF;
 IF inv.state='completed' THEN RETURN jsonb_build_object('result',inv.result,'investigation_id',inv.id); END IF;
 IF (inv.owner_job,inv.owner_token,inv.owner_generation) IS DISTINCT FROM (p_job,p_token,p_generation) THEN
  SELECT * INTO prior FROM workflow.jobs WHERE id=inv.owner_job;
  IF prior.state='running' AND prior.lease_token=inv.owner_token AND prior.lease_generation=inv.owner_generation AND prior.lease_expires_at>clock_timestamp() THEN RETURN jsonb_build_object('waiting',true); END IF;
  UPDATE workflow.matching_investigations SET owner_job=p_job,owner_token=p_token,owner_generation=p_generation,state=CASE WHEN EXISTS(SELECT 1 FROM workflow.matching_calls WHERE investigation_id=inv.id) THEN 'indeterminate' ELSE 'running' END WHERE id=inv.id RETURNING * INTO inv;
 END IF;
 RETURN jsonb_build_object('investigation_id',inv.id,'state',inv.state,'calls',(SELECT coalesce(jsonb_agg(jsonb_build_object('ordinal',ordinal,'reserved_usd',reserved::text,'record',response) ORDER BY ordinal),'[]') FROM workflow.matching_calls WHERE investigation_id=inv.id));
END $$;

CREATE FUNCTION workflow.matching_reserve(p_job uuid,p_token uuid,p_generation bigint,p_inv uuid,p_ordinal integer,p_cost numeric) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs; inv workflow.matching_investigations; cfg jsonb; maximum numeric; run workflow.matching_runs; batch workflow.matching_batches;
BEGIN
 SELECT * INTO j FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF j.state IS DISTINCT FROM 'running' OR j.lease_token IS DISTINCT FROM p_token OR j.lease_generation IS DISTINCT FROM p_generation OR j.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 cfg:=j.input_payload->'request'->'configuration'->'matching';
 SELECT * INTO run FROM workflow.matching_runs WHERE organization_id=j.organization_id AND run_id=(cfg->>'authorized_run_id')::uuid FOR UPDATE;
 SELECT * INTO inv FROM workflow.matching_investigations WHERE id=p_inv FOR UPDATE;
 IF inv.state IS DISTINCT FROM 'running' OR (inv.owner_job,inv.owner_token,inv.owner_generation) IS DISTINCT FROM (p_job,p_token,p_generation) THEN RETURN false; END IF;
 SELECT * INTO batch FROM workflow.matching_batches WHERE organization_id=inv.organization_id AND snapshot_id=inv.snapshot_id AND configuration_hash=inv.configuration_hash FOR UPDATE;
 maximum:=((cfg->'limits'->>'input_tokens')::numeric*(cfg->>'input_usd_per_million')::numeric+(cfg->'limits'->>'output_tokens')::numeric*(cfg->>'output_usd_per_million')::numeric)/1000000;
 IF p_cost IS DISTINCT FROM maximum OR p_cost<=0 OR p_ordinal<>(SELECT count(*)+1 FROM workflow.matching_calls WHERE investigation_id=p_inv) OR p_ordinal>(cfg->'limits'->>'case_requests')::integer OR run.requests>=run.request_limit OR run.reserved+p_cost>run.spend_limit OR batch.requests>=batch.request_limit OR batch.reserved+p_cost>batch.spend_limit OR (SELECT count(*) FROM workflow.matching_calls WHERE job_id=p_job AND lease_generation=p_generation)>=6 THEN RETURN false; END IF;
 -- Recheck after lock waits; an expired executor cannot reserve new spend.
 IF j.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 INSERT INTO workflow.matching_calls VALUES(p_inv,p_ordinal,p_job,p_generation,p_cost,NULL);
 UPDATE workflow.matching_runs SET requests=requests+1,reserved=reserved+p_cost WHERE organization_id=run.organization_id AND run_id=run.run_id;
 UPDATE workflow.matching_batches SET requests=requests+1,reserved=reserved+p_cost WHERE organization_id=batch.organization_id AND snapshot_id=batch.snapshot_id AND configuration_hash=batch.configuration_hash;
 RETURN true;
END $$;

CREATE FUNCTION workflow.matching_record(p_job uuid,p_token uuid,p_generation bigint,p_inv uuid,p_ordinal integer,p_record jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF NOT EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp()) THEN RETURN false; END IF;
 IF octet_length(p_record::text)>131072 OR p_record->>'ordinal' IS DISTINCT FROM p_ordinal::text THEN RAISE EXCEPTION 'invalid matching record'; END IF;
 UPDATE workflow.matching_calls c SET response=p_record FROM workflow.matching_investigations i
 WHERE c.investigation_id=p_inv AND c.ordinal=p_ordinal AND c.response IS NULL AND i.id=c.investigation_id AND i.state='running' AND (i.owner_job,i.owner_token,i.owner_generation)=(p_job,p_token,p_generation) AND (p_record->>'reserved_usd')::numeric=c.reserved;
 RETURN FOUND;
END $$;

CREATE FUNCTION workflow.matching_complete(p_job uuid,p_token uuid,p_generation bigint,p_inv uuid,p_result jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE inv workflow.matching_investigations;
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF NOT EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp()) THEN RETURN false; END IF;
 SELECT * INTO inv FROM workflow.matching_investigations WHERE id=p_inv FOR UPDATE;
 IF inv.state='completed' THEN RETURN inv.result=p_result; END IF;
 IF (inv.owner_job,inv.owner_token,inv.owner_generation) IS DISTINCT FROM (p_job,p_token,p_generation) THEN RETURN false; END IF;
 IF octet_length(p_result::text)>1048576 OR p_result->>'investigation_id' IS DISTINCT FROM inv.id::text OR p_result->>'organization_id' IS DISTINCT FROM inv.organization_id::text OR p_result->>'case_id' IS DISTINCT FROM inv.case_id::text OR p_result->>'view_fingerprint' IS DISTINCT FROM inv.view_hash OR p_result->>'configuration_fingerprint' IS DISTINCT FROM inv.configuration_hash THEN RAISE EXCEPTION 'invalid matching result'; END IF;
 IF EXISTS(SELECT 1 FROM workflow.matching_calls WHERE investigation_id=p_inv AND response IS NULL) AND (p_result->>'state' IS DISTINCT FROM 'failed' OR p_result->>'failure_code' IS DISTINCT FROM 'matching_indeterminate') THEN RAISE EXCEPTION 'unrecorded call cannot succeed'; END IF;
 IF inv.state='indeterminate' AND (p_result->>'state' IS DISTINCT FROM 'failed' OR p_result->>'failure_code' IS DISTINCT FROM 'matching_indeterminate') THEN RAISE EXCEPTION 'indeterminate matching cannot succeed'; END IF;
 IF EXISTS(SELECT 1 FROM workflow.matching_calls c WHERE c.investigation_id=p_inv AND (c.response IS NOT NULL AND NOT coalesce((p_result->'calls') @> jsonb_build_array(c.response),false))) OR jsonb_array_length(p_result->'calls')<>(SELECT count(*) FROM workflow.matching_calls WHERE investigation_id=p_inv) THEN RAISE EXCEPTION 'matching call audit mismatch'; END IF;
 UPDATE workflow.matching_investigations SET state='completed',result=p_result WHERE id=p_inv;
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION workflow.matching_claim(uuid,uuid,bigint,uuid,text),workflow.matching_reserve(uuid,uuid,bigint,uuid,integer,numeric),workflow.matching_record(uuid,uuid,bigint,uuid,integer,jsonb),workflow.matching_complete(uuid,uuid,bigint,uuid,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.matching_claim(uuid,uuid,bigint,uuid,text),workflow.matching_reserve(uuid,uuid,bigint,uuid,integer,numeric),workflow.matching_record(uuid,uuid,bigint,uuid,integer,jsonb),workflow.matching_complete(uuid,uuid,bigint,uuid,jsonb) TO xs_workflow;

ALTER TABLE workflow.jobs ALTER COLUMN job_kind SET EXPRESSION AS
 (CASE WHEN input_payload->>'transport_version'='durable-business-v2' THEN 'business'
       WHEN input_payload->>'transport_version'='durable-business-v3' THEN 'matching' ELSE 'skeleton' END);
ALTER TABLE workflow.workers ADD COLUMN matching_version text CHECK(matching_version='business-pipeline-v2');
CREATE FUNCTION workflow.matching_heartbeat(p_worker uuid) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 INSERT INTO workflow.workers(id,heartbeat_at,business_version,matching_version) VALUES(p_worker,clock_timestamp(),'business-pipeline-v1','business-pipeline-v2')
 ON CONFLICT(id) DO UPDATE SET heartbeat_at=excluded.heartbeat_at,business_version=excluded.business_version,matching_version=excluded.matching_version;
 DELETE FROM workflow.workers WHERE heartbeat_at<clock_timestamp()-interval '1 day';
$$;
REVOKE ALL ON FUNCTION workflow.matching_heartbeat(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.matching_heartbeat(uuid) TO xs_workflow;
CREATE OR REPLACE FUNCTION workflow.finish(p_job uuid,p_token uuid,p_generation bigint,p_result jsonb,p_error text DEFAULT NULL) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF p_error IS NOT NULL THEN RETURN workflow.fail(p_job,p_token,p_generation,p_error,false); END IF;
 IF EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND job_kind IN('business','matching') AND (p_result->>'transport_version' IS DISTINCT FROM input_payload->>'transport_version' OR p_result->>'request_id' IS DISTINCT FROM request_id::text OR p_result->>'organization_id' IS DISTINCT FROM organization_id::text OR p_result->>'case_id' IS DISTINCT FROM case_id::text)) THEN RAISE EXCEPTION 'business_result_identity_mismatch'; END IF;
 IF p_result IS NULL OR jsonb_typeof(p_result)<>'object' OR octet_length(p_result::text)>(SELECT CASE WHEN job_kind IN('business','matching') THEN 33554432 ELSE 4194304 END FROM workflow.jobs WHERE id=p_job) THEN RAISE EXCEPTION 'invalid output'; END IF;
 UPDATE workflow.jobs SET state='completed',result=p_result,terminal_error=NULL,lease_token=NULL,lease_expires_at=NULL
 WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp();
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE workflow.job_attempts SET ended_at=clock_timestamp() WHERE job_id=p_job AND lease_token=p_token AND ended_at IS NULL;
 RETURN true;
END $$;
CREATE OR REPLACE FUNCTION workflow.claim_business(p_token uuid,p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs;
BEGIN
 IF p_token IS NULL OR p_lease IS DISTINCT FROM interval '60 seconds' THEN RAISE EXCEPTION 'invalid lease'; END IF;
 SELECT * INTO j FROM workflow.jobs WHERE job_kind<>'matching' AND state='queued' AND available_at<=clock_timestamp() AND attempt_count<attempt_limit
 ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN; END IF;
 UPDATE workflow.jobs SET state='running',lease_token=p_token,lease_generation=lease_generation+1,
 lease_expires_at=clock_timestamp()+p_lease,attempt_count=attempt_count+1,progress=NULL WHERE id=j.id RETURNING * INTO j;
 INSERT INTO workflow.job_attempts(id,job_id,attempt_number,lease_token,started_at,lease_generation)
 VALUES(gen_random_uuid(),j.id,j.attempt_count,p_token,clock_timestamp(),j.lease_generation);
 RETURN NEXT j;
END $$;
CREATE FUNCTION workflow.claim_matching(p_token uuid,p_lease interval DEFAULT interval '60 seconds') RETURNS SETOF workflow.jobs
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
REVOKE ALL ON FUNCTION workflow.claim_matching(uuid,interval) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.claim_matching(uuid,interval) TO xs_workflow;
