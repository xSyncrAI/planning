-- The existing run ledger is the common authorization namespace. Different
-- capabilities cannot independently allocate the same authorized run UUID.
CREATE TABLE workflow.pdf_batches (
 organization_id uuid NOT NULL, batch_id uuid NOT NULL, run_id uuid NOT NULL,
 configuration_hash text NOT NULL,
 request_limit integer NOT NULL CHECK(request_limit BETWEEN 1 AND 100),
 spend_limit numeric NOT NULL CHECK(spend_limit>0),
 requests integer NOT NULL DEFAULT 0, reserved numeric NOT NULL DEFAULT 0,
 PRIMARY KEY(organization_id,batch_id,run_id),
 FOREIGN KEY(organization_id,run_id) REFERENCES workflow.matching_runs,
 CHECK(requests BETWEEN 0 AND request_limit AND reserved BETWEEN 0 AND spend_limit)
);
CREATE TABLE workflow.pdf_documents (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), organization_id uuid NOT NULL,
 document_id uuid NOT NULL, occurrence_id uuid NOT NULL,
 content_hash text NOT NULL CHECK(content_hash~'^[0-9a-f]{64}$'),
 preparation_hash text NOT NULL CHECK(preparation_hash~'^[0-9a-f]{64}$'),
 profile_hash text NOT NULL CHECK(profile_hash~'^[0-9a-f]{64}$'),
 UNIQUE(organization_id,document_id,occurrence_id,content_hash,preparation_hash,profile_hash)
);
CREATE TABLE workflow.pdf_extractions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), document_key uuid NOT NULL REFERENCES workflow.pdf_documents(id),
 generation uuid NOT NULL, configuration jsonb NOT NULL,
 owner_job uuid NOT NULL REFERENCES workflow.jobs(id), owner_token uuid NOT NULL,
 owner_generation bigint NOT NULL,
 phase text NOT NULL DEFAULT 'running' CHECK(phase IN('running','indeterminate','finished','abandoned')),
 result jsonb, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(document_key,generation), CHECK((phase='finished')=(result IS NOT NULL))
);
CREATE TABLE workflow.pdf_calls (
 extraction_id uuid NOT NULL REFERENCES workflow.pdf_extractions(id),
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 2),
 job_id uuid NOT NULL REFERENCES workflow.jobs(id), lease_generation bigint NOT NULL,
 reserved numeric NOT NULL CHECK(reserved>0), response jsonb, fields jsonb,
 PRIMARY KEY(extraction_id,ordinal)
);
REVOKE ALL ON workflow.pdf_batches,workflow.pdf_documents,workflow.pdf_extractions,workflow.pdf_calls FROM PUBLIC,xs_workflow;

CREATE FUNCTION workflow.pdf_profile(p_cfg jsonb) RETURNS text LANGUAGE sql IMMUTABLE SET search_path=pg_catalog,workflow AS $$
 SELECT encode(sha256(convert_to(workflow.matching_canonical(jsonb_build_object(
 'mode',p_cfg->'mode','model',p_cfg->'model','prompt_version',p_cfg->'prompt_version',
 'parser_version',p_cfg->'parser_version','schema_version',p_cfg->'schema_version',
 'input_tokens',p_cfg->'limits'->'input_tokens','output_tokens',p_cfg->'limits'->'output_tokens')),'UTF8')),'hex');
$$;
REVOKE ALL ON FUNCTION workflow.pdf_profile(jsonb) FROM PUBLIC;

CREATE FUNCTION workflow.pdf_claim(p_job uuid,p_token uuid,p_generation bigint,p_document uuid,p_profile text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs; cfg jsonb; doc jsonb; key workflow.pdf_documents; attempt workflow.pdf_extractions; prior workflow.pdf_extractions; holder workflow.jobs; h text; command uuid;
BEGIN
 SELECT * INTO j FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF j.state IS DISTINCT FROM 'running' OR j.lease_token IS DISTINCT FROM p_token OR j.lease_generation IS DISTINCT FROM p_generation OR j.lease_expires_at<=clock_timestamp() THEN RETURN jsonb_build_object('error','lost_lease'); END IF;
 cfg:=j.input_payload->'request'->'configuration'->'extraction';
 command:=(j.input_payload->'request'->>'extraction_generation')::uuid;
 SELECT value INTO doc FROM jsonb_array_elements(j.input_payload->'documents') WHERE value->>'document_id'=p_document::text AND value->>'profile'='pdf';
 IF j.input_payload->>'transport_version' IS DISTINCT FROM 'durable-business-v4' OR cfg->>'mode' IS DISTINCT FROM 'openai' OR command IS NULL OR doc IS NULL OR workflow.pdf_profile(cfg) IS DISTINCT FROM p_profile
 OR coalesce((cfg->'limits'->>'document_requests')::integer,0) NOT BETWEEN 1 AND 2
 OR coalesce((cfg->'limits'->>'execution_requests')::integer,0) NOT BETWEEN 1 AND 6
 OR coalesce((cfg->'limits'->>'input_tokens')::integer,0) NOT BETWEEN 1000 AND 12000
 OR coalesce((cfg->'limits'->>'output_tokens')::integer,0) NOT BETWEEN 1000 AND 8192
 THEN RAISE EXCEPTION 'invalid PDF extraction request'; END IF;
 h:=encode(sha256(convert_to(workflow.matching_canonical(cfg),'UTF8')),'hex');
 INSERT INTO workflow.matching_runs(organization_id,run_id,configuration,request_limit,spend_limit)
 VALUES(j.organization_id,(cfg->>'authorized_run_id')::uuid,jsonb_build_object('capability','pdf-extraction','configuration',cfg),(cfg->>'run_requests')::integer,(cfg->>'run_spend_usd')::numeric) ON CONFLICT DO NOTHING;
 PERFORM 1 FROM workflow.matching_runs WHERE organization_id=j.organization_id AND run_id=(cfg->>'authorized_run_id')::uuid AND configuration=jsonb_build_object('capability','pdf-extraction','configuration',cfg) FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'authorized run configuration conflict'; END IF;
 INSERT INTO workflow.pdf_batches(organization_id,batch_id,run_id,configuration_hash,request_limit,spend_limit)
 VALUES(j.organization_id,(j.input_payload->'request'->>'batch_id')::uuid,(cfg->>'authorized_run_id')::uuid,h,(cfg->'limits'->>'batch_requests')::integer,(cfg->>'batch_spend_usd')::numeric) ON CONFLICT DO NOTHING;
 PERFORM 1 FROM workflow.pdf_batches WHERE organization_id=j.organization_id AND batch_id=(j.input_payload->'request'->>'batch_id')::uuid AND run_id=(cfg->>'authorized_run_id')::uuid AND configuration_hash=h;
 IF NOT FOUND THEN RAISE EXCEPTION 'PDF batch configuration conflict'; END IF;
 INSERT INTO workflow.pdf_documents(organization_id,document_id,occurrence_id,content_hash,preparation_hash,profile_hash)
 VALUES(j.organization_id,p_document,(doc->>'occurrence_id')::uuid,doc->>'content_hash',doc->>'preparation_fingerprint',p_profile) ON CONFLICT DO NOTHING;
 SELECT * INTO key FROM workflow.pdf_documents WHERE organization_id=j.organization_id AND document_id=p_document AND occurrence_id=(doc->>'occurrence_id')::uuid AND content_hash=doc->>'content_hash' AND preparation_hash=doc->>'preparation_fingerprint' AND profile_hash=p_profile FOR UPDATE;
 -- Successful, permanent and uncertain outcomes are shared across all owner runs.
 SELECT * INTO prior FROM workflow.pdf_extractions WHERE document_key=key.id AND phase='finished' AND result->>'state' IN ('completed','permanent_failed','indeterminate') ORDER BY created_at,id LIMIT 1;
 IF FOUND THEN RETURN jsonb_build_object('record',prior.result,'extraction_id',prior.id); END IF;
 SELECT * INTO prior FROM workflow.pdf_extractions WHERE document_key=key.id AND phase IN ('running','indeterminate') ORDER BY created_at,id LIMIT 1 FOR UPDATE;
 IF FOUND THEN
  SELECT * INTO holder FROM workflow.jobs WHERE id=prior.owner_job;
  IF (prior.owner_job,prior.owner_token,prior.owner_generation) IS DISTINCT FROM (p_job,p_token,p_generation) AND holder.state='running' AND holder.lease_token=prior.owner_token AND holder.lease_generation=prior.owner_generation AND holder.lease_expires_at>clock_timestamp() THEN RETURN jsonb_build_object('waiting',true); END IF;
  IF prior.generation<>command AND NOT EXISTS(SELECT 1 FROM workflow.pdf_calls WHERE extraction_id=prior.id) THEN
   UPDATE workflow.pdf_extractions SET phase='abandoned' WHERE id=prior.id;
  ELSE
   UPDATE workflow.pdf_extractions SET owner_job=p_job,owner_token=p_token,owner_generation=p_generation,phase=CASE WHEN phase='indeterminate' OR EXISTS(SELECT 1 FROM workflow.pdf_calls WHERE extraction_id=prior.id AND response IS NULL) THEN 'indeterminate' ELSE 'running' END WHERE id=prior.id RETURNING * INTO attempt;
  END IF;
 END IF;
 IF attempt.id IS NULL THEN
  INSERT INTO workflow.pdf_extractions(document_key,generation,configuration,owner_job,owner_token,owner_generation) VALUES(key.id,command,cfg,p_job,p_token,p_generation) ON CONFLICT DO NOTHING;
  SELECT * INTO attempt FROM workflow.pdf_extractions WHERE document_key=key.id AND generation=command FOR UPDATE;
  IF attempt.configuration<>cfg THEN RAISE EXCEPTION 'PDF generation configuration conflict'; END IF;
  IF attempt.phase='finished' THEN RETURN jsonb_build_object('record',attempt.result,'extraction_id',attempt.id); END IF;
 END IF;
 IF j.lease_expires_at<=clock_timestamp() THEN RAISE EXCEPTION 'extraction_lost_lease'; END IF;
 RETURN jsonb_build_object('extraction_id',attempt.id,'generation',attempt.generation,'phase',attempt.phase,'calls',(SELECT coalesce(jsonb_agg(jsonb_build_object('ordinal',ordinal,'reserved_usd',reserved::text,'record',response,'fields',fields) ORDER BY ordinal),'[]') FROM workflow.pdf_calls WHERE extraction_id=attempt.id));
END $$;

CREATE FUNCTION workflow.pdf_reserve(p_job uuid,p_token uuid,p_generation bigint,p_extraction uuid,p_ordinal integer,p_cost numeric) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE j workflow.jobs; attempt workflow.pdf_extractions; cfg jsonb; allowance workflow.matching_runs; batch workflow.pdf_batches; maximum numeric;
BEGIN
 SELECT * INTO j FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF j.state IS DISTINCT FROM 'running' OR j.lease_token IS DISTINCT FROM p_token OR j.lease_generation IS DISTINCT FROM p_generation OR j.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 cfg:=j.input_payload->'request'->'configuration'->'extraction';
 SELECT * INTO allowance FROM workflow.matching_runs WHERE organization_id=j.organization_id AND run_id=(cfg->>'authorized_run_id')::uuid AND configuration=jsonb_build_object('capability','pdf-extraction','configuration',cfg) FOR UPDATE;
 IF NOT FOUND THEN RETURN false; END IF;
 SELECT * INTO attempt FROM workflow.pdf_extractions WHERE id=p_extraction FOR UPDATE;
 IF attempt.phase IS DISTINCT FROM 'running' OR (attempt.owner_job,attempt.owner_token,attempt.owner_generation) IS DISTINCT FROM (p_job,p_token,p_generation) OR attempt.configuration<>cfg OR attempt.generation IS DISTINCT FROM (j.input_payload->'request'->>'extraction_generation')::uuid THEN RETURN false; END IF;
 SELECT * INTO batch FROM workflow.pdf_batches WHERE organization_id=j.organization_id AND batch_id=(j.input_payload->'request'->>'batch_id')::uuid AND run_id=(cfg->>'authorized_run_id')::uuid FOR UPDATE;
 maximum:=ceil(((cfg->'limits'->>'input_tokens')::numeric*(cfg->>'input_usd_per_million')::numeric+(cfg->'limits'->>'output_tokens')::numeric*(cfg->>'output_usd_per_million')::numeric)*1000)/1000000000;
 IF p_ordinal>1 AND NOT EXISTS(SELECT 1 FROM workflow.pdf_calls WHERE extraction_id=p_extraction AND ordinal=p_ordinal-1 AND response->>'outcome' IN ('connection','timeout','rate_limit','server')) THEN RETURN false; END IF;
 IF p_cost IS DISTINCT FROM maximum OR p_cost<=0 OR p_ordinal<>(SELECT count(*)+1 FROM workflow.pdf_calls WHERE extraction_id=p_extraction) OR p_ordinal>(cfg->'limits'->>'document_requests')::integer OR allowance.requests>=allowance.request_limit OR allowance.reserved+p_cost>allowance.spend_limit OR batch.requests>=batch.request_limit OR batch.reserved+p_cost>batch.spend_limit OR (SELECT count(*) FROM workflow.pdf_calls WHERE job_id=p_job AND lease_generation=p_generation)>=(cfg->'limits'->>'execution_requests')::integer THEN RETURN false; END IF;
 IF j.lease_expires_at<=clock_timestamp() THEN RETURN false; END IF;
 INSERT INTO workflow.pdf_calls VALUES(p_extraction,p_ordinal,p_job,p_generation,p_cost,NULL,NULL);
 UPDATE workflow.matching_runs SET requests=requests+1,reserved=reserved+p_cost WHERE organization_id=allowance.organization_id AND run_id=allowance.run_id;
 UPDATE workflow.pdf_batches SET requests=requests+1,reserved=reserved+p_cost WHERE organization_id=batch.organization_id AND batch_id=batch.batch_id AND run_id=batch.run_id;
 RETURN true;
END $$;

CREATE FUNCTION workflow.pdf_record(p_job uuid,p_token uuid,p_generation bigint,p_extraction uuid,p_ordinal integer,p_record jsonb,p_fields jsonb) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE attempt workflow.pdf_extractions;
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF NOT EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp()) THEN RETURN false; END IF;
 SELECT * INTO attempt FROM workflow.pdf_extractions WHERE id=p_extraction FOR UPDATE;
 IF attempt.phase IS DISTINCT FROM 'running' OR (attempt.owner_job,attempt.owner_token,attempt.owner_generation) IS DISTINCT FROM (p_job,p_token,p_generation) THEN RETURN false; END IF;
 IF jsonb_typeof(p_record) IS DISTINCT FROM 'object' OR EXISTS(SELECT 1 FROM jsonb_object_keys(p_record) k WHERE k NOT IN ('ordinal','outcome','requested_model','returned_model','input_tokens','output_tokens','reserved_usd','timeout_seconds','latency_seconds')) THEN RAISE EXCEPTION 'invalid PDF record keys'; END IF;
 IF octet_length(p_record::text)>8192 OR p_record->>'ordinal' IS DISTINCT FROM p_ordinal::text OR NOT coalesce(p_record->>'outcome' IN ('completed','connection','timeout','rate_limit','server','invalid_response','indeterminate','cancelled'),false) OR (p_record->>'requested_model') IS DISTINCT FROM attempt.configuration->>'model'
 OR ((p_record->>'outcome'='completed') IS DISTINCT FROM coalesce((jsonb_typeof(p_fields)='array'),false)) OR coalesce(octet_length(p_fields::text),0)>524288
 THEN RAISE EXCEPTION 'invalid PDF provider record'; END IF;
 IF (p_record->>'input_tokens' IS NULL) IS DISTINCT FROM (p_record->>'output_tokens' IS NULL) THEN RAISE EXCEPTION 'partial PDF usage'; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_each(p_record) x WHERE x.key IN ('input_tokens','output_tokens') AND x.value<>'null'::jsonb AND (jsonb_typeof(x.value)<>'number' OR (x.value#>>'{}')!~'^[0-9]+$')) THEN RAISE EXCEPTION 'invalid PDF usage'; END IF;
 IF NOT EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp()) THEN RETURN false; END IF;
 UPDATE workflow.pdf_calls SET response=p_record,fields=p_fields WHERE extraction_id=p_extraction AND ordinal=p_ordinal AND response IS NULL AND (p_record->>'reserved_usd')::numeric=reserved;
 RETURN FOUND;
END $$;

CREATE FUNCTION workflow.pdf_complete(p_job uuid,p_token uuid,p_generation bigint,p_extraction uuid,p_result jsonb) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,workflow AS $$
DECLARE attempt workflow.pdf_extractions; doc workflow.pdf_documents; actual jsonb; last_call workflow.pdf_calls; unknown boolean;
BEGIN
 PERFORM 1 FROM workflow.jobs WHERE id=p_job FOR UPDATE;
 IF NOT EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp()) THEN RETURN false; END IF;
 SELECT * INTO attempt FROM workflow.pdf_extractions WHERE id=p_extraction FOR UPDATE;
 IF NOT EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp()) THEN RETURN false; END IF;
 IF attempt.phase='finished' THEN RETURN attempt.result=p_result; END IF;
 IF (attempt.owner_job,attempt.owner_token,attempt.owner_generation) IS DISTINCT FROM (p_job,p_token,p_generation) THEN RETURN false; END IF;
 SELECT * INTO doc FROM workflow.pdf_documents WHERE id=attempt.document_key;
 SELECT coalesce(jsonb_agg(response ORDER BY ordinal),'[]'),coalesce(bool_or(response IS NULL OR response->>'outcome' IN ('indeterminate','cancelled')),false) INTO actual,unknown FROM workflow.pdf_calls WHERE extraction_id=attempt.id;
 SELECT * INTO last_call FROM workflow.pdf_calls WHERE extraction_id=attempt.id ORDER BY ordinal DESC LIMIT 1;
 IF octet_length(p_result::text)>1048576 OR p_result->>'id' IS DISTINCT FROM attempt.id::text OR p_result->>'generation' IS DISTINCT FROM attempt.generation::text OR p_result->>'organization_id' IS DISTINCT FROM doc.organization_id::text OR p_result->>'document_id' IS DISTINCT FROM doc.document_id::text OR p_result->>'occurrence_id' IS DISTINCT FROM doc.occurrence_id::text OR p_result->>'content_hash' IS DISTINCT FROM doc.content_hash OR p_result->>'preparation_fingerprint' IS DISTINCT FROM doc.preparation_hash OR p_result->>'configuration_fingerprint' IS DISTINCT FROM doc.profile_hash THEN RAISE EXCEPTION 'invalid PDF extraction identity'; END IF;
 IF unknown OR attempt.phase='indeterminate' THEN
  IF p_result->>'state' IS DISTINCT FROM 'indeterminate' OR p_result->>'failure_code' IS DISTINCT FROM 'extraction_indeterminate' THEN RAISE EXCEPTION 'uncertain PDF dispatch cannot complete'; END IF;
  IF jsonb_array_length(p_result->'calls')<>(SELECT count(*) FROM workflow.pdf_calls WHERE extraction_id=attempt.id) OR EXISTS(SELECT 1 FROM workflow.pdf_calls c WHERE extraction_id=attempt.id AND response IS NOT NULL AND NOT coalesce((p_result->'calls') @> jsonb_build_array(response),false)) THEN RAISE EXCEPTION 'PDF call audit mismatch'; END IF;
  IF EXISTS(SELECT 1 FROM workflow.pdf_calls c WHERE extraction_id=attempt.id AND response IS NULL AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_result->'calls') x WHERE (x->>'ordinal')::integer=c.ordinal AND (x->>'reserved_usd')::numeric=c.reserved AND x->>'outcome'='indeterminate' AND x->>'requested_model'=attempt.configuration->>'model' AND x->'input_tokens'='null'::jsonb AND x->'output_tokens'='null'::jsonb AND x->'returned_model'='null'::jsonb)) THEN RAISE EXCEPTION 'invalid unknown PDF dispatch audit'; END IF;
 ELSE
  IF p_result->'calls' IS DISTINCT FROM actual THEN RAISE EXCEPTION 'PDF call audit mismatch'; END IF;
  IF p_result->>'state'='completed' AND (last_call.response->>'outcome' IS DISTINCT FROM 'completed' OR p_result->'fields' IS DISTINCT FROM last_call.fields) THEN RAISE EXCEPTION 'PDF fields not recorded'; END IF;
  IF p_result->>'state'='transient_failed' AND EXISTS(SELECT 1 FROM jsonb_array_elements(actual) x WHERE x->>'outcome' NOT IN ('connection','timeout','rate_limit','server')) THEN RAISE EXCEPTION 'invalid transient PDF failure'; END IF;
 END IF;
 IF jsonb_array_length(p_result->'calls') NOT BETWEEN 1 AND 2 THEN RAISE EXCEPTION 'missing PDF calls'; END IF;
 IF p_result->>'state'='permanent_failed' AND last_call.response->>'outcome' IS DISTINCT FROM 'invalid_response' THEN RAISE EXCEPTION 'invalid permanent PDF failure'; END IF;
 IF NOT coalesce(p_result->>'state' IN ('completed','transient_failed','permanent_failed','indeterminate'),false) OR jsonb_typeof(p_result->'fields') IS DISTINCT FROM 'array' OR (p_result->>'state'<>'completed' AND p_result->'fields'<>'[]'::jsonb) THEN RAISE EXCEPTION 'invalid PDF extraction state'; END IF;
 UPDATE workflow.pdf_extractions SET phase='finished',result=p_result WHERE id=attempt.id AND EXISTS(SELECT 1 FROM workflow.jobs WHERE id=p_job AND state='running' AND lease_token=p_token AND lease_generation=p_generation AND lease_expires_at>clock_timestamp());
 RETURN FOUND;
END $$;
REVOKE ALL ON FUNCTION workflow.pdf_claim(uuid,uuid,bigint,uuid,text),workflow.pdf_reserve(uuid,uuid,bigint,uuid,integer,numeric),workflow.pdf_record(uuid,uuid,bigint,uuid,integer,jsonb,jsonb),workflow.pdf_complete(uuid,uuid,bigint,uuid,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION workflow.pdf_claim(uuid,uuid,bigint,uuid,text),workflow.pdf_reserve(uuid,uuid,bigint,uuid,integer,numeric),workflow.pdf_record(uuid,uuid,bigint,uuid,integer,jsonb,jsonb),workflow.pdf_complete(uuid,uuid,bigint,uuid,jsonb) TO xs_workflow;
