-- Return aggregate metadata only. Raw responses remain inaccessible to runtime.
CREATE FUNCTION workflow.batch_usage(p_org uuid,p_batch uuid) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 WITH calls AS (
   SELECT 'extraction' AS stage,c.response
   FROM workflow.pdf_calls c JOIN workflow.jobs j ON j.id=c.job_id
   WHERE j.organization_id=p_org AND j.input_payload->'request'->>'batch_id'=p_batch::text
   UNION ALL
   SELECT 'matching',c.response
   FROM workflow.matching_calls c JOIN workflow.jobs j ON j.id=c.job_id
   WHERE j.organization_id=p_org AND j.input_payload->'request'->>'batch_id'=p_batch::text
   UNION ALL
   SELECT 'matching',c.response
   FROM workflow.csv_matching_calls c JOIN workflow.csv_tasks t ON t.id=c.task_id
   JOIN workflow.csv_batches b ON b.id=t.parent_id
   WHERE b.organization_id=p_org AND b.batch_id=p_batch
 ), stages AS (
   SELECT s.stage,count(c.stage)::bigint AS call_count,
     count(c.stage) FILTER(WHERE c.response IS NULL)::bigint AS unconfirmed_calls,
     count(c.stage) FILTER(WHERE c.response->>'input_tokens' IS NULL OR c.response->>'output_tokens' IS NULL)::bigint AS unknown_usage_calls,
     coalesce(sum((c.response->>'input_tokens')::bigint),0)::bigint AS input_tokens,
     coalesce(sum((c.response->>'output_tokens')::bigint),0)::bigint AS output_tokens
   FROM (VALUES ('extraction'),('matching'),('explanation')) s(stage)
   LEFT JOIN calls c ON c.stage=s.stage GROUP BY s.stage
 )
 SELECT jsonb_build_object('organization_id',p_org,'batch_id',p_batch,
   'call_count',sum(call_count),'unconfirmed_calls',sum(unconfirmed_calls),
   'unknown_usage_calls',sum(unknown_usage_calls),
   'input_tokens',sum(input_tokens),'output_tokens',sum(output_tokens),
   'total_tokens',sum(input_tokens)+sum(output_tokens),
   'stages',jsonb_agg(to_jsonb(stages) ORDER BY stage)) FROM stages;
$$;
REVOKE ALL ON FUNCTION workflow.batch_usage(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.batch_usage(uuid,uuid) TO xs_workflow;
