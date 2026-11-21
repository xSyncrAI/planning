ALTER TABLE workflow.matching_batches DROP CONSTRAINT matching_batches_request_limit_check;
ALTER TABLE workflow.matching_batches ADD CONSTRAINT matching_batches_request_limit_check CHECK(request_limit BETWEEN 1 AND 24);
ALTER TABLE workflow.matching_calls DROP CONSTRAINT matching_calls_ordinal_check;
ALTER TABLE workflow.matching_calls ADD CONSTRAINT matching_calls_ordinal_check CHECK(ordinal BETWEEN 1 AND 8);
CREATE OR REPLACE FUNCTION workflow.matching_reserve(p_job uuid,p_token uuid,p_generation bigint,p_inv uuid,p_ordinal integer,p_cost numeric) RETURNS boolean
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
 IF p_cost IS DISTINCT FROM maximum OR p_cost<=0 OR p_ordinal<>(SELECT count(*)+1 FROM workflow.matching_calls WHERE investigation_id=p_inv) OR p_ordinal>(cfg->'limits'->>'case_requests')::integer OR run.requests>=run.request_limit OR run.reserved+p_cost>run.spend_limit OR batch.requests>=batch.request_limit OR batch.reserved+p_cost>batch.spend_limit OR (SELECT count(*) FROM workflow.matching_calls WHERE job_id=p_job AND lease_generation=p_generation)>=LEAST(24,(cfg->'limits'->>'batch_requests')::integer) THEN RETURN false; END IF;
 -- Recheck after lock waits; an expired executor cannot reserve new spend.
 IF j.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 INSERT INTO workflow.matching_calls VALUES(p_inv,p_ordinal,p_job,p_generation,p_cost,NULL);
 UPDATE workflow.matching_runs SET requests=requests+1,reserved=reserved+p_cost WHERE organization_id=run.organization_id AND run_id=run.run_id;
 UPDATE workflow.matching_batches SET requests=requests+1,reserved=reserved+p_cost WHERE organization_id=batch.organization_id AND snapshot_id=batch.snapshot_id AND configuration_hash=batch.configuration_hash;
 RETURN true;
END $$;
