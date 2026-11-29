-- An additive queue. Legacy workers cannot claim these tasks.
CREATE TABLE workflow.csv_batches (
 id uuid PRIMARY KEY,
 organization_id uuid NOT NULL,
 batch_id uuid NOT NULL,
 snapshot_id uuid NOT NULL,
 input_fingerprint text NOT NULL CHECK(input_fingerprint ~ '^[0-9a-f]{64}$'),
 input_payload jsonb NOT NULL CHECK(jsonb_typeof(input_payload)='object' AND octet_length(input_payload::text)<=20971520),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(organization_id,snapshot_id,input_fingerprint)
);
CREATE TABLE workflow.csv_tasks (
 id uuid PRIMARY KEY,
 parent_id uuid NOT NULL REFERENCES workflow.csv_batches(id),
 case_ids uuid[] NOT NULL CHECK(cardinality(case_ids) BETWEEN 1 AND 3),
 input_payload jsonb NOT NULL CHECK(jsonb_typeof(input_payload)='object' AND octet_length(input_payload::text)<=8192),
 state text NOT NULL DEFAULT 'queued' CHECK(state IN('queued','running','completed','failed')),
 available_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 attempt_count integer NOT NULL DEFAULT 0 CHECK(attempt_count BETWEEN 0 AND 3),
 lease_token uuid,
 lease_generation bigint NOT NULL DEFAULT 0 CHECK(lease_generation BETWEEN 0 AND 3),
 lease_expires_at timestamptz,
 execution_deadline_at timestamptz,
 result jsonb CHECK(result IS NULL OR (jsonb_typeof(result)='object' AND octet_length(result::text)<=33554432)),
 terminal_error text CHECK(terminal_error ~ '^[a-z][a-z0-9_]{0,79}$'),
 CHECK((state='completed')=(result IS NOT NULL)),
 CHECK((state='failed')=(terminal_error IS NOT NULL)),
 CHECK(state<>'running' OR (lease_token IS NOT NULL AND lease_expires_at IS NOT NULL AND execution_deadline_at IS NOT NULL))
);
CREATE TABLE workflow.csv_task_attempts (
 task_id uuid NOT NULL REFERENCES workflow.csv_tasks(id),
 generation bigint NOT NULL CHECK(generation BETWEEN 1 AND 3),
 lease_token uuid NOT NULL,
 started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 ended_at timestamptz,
 error_code text,
 PRIMARY KEY(task_id,generation)
);
CREATE INDEX csv_tasks_ready ON workflow.csv_tasks(available_at,id) WHERE state='queued';
REVOKE ALL ON workflow.csv_batches,workflow.csv_tasks,workflow.csv_task_attempts FROM PUBLIC,xs_workflow;
-- Runtime reads only through scoped functions; no table mutation capability.
CREATE FUNCTION workflow.csv_protect_parent() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,workflow AS $$
BEGIN RAISE EXCEPTION 'immutable CSV parent' USING ERRCODE='55000'; END $$;
CREATE TRIGGER csv_parent_immutable BEFORE UPDATE OR DELETE ON workflow.csv_batches
 FOR EACH ROW EXECUTE FUNCTION workflow.csv_protect_parent();
CREATE FUNCTION workflow.csv_protect_task() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,workflow AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'retained CSV task' USING ERRCODE='55000'; END IF;
 IF ROW(NEW.id,NEW.parent_id,NEW.case_ids,NEW.input_payload) IS DISTINCT FROM ROW(OLD.id,OLD.parent_id,OLD.case_ids,OLD.input_payload)
 OR (OLD.state IN('completed','failed') AND NEW IS DISTINCT FROM OLD) THEN
  RAISE EXCEPTION 'immutable CSV task' USING ERRCODE='55000';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER csv_task_immutable BEFORE UPDATE OR DELETE ON workflow.csv_tasks
 FOR EACH ROW EXECUTE FUNCTION workflow.csv_protect_task();
REVOKE ALL ON FUNCTION workflow.csv_protect_parent(),workflow.csv_protect_task() FROM PUBLIC;

CREATE FUNCTION workflow.enqueue_csv_batch(p_parent uuid,p_snapshot jsonb,p_hash text,p_tasks jsonb) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE prior workflow.csv_batches; task jsonb; cases uuid[]; all_cases uuid[]:='{}'; expected uuid[]; v_task_id uuid; task_count integer:=0; encoded text;
BEGIN
 encoded:=workflow.matching_canonical(p_snapshot);
 IF p_parent IS NULL OR p_snapshot->>'transport_version' IS DISTINCT FROM 'durable-csv-batch-v1'
 OR p_hash IS DISTINCT FROM encode(sha256(convert_to(encoded,'UTF8')),'hex')
 OR octet_length(encoded)>16777216
 OR jsonb_typeof(p_tasks) IS DISTINCT FROM 'array' OR jsonb_array_length(p_tasks) NOT BETWEEN 1 AND 100
 OR jsonb_array_length(p_snapshot->'context'->'registry') NOT BETWEEN 1 AND 100
 THEN RAISE EXCEPTION 'invalid CSV parent' USING ERRCODE='22023'; END IF;
 SELECT array_agg((member->>'case_id')::uuid ORDER BY member->>'case_id') INTO expected
 FROM jsonb_array_elements(p_snapshot->'context'->'registry') member;
 IF cardinality(expected)<>(SELECT count(DISTINCT c) FROM unnest(expected) c) THEN RAISE EXCEPTION 'duplicate CSV case' USING ERRCODE='22023'; END IF;
 FOR task IN SELECT value FROM jsonb_array_elements(p_tasks) LOOP
  IF task->>'schema_version' IS DISTINCT FROM 'large-csv-matching-task-v1'
  OR task->>'organization_id' IS DISTINCT FROM p_snapshot->>'organization_id'
  OR task->>'batch_id' IS DISTINCT FROM p_snapshot->>'batch_id'
  OR task->>'snapshot_id' IS DISTINCT FROM p_snapshot->>'snapshot_id'
  OR task->>'snapshot_fingerprint' IS DISTINCT FROM p_hash
  OR jsonb_array_length(task->'case_ids') NOT BETWEEN 1 AND LEAST(3,(p_snapshot->'configuration'->'matching'->'limits'->>'registry_cases')::integer) THEN RAISE EXCEPTION 'invalid CSV task' USING ERRCODE='22023'; END IF;
  SELECT array_agg(value::uuid) INTO cases FROM jsonb_array_elements_text(task->'case_ids');
  all_cases:=all_cases||cases; task_count:=task_count+1;
 END LOOP;
 IF cardinality(all_cases)<>cardinality(expected)
 OR (SELECT count(DISTINCT c) FROM unnest(all_cases) c)<>cardinality(expected)
 OR NOT all_cases @> expected THEN RAISE EXCEPTION 'incomplete CSV task membership' USING ERRCODE='22023'; END IF;
 INSERT INTO workflow.csv_batches(id,organization_id,batch_id,snapshot_id,input_fingerprint,input_payload)
 VALUES(p_parent,(p_snapshot->>'organization_id')::uuid,(p_snapshot->>'batch_id')::uuid,(p_snapshot->>'snapshot_id')::uuid,p_hash,p_snapshot)
 ON CONFLICT DO NOTHING;
 SELECT * INTO prior FROM workflow.csv_batches WHERE organization_id=(p_snapshot->>'organization_id')::uuid AND snapshot_id=(p_snapshot->>'snapshot_id')::uuid AND input_fingerprint=p_hash FOR UPDATE;
 IF prior.id IS DISTINCT FROM p_parent OR prior.input_payload IS DISTINCT FROM p_snapshot THEN RAISE EXCEPTION 'CSV parent conflict' USING ERRCODE='23505'; END IF;
 FOR task IN SELECT value FROM jsonb_array_elements(p_tasks) LOOP
  v_task_id:=(task->>'task_id')::uuid;
  SELECT array_agg(value::uuid) INTO cases FROM jsonb_array_elements_text(task->'case_ids');
  INSERT INTO workflow.csv_tasks(id,parent_id,case_ids,input_payload) VALUES(v_task_id,p_parent,cases,task) ON CONFLICT DO NOTHING;
  IF NOT EXISTS(SELECT 1 FROM workflow.csv_tasks t WHERE t.id=v_task_id AND t.parent_id=p_parent AND t.input_payload=task) THEN RAISE EXCEPTION 'CSV task conflict' USING ERRCODE='23505'; END IF;
 END LOOP;
 IF task_count<>(SELECT count(*) FROM workflow.csv_tasks WHERE parent_id=p_parent) THEN RAISE EXCEPTION 'CSV plan conflict' USING ERRCODE='23505'; END IF;
 RETURN p_parent;
END $$;

CREATE FUNCTION workflow.claim_csv_task(p_token uuid) RETURNS SETOF workflow.csv_tasks
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE task workflow.csv_tasks;
BEGIN
 IF p_token IS NULL THEN RAISE EXCEPTION 'invalid CSV lease' USING ERRCODE='22023'; END IF;
 -- Recover expired claims, retaining their observation history. No stage retries
 -- can erase provider reservations, which belong to the parent authorized run.
 FOR task IN SELECT * FROM workflow.csv_tasks WHERE state='running' AND lease_expires_at<=clock_timestamp() FOR UPDATE SKIP LOCKED LOOP
  UPDATE workflow.csv_task_attempts SET ended_at=clock_timestamp(),error_code=CASE WHEN task.execution_deadline_at<=clock_timestamp() THEN 'deadline_exhausted' ELSE 'lease_expired' END WHERE task_id=task.id AND generation=task.lease_generation AND ended_at IS NULL;
  UPDATE workflow.csv_tasks SET state=CASE WHEN attempt_count<3 AND execution_deadline_at>clock_timestamp() THEN 'queued' ELSE 'failed' END,
   terminal_error=CASE WHEN execution_deadline_at<=clock_timestamp() THEN 'deadline_exhausted' WHEN attempt_count>=3 THEN 'lease_expired' END,
   available_at=clock_timestamp()+interval '5 seconds',lease_token=NULL,lease_expires_at=NULL WHERE id=task.id;
 END LOOP;
 SELECT * INTO task FROM workflow.csv_tasks WHERE state='queued' AND available_at<=clock_timestamp() AND attempt_count<3 ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN; END IF;
 UPDATE workflow.csv_tasks SET state='running',attempt_count=attempt_count+1,lease_generation=lease_generation+1,lease_token=p_token,lease_expires_at=clock_timestamp()+interval '60 seconds',execution_deadline_at=clock_timestamp()+interval '180 seconds' WHERE id=task.id RETURNING * INTO task;
 INSERT INTO workflow.csv_task_attempts(task_id,generation,lease_token) VALUES(task.id,task.lease_generation,p_token);
 RETURN NEXT task;
END $$;

CREATE FUNCTION workflow.csv_task_operation(p_task uuid,p_token uuid,p_generation bigint,p_operation text,p_value jsonb DEFAULT NULL) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE task workflow.csv_tasks; observations uuid[];
BEGIN
 SELECT * INTO task FROM workflow.csv_tasks WHERE id=p_task FOR UPDATE;
 IF task.state IS DISTINCT FROM 'running' OR task.lease_token IS DISTINCT FROM p_token OR task.lease_generation IS DISTINCT FROM p_generation OR task.lease_expires_at<=clock_timestamp() THEN RETURN jsonb_build_object('error','lost_lease'); END IF;
 IF p_operation='read' THEN
  RETURN (SELECT input_payload FROM workflow.csv_batches WHERE id=task.parent_id);
 ELSIF p_operation='renew' THEN
  UPDATE workflow.csv_tasks SET lease_expires_at=LEAST(clock_timestamp()+interval '60 seconds',execution_deadline_at) WHERE id=p_task;
 ELSIF p_operation='finish' THEN
  IF p_value->>'schema_version' IS DISTINCT FROM 'large-csv-matching-receipt-v1' OR p_value->'task' IS DISTINCT FROM task.input_payload
  OR jsonb_typeof(p_value->'observations') IS DISTINCT FROM 'array' OR octet_length(p_value::text)>33554432 THEN RAISE EXCEPTION 'invalid CSV receipt' USING ERRCODE='22023'; END IF;
  SELECT array_agg((v->>'case_id')::uuid) INTO observations FROM jsonb_array_elements(p_value->'observations') v;
  IF cardinality(observations) IS DISTINCT FROM cardinality(task.case_ids)
  OR (SELECT count(DISTINCT v) FROM unnest(observations) v)<>cardinality(task.case_ids)
  OR NOT observations @> task.case_ids THEN RAISE EXCEPTION 'incomplete CSV receipt' USING ERRCODE='22023'; END IF;
  UPDATE workflow.csv_tasks SET state='completed',result=p_value,lease_token=NULL,lease_expires_at=NULL WHERE id=p_task;
  UPDATE workflow.csv_task_attempts SET ended_at=clock_timestamp() WHERE task_id=p_task AND generation=p_generation;
 ELSIF p_operation='fail' THEN
  IF p_value->>'code' IS NULL OR p_value->>'code' !~ '^[a-z][a-z0-9_]{0,79}$' OR jsonb_typeof(p_value->'retryable') IS DISTINCT FROM 'boolean' THEN RAISE EXCEPTION 'invalid CSV error' USING ERRCODE='22023'; END IF;
  UPDATE workflow.csv_tasks SET state=CASE WHEN (p_value->>'retryable')::boolean AND attempt_count<3 THEN 'queued' ELSE 'failed' END,
   terminal_error=CASE WHEN NOT (p_value->>'retryable')::boolean OR attempt_count>=3 THEN p_value->>'code' END,
   available_at=clock_timestamp()+make_interval(secs=>5*attempt_count),lease_token=NULL,lease_expires_at=NULL WHERE id=p_task;
  UPDATE workflow.csv_task_attempts SET ended_at=clock_timestamp(),error_code=p_value->>'code' WHERE task_id=p_task AND generation=p_generation;
 ELSE RAISE EXCEPTION 'invalid CSV operation' USING ERRCODE='22023'; END IF;
 RETURN jsonb_build_object('ok',true);
END $$;

CREATE FUNCTION workflow.csv_batch_status(p_org uuid,p_parent uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 SELECT jsonb_build_object('id',b.id,'snapshot_fingerprint',b.input_fingerprint,
 'tasks',coalesce((SELECT jsonb_agg(jsonb_build_object('id',t.id,'state',t.state,'case_ids',t.case_ids,'attempt_count',t.attempt_count,'result',t.result,'terminal_error',t.terminal_error) ORDER BY t.id) FROM workflow.csv_tasks t WHERE t.parent_id=b.id),'[]'::jsonb))
 FROM workflow.csv_batches b WHERE b.id=p_parent AND b.organization_id=p_org;
$$;
REVOKE ALL ON FUNCTION workflow.enqueue_csv_batch(uuid,jsonb,text,jsonb),workflow.claim_csv_task(uuid),workflow.csv_task_operation(uuid,uuid,bigint,text,jsonb),workflow.csv_batch_status(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.enqueue_csv_batch(uuid,jsonb,text,jsonb),workflow.claim_csv_task(uuid),workflow.csv_task_operation(uuid,uuid,bigint,text,jsonb),workflow.csv_batch_status(uuid,uuid) TO xs_workflow;

-- Matching reservations share the existing authorized-run and batch ceilings.
-- They are never reset when a child lease or large-batch worker restarts.
CREATE TABLE workflow.csv_investigations (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 organization_id uuid NOT NULL,
 snapshot_id uuid NOT NULL,
 configuration_hash text NOT NULL CHECK(configuration_hash ~ '^[0-9a-f]{64}$'),
 case_id uuid NOT NULL,
 input_revision text NOT NULL,
 context_hash text NOT NULL CHECK(context_hash ~ '^[0-9a-f]{64}$'),
 view_hash text NOT NULL CHECK(view_hash ~ '^[0-9a-f]{64}$'),
 owner_task uuid NOT NULL REFERENCES workflow.csv_tasks(id),
 owner_token uuid NOT NULL,
 owner_generation bigint NOT NULL,
 state text NOT NULL CHECK(state IN('running','indeterminate','completed')),
 result jsonb CHECK(result IS NULL OR octet_length(result::text)<=2097152),
 UNIQUE(organization_id,snapshot_id,configuration_hash,case_id,input_revision,context_hash),
 FOREIGN KEY(organization_id,snapshot_id,configuration_hash) REFERENCES workflow.matching_batches,
 CHECK((state='completed')=(result IS NOT NULL))
);
CREATE TABLE workflow.csv_matching_calls (
 investigation_id uuid NOT NULL REFERENCES workflow.csv_investigations(id),
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 8),
 task_id uuid NOT NULL REFERENCES workflow.csv_tasks(id),
 generation bigint NOT NULL,
 reserved numeric NOT NULL CHECK(reserved>0),
 response jsonb CHECK(response IS NULL OR octet_length(response::text)<=131072),
 PRIMARY KEY(investigation_id,ordinal)
);
REVOKE ALL ON workflow.csv_investigations,workflow.csv_matching_calls FROM PUBLIC,xs_workflow;

CREATE FUNCTION workflow.csv_matching_claim(p_task uuid,p_token uuid,p_generation bigint,p_case uuid,p_view text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE task workflow.csv_tasks; parent workflow.csv_batches; cfg jsonb; h text; member jsonb; inv workflow.csv_investigations; prior workflow.csv_tasks;
BEGIN
 SELECT * INTO task FROM workflow.csv_tasks WHERE id=p_task FOR UPDATE;
 IF task.state IS DISTINCT FROM 'running' OR task.lease_token IS DISTINCT FROM p_token OR task.lease_generation IS DISTINCT FROM p_generation OR task.lease_expires_at<=clock_timestamp() THEN RETURN jsonb_build_object('error','lost_lease'); END IF;
 SELECT * INTO parent FROM workflow.csv_batches WHERE id=task.parent_id;
 cfg:=parent.input_payload->'configuration'->'matching';
 IF cfg->>'mode' IS DISTINCT FROM 'openai' OR p_view IS NULL OR p_view !~ '^[0-9a-f]{64}$' OR NOT p_case=ANY(task.case_ids) THEN RAISE EXCEPTION 'invalid CSV matching scope' USING ERRCODE='22023'; END IF;
 SELECT value INTO member FROM jsonb_array_elements(parent.input_payload->'context'->'registry') WHERE value->>'case_id'=p_case::text;
 IF member IS NULL THEN RAISE EXCEPTION 'foreign CSV matching case' USING ERRCODE='22023'; END IF;
 h:=encode(sha256(convert_to(workflow.matching_canonical(cfg),'UTF8')),'hex');
 INSERT INTO workflow.matching_runs(organization_id,run_id,configuration,request_limit,spend_limit)
 VALUES(parent.organization_id,(cfg->>'authorized_run_id')::uuid,cfg,(cfg->>'run_requests')::integer,(cfg->>'run_spend_usd')::numeric) ON CONFLICT DO NOTHING;
 PERFORM 1 FROM workflow.matching_runs WHERE organization_id=parent.organization_id AND run_id=(cfg->>'authorized_run_id')::uuid AND configuration=cfg FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'CSV matching run configuration conflict' USING ERRCODE='23505'; END IF;
 INSERT INTO workflow.matching_batches(organization_id,snapshot_id,configuration_hash,run_id,request_limit,spend_limit)
 VALUES(parent.organization_id,parent.snapshot_id,h,(cfg->>'authorized_run_id')::uuid,(cfg->'limits'->>'batch_requests')::integer,(cfg->>'batch_spend_usd')::numeric) ON CONFLICT DO NOTHING;
 PERFORM 1 FROM workflow.matching_batches WHERE organization_id=parent.organization_id AND snapshot_id=parent.snapshot_id AND configuration_hash=h AND run_id=(cfg->>'authorized_run_id')::uuid AND request_limit=(cfg->'limits'->>'batch_requests')::integer AND spend_limit=(cfg->>'batch_spend_usd')::numeric FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'CSV matching batch configuration conflict' USING ERRCODE='23505'; END IF;
 INSERT INTO workflow.csv_investigations(organization_id,snapshot_id,configuration_hash,case_id,input_revision,context_hash,view_hash,owner_task,owner_token,owner_generation,state)
 VALUES(parent.organization_id,parent.snapshot_id,h,p_case,member->>'input_revision',parent.input_payload->'requests'->0->>'context_fingerprint',p_view,p_task,p_token,p_generation,'running') ON CONFLICT DO NOTHING;
 SELECT * INTO inv FROM workflow.csv_investigations WHERE organization_id=parent.organization_id AND snapshot_id=parent.snapshot_id AND configuration_hash=h AND case_id=p_case AND input_revision=member->>'input_revision' AND context_hash=parent.input_payload->'requests'->0->>'context_fingerprint' FOR UPDATE;
 IF inv.view_hash IS DISTINCT FROM p_view THEN RAISE EXCEPTION 'CSV matching view conflict' USING ERRCODE='23505'; END IF;
 IF inv.state='completed' THEN RETURN jsonb_build_object('result',inv.result); END IF;
 IF (inv.owner_task,inv.owner_token,inv.owner_generation) IS DISTINCT FROM (p_task,p_token,p_generation) THEN
  SELECT * INTO prior FROM workflow.csv_tasks WHERE id=inv.owner_task;
  IF prior.state='running' AND prior.lease_token=inv.owner_token AND prior.lease_generation=inv.owner_generation AND prior.lease_expires_at>clock_timestamp() THEN RETURN jsonb_build_object('waiting',true); END IF;
  UPDATE workflow.csv_investigations SET owner_task=p_task,owner_token=p_token,owner_generation=p_generation,
   state=CASE WHEN EXISTS(SELECT 1 FROM workflow.csv_matching_calls WHERE investigation_id=inv.id) THEN 'indeterminate' ELSE 'running' END
   WHERE id=inv.id RETURNING * INTO inv;
 END IF;
 RETURN jsonb_build_object('investigation_id',inv.id,'state',inv.state,'calls',coalesce((SELECT jsonb_agg(jsonb_build_object('ordinal',ordinal,'reserved_usd',reserved::text,'record',response) ORDER BY ordinal) FROM workflow.csv_matching_calls WHERE investigation_id=inv.id),'[]'::jsonb));
END $$;

CREATE FUNCTION workflow.csv_matching_reserve(p_task uuid,p_token uuid,p_generation bigint,p_inv uuid,p_ordinal integer,p_cost numeric) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE task workflow.csv_tasks; parent workflow.csv_batches; inv workflow.csv_investigations; cfg jsonb; maximum numeric; run workflow.matching_runs; batch workflow.matching_batches;
BEGIN
 SELECT * INTO task FROM workflow.csv_tasks WHERE id=p_task FOR UPDATE;
 IF task.state IS DISTINCT FROM 'running' OR task.lease_token IS DISTINCT FROM p_token OR task.lease_generation IS DISTINCT FROM p_generation OR task.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 SELECT * INTO parent FROM workflow.csv_batches WHERE id=task.parent_id;
 cfg:=parent.input_payload->'configuration'->'matching';
 SELECT * INTO run FROM workflow.matching_runs WHERE organization_id=parent.organization_id AND run_id=(cfg->>'authorized_run_id')::uuid FOR UPDATE;
 IF NOT FOUND OR run.configuration IS DISTINCT FROM cfg THEN RETURN false; END IF;
 SELECT * INTO inv FROM workflow.csv_investigations WHERE id=p_inv FOR UPDATE;
 IF inv.state IS DISTINCT FROM 'running' OR (inv.owner_task,inv.owner_token,inv.owner_generation) IS DISTINCT FROM (p_task,p_token,p_generation) OR inv.organization_id IS DISTINCT FROM parent.organization_id OR NOT inv.case_id=ANY(task.case_ids) THEN RETURN false; END IF;
 SELECT * INTO batch FROM workflow.matching_batches WHERE organization_id=inv.organization_id AND snapshot_id=inv.snapshot_id AND configuration_hash=inv.configuration_hash FOR UPDATE;
 maximum:=((cfg->'limits'->>'input_tokens')::numeric*(cfg->>'input_usd_per_million')::numeric+(cfg->'limits'->>'output_tokens')::numeric*(cfg->>'output_usd_per_million')::numeric)/1000000;
 IF p_cost IS DISTINCT FROM maximum OR p_cost<=0 OR p_ordinal IS DISTINCT FROM (SELECT count(*)+1 FROM workflow.csv_matching_calls WHERE investigation_id=p_inv) OR p_ordinal>(cfg->'limits'->>'case_requests')::integer OR run.requests>=run.request_limit OR run.reserved+p_cost>run.spend_limit OR batch.requests>=batch.request_limit OR batch.reserved+p_cost>batch.spend_limit OR task.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 INSERT INTO workflow.csv_matching_calls VALUES(p_inv,p_ordinal,p_task,p_generation,p_cost,NULL);
 UPDATE workflow.matching_runs SET requests=requests+1,reserved=reserved+p_cost WHERE organization_id=run.organization_id AND run_id=run.run_id;
 UPDATE workflow.matching_batches SET requests=requests+1,reserved=reserved+p_cost WHERE organization_id=batch.organization_id AND snapshot_id=batch.snapshot_id AND configuration_hash=batch.configuration_hash;
 RETURN true;
END $$;

CREATE FUNCTION workflow.csv_matching_record(p_task uuid,p_token uuid,p_generation bigint,p_inv uuid,p_ordinal integer,p_record jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE task workflow.csv_tasks; inv workflow.csv_investigations; previous jsonb;
BEGIN
 SELECT * INTO task FROM workflow.csv_tasks WHERE id=p_task FOR UPDATE;
 IF task.state IS DISTINCT FROM 'running' OR task.lease_token IS DISTINCT FROM p_token OR task.lease_generation IS DISTINCT FROM p_generation OR task.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 SELECT * INTO inv FROM workflow.csv_investigations WHERE id=p_inv FOR UPDATE;
 IF inv.state IS DISTINCT FROM 'running' OR (inv.owner_task,inv.owner_token,inv.owner_generation) IS DISTINCT FROM (p_task,p_token,p_generation) THEN RETURN false; END IF;
 SELECT response INTO previous FROM workflow.csv_matching_calls WHERE investigation_id=p_inv AND ordinal=p_ordinal;
 IF NOT FOUND THEN RETURN false; END IF;
 IF jsonb_typeof(p_record) IS DISTINCT FROM 'object' OR octet_length(p_record::text)>131072 OR (p_record->>'ordinal')::integer IS DISTINCT FROM p_ordinal THEN RAISE EXCEPTION 'invalid CSV matching record' USING ERRCODE='22023'; END IF;
 IF previous IS NOT NULL AND previous IS DISTINCT FROM p_record THEN RAISE EXCEPTION 'CSV matching record conflict' USING ERRCODE='23505'; END IF;
 UPDATE workflow.csv_matching_calls SET response=p_record WHERE investigation_id=p_inv AND ordinal=p_ordinal AND response IS NULL;
 RETURN true;
END $$;

CREATE FUNCTION workflow.csv_matching_complete(p_task uuid,p_token uuid,p_generation bigint,p_inv uuid,p_result jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE task workflow.csv_tasks; inv workflow.csv_investigations;
BEGIN
 SELECT * INTO task FROM workflow.csv_tasks WHERE id=p_task FOR UPDATE;
 IF task.state IS DISTINCT FROM 'running' OR task.lease_token IS DISTINCT FROM p_token OR task.lease_generation IS DISTINCT FROM p_generation OR task.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 SELECT * INTO inv FROM workflow.csv_investigations WHERE id=p_inv FOR UPDATE;
 IF inv.state NOT IN('running','indeterminate') OR (inv.owner_task,inv.owner_token,inv.owner_generation) IS DISTINCT FROM (p_task,p_token,p_generation) THEN RETURN false; END IF;
 IF p_result->>'investigation_id' IS DISTINCT FROM p_inv::text OR p_result->>'organization_id' IS DISTINCT FROM inv.organization_id::text OR p_result->>'snapshot_id' IS DISTINCT FROM inv.snapshot_id::text OR p_result->>'case_id' IS DISTINCT FROM inv.case_id::text OR p_result->>'input_revision' IS DISTINCT FROM inv.input_revision OR p_result->>'context_fingerprint' IS DISTINCT FROM inv.context_hash OR p_result->>'configuration_fingerprint' IS DISTINCT FROM inv.configuration_hash OR p_result->>'view_fingerprint' IS DISTINCT FROM inv.view_hash OR octet_length(p_result::text)>2097152 THEN RAISE EXCEPTION 'invalid CSV investigation identity' USING ERRCODE='22023'; END IF;
 UPDATE workflow.csv_investigations SET state='completed',result=p_result WHERE id=p_inv;
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION workflow.csv_matching_claim(uuid,uuid,bigint,uuid,text),workflow.csv_matching_reserve(uuid,uuid,bigint,uuid,integer,numeric),workflow.csv_matching_record(uuid,uuid,bigint,uuid,integer,jsonb),workflow.csv_matching_complete(uuid,uuid,bigint,uuid,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.csv_matching_claim(uuid,uuid,bigint,uuid,text),workflow.csv_matching_reserve(uuid,uuid,bigint,uuid,integer,numeric),workflow.csv_matching_record(uuid,uuid,bigint,uuid,integer,jsonb),workflow.csv_matching_complete(uuid,uuid,bigint,uuid,jsonb) TO xs_workflow;

CREATE TABLE workflow.csv_reconciliation_jobs (
 parent_id uuid PRIMARY KEY REFERENCES workflow.csv_batches(id),
 state text NOT NULL DEFAULT 'queued' CHECK(state IN('queued','running','completed','failed')),
 attempt_count integer NOT NULL DEFAULT 0 CHECK(attempt_count BETWEEN 0 AND 3),
 available_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 lease_token uuid,
 lease_generation bigint NOT NULL DEFAULT 0,
 lease_expires_at timestamptz,
 execution_deadline_at timestamptz,
 result jsonb CHECK(result IS NULL OR octet_length(result::text)<=33554432),
 terminal_error text CHECK(terminal_error ~ '^[a-z][a-z0-9_]{0,79}$'),
 CHECK((state='completed')=(result IS NOT NULL)),
 CHECK((state='failed')=(terminal_error IS NOT NULL)),
 CHECK(state<>'running' OR (lease_token IS NOT NULL AND lease_expires_at IS NOT NULL AND execution_deadline_at IS NOT NULL))
);
REVOKE ALL ON workflow.csv_reconciliation_jobs FROM PUBLIC,xs_workflow;
CREATE FUNCTION workflow.csv_reconciliation_guard() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,workflow AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'retained CSV reconciliation' USING ERRCODE='55000'; END IF;
 IF NEW.parent_id IS DISTINCT FROM OLD.parent_id OR (OLD.state IN('completed','failed') AND NEW IS DISTINCT FROM OLD) THEN RAISE EXCEPTION 'immutable CSV reconciliation' USING ERRCODE='55000'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER csv_reconciliation_immutable BEFORE UPDATE OR DELETE ON workflow.csv_reconciliation_jobs FOR EACH ROW EXECUTE FUNCTION workflow.csv_reconciliation_guard();
REVOKE ALL ON FUNCTION workflow.csv_reconciliation_guard() FROM PUBLIC;

CREATE FUNCTION workflow.claim_csv_reconciliation(p_token uuid) RETURNS SETOF workflow.csv_reconciliation_jobs
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE job workflow.csv_reconciliation_jobs;
BEGIN
 IF p_token IS NULL THEN RAISE EXCEPTION 'invalid CSV reconciliation lease' USING ERRCODE='22023'; END IF;
 INSERT INTO workflow.csv_reconciliation_jobs(parent_id)
 SELECT b.id FROM workflow.csv_batches b WHERE EXISTS(SELECT 1 FROM workflow.csv_tasks WHERE parent_id=b.id) AND NOT EXISTS(SELECT 1 FROM workflow.csv_tasks WHERE parent_id=b.id AND state<>'completed') ON CONFLICT DO NOTHING;
 FOR job IN SELECT * FROM workflow.csv_reconciliation_jobs WHERE state='running' AND lease_expires_at<=clock_timestamp() FOR UPDATE SKIP LOCKED LOOP
  UPDATE workflow.csv_reconciliation_jobs SET state=CASE WHEN attempt_count<3 AND execution_deadline_at>clock_timestamp() THEN 'queued' ELSE 'failed' END,
   terminal_error=CASE WHEN execution_deadline_at<=clock_timestamp() THEN 'deadline_exhausted' WHEN attempt_count>=3 THEN 'lease_expired' END,
   available_at=clock_timestamp()+interval '5 seconds',lease_token=NULL,lease_expires_at=NULL WHERE parent_id=job.parent_id;
 END LOOP;
 SELECT * INTO job FROM workflow.csv_reconciliation_jobs WHERE state='queued' AND available_at<=clock_timestamp() AND attempt_count<3 ORDER BY available_at,parent_id FOR UPDATE SKIP LOCKED LIMIT 1;
 IF NOT FOUND THEN RETURN; END IF;
 UPDATE workflow.csv_reconciliation_jobs SET state='running',attempt_count=attempt_count+1,lease_generation=lease_generation+1,lease_token=p_token,lease_expires_at=clock_timestamp()+interval '60 seconds',execution_deadline_at=clock_timestamp()+interval '180 seconds' WHERE parent_id=job.parent_id RETURNING * INTO job;
 RETURN NEXT job;
END $$;

CREATE FUNCTION workflow.csv_reconciliation_operation(p_parent uuid,p_token uuid,p_generation bigint,p_operation text,p_value jsonb DEFAULT NULL) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE job workflow.csv_reconciliation_jobs; parent workflow.csv_batches; calls bigint; expected uuid[]; actual uuid[];
BEGIN
 SELECT * INTO job FROM workflow.csv_reconciliation_jobs WHERE parent_id=p_parent FOR UPDATE;
 IF job.state IS DISTINCT FROM 'running' OR job.lease_token IS DISTINCT FROM p_token OR job.lease_generation IS DISTINCT FROM p_generation OR job.lease_expires_at<=clock_timestamp() THEN RETURN jsonb_build_object('error','lost_lease'); END IF;
 SELECT * INTO parent FROM workflow.csv_batches WHERE id=p_parent;
 SELECT count(*) INTO calls FROM workflow.csv_matching_calls c JOIN workflow.csv_tasks t ON t.id=c.task_id WHERE t.parent_id=p_parent;
 IF p_operation='read' THEN
  RETURN jsonb_build_object('snapshot',parent.input_payload,'provider_attempts',calls,'receipts',(SELECT jsonb_agg(result ORDER BY id) FROM workflow.csv_tasks WHERE parent_id=p_parent AND state='completed'));
 ELSIF p_operation='renew' THEN
  UPDATE workflow.csv_reconciliation_jobs SET lease_expires_at=LEAST(clock_timestamp()+interval '60 seconds',execution_deadline_at) WHERE parent_id=p_parent;
 ELSIF p_operation='finish' THEN
  IF p_value->>'transport_version' IS DISTINCT FROM 'durable-csv-batch-outcome-v1' OR p_value->>'organization_id' IS DISTINCT FROM parent.organization_id::text OR p_value->>'batch_id' IS DISTINCT FROM parent.batch_id::text OR p_value->>'snapshot_id' IS DISTINCT FROM parent.snapshot_id::text OR p_value->>'snapshot_fingerprint' IS DISTINCT FROM parent.input_fingerprint OR (p_value->>'provider_attempts')::bigint IS DISTINCT FROM calls OR octet_length(p_value::text)>33554432 THEN RAISE EXCEPTION 'CSV outcome identity conflict' USING ERRCODE='22023'; END IF;
  SELECT array_agg((m->>'case_id')::uuid) INTO expected FROM jsonb_array_elements(parent.input_payload->'context'->'registry') m;
  SELECT array_agg(value::uuid) INTO actual FROM jsonb_array_elements_text(p_value->'case_ids');
  IF cardinality(actual) IS DISTINCT FROM cardinality(expected) OR (SELECT count(DISTINCT c) FROM unnest(actual) c)<>cardinality(expected) OR NOT actual @> expected THEN RAISE EXCEPTION 'incomplete CSV outcome' USING ERRCODE='22023'; END IF;
  IF EXISTS(SELECT 1 FROM workflow.csv_tasks WHERE parent_id=p_parent AND state<>'completed') THEN RETURN jsonb_build_object('error','csv_batch_incomplete'); END IF;
  IF jsonb_array_length(p_value->'receipt_fingerprints') IS DISTINCT FROM (SELECT count(*)::integer FROM workflow.csv_tasks WHERE parent_id=p_parent)
  OR EXISTS(SELECT 1 FROM workflow.csv_tasks t WHERE t.parent_id=p_parent AND NOT p_value->'receipt_fingerprints' ? encode(sha256(convert_to(workflow.matching_canonical(t.result),'UTF8')),'hex')) THEN RAISE EXCEPTION 'CSV receipt conflict' USING ERRCODE='22023'; END IF;
  UPDATE workflow.csv_reconciliation_jobs SET state='completed',result=p_value,lease_token=NULL,lease_expires_at=NULL WHERE parent_id=p_parent;
 ELSIF p_operation='fail' THEN
  IF p_value->>'code' IS NULL OR p_value->>'code' !~ '^[a-z][a-z0-9_]{0,79}$' OR jsonb_typeof(p_value->'retryable') IS DISTINCT FROM 'boolean' THEN RAISE EXCEPTION 'invalid CSV failure' USING ERRCODE='22023'; END IF;
  UPDATE workflow.csv_reconciliation_jobs SET state=CASE WHEN (p_value->>'retryable')::boolean AND attempt_count<3 THEN 'queued' ELSE 'failed' END,
   terminal_error=CASE WHEN NOT (p_value->>'retryable')::boolean OR attempt_count>=3 THEN p_value->>'code' END,
   available_at=clock_timestamp()+make_interval(secs=>attempt_count*5),lease_token=NULL,lease_expires_at=NULL WHERE parent_id=p_parent;
 ELSE RAISE EXCEPTION 'invalid CSV reconciliation operation' USING ERRCODE='22023'; END IF;
 RETURN jsonb_build_object('ok',true);
END $$;

CREATE FUNCTION workflow.csv_outcome(p_org uuid,p_parent uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 SELECT jsonb_build_object('state',r.state,'result',r.result,'terminal_error',r.terminal_error,'attempt_count',r.attempt_count) FROM workflow.csv_reconciliation_jobs r JOIN workflow.csv_batches b ON b.id=r.parent_id WHERE b.organization_id=p_org AND b.id=p_parent;
$$;
CREATE TABLE workflow.csv_workers(id uuid PRIMARY KEY,heartbeat_at timestamptz NOT NULL);
REVOKE ALL ON workflow.csv_workers FROM PUBLIC,xs_workflow;
CREATE FUNCTION workflow.csv_heartbeat(p_worker uuid) RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 INSERT INTO workflow.csv_workers VALUES(p_worker,clock_timestamp()) ON CONFLICT(id) DO UPDATE SET heartbeat_at=excluded.heartbeat_at;
 DELETE FROM workflow.csv_workers WHERE heartbeat_at<clock_timestamp()-interval '1 day';
$$;
CREATE FUNCTION workflow.csv_ready() RETURNS boolean LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 SELECT EXISTS(SELECT 1 FROM workflow.csv_workers WHERE heartbeat_at>clock_timestamp()-interval '60 seconds');
$$;
REVOKE ALL ON FUNCTION workflow.claim_csv_reconciliation(uuid),workflow.csv_reconciliation_operation(uuid,uuid,bigint,text,jsonb),workflow.csv_outcome(uuid,uuid),workflow.csv_heartbeat(uuid),workflow.csv_ready() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.claim_csv_reconciliation(uuid),workflow.csv_reconciliation_operation(uuid,uuid,bigint,text,jsonb),workflow.csv_outcome(uuid,uuid),workflow.csv_heartbeat(uuid),workflow.csv_ready() TO xs_workflow;
CREATE FUNCTION workflow.csv_batch_summary(p_org uuid,p_parent uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
 SELECT jsonb_build_object('id',b.id,'snapshot_fingerprint',b.input_fingerprint,
 'tasks',(SELECT jsonb_agg(jsonb_build_object('id',t.id,'state',t.state,'case_ids',t.case_ids,'attempt_count',t.attempt_count,'terminal_error',t.terminal_error) ORDER BY t.id) FROM workflow.csv_tasks t WHERE t.parent_id=b.id),
 'reconciliation',(SELECT jsonb_build_object('state',r.state,'attempt_count',r.attempt_count,'terminal_error',r.terminal_error) FROM workflow.csv_reconciliation_jobs r WHERE r.parent_id=b.id))
 FROM workflow.csv_batches b WHERE b.id=p_parent AND b.organization_id=p_org;
$$;
REVOKE ALL ON FUNCTION workflow.csv_batch_summary(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.csv_batch_summary(uuid,uuid) TO xs_workflow;
