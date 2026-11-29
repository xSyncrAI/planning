-- Additive lane: no legacy request, matching budget or accepted history rewrite.
CREATE TABLE app.csv_capabilities(worker_id uuid PRIMARY KEY,available boolean NOT NULL,observed_at timestamptz NOT NULL);
CREATE TABLE app.csv_analysis_requests(request_id uuid PRIMARY KEY REFERENCES app.analysis_requests(id),organization_id uuid NOT NULL REFERENCES app.organizations(id));
CREATE TABLE app.csv_parent_envelopes(organization_id uuid NOT NULL REFERENCES app.organizations(id),fingerprint app.fingerprint NOT NULL,payload jsonb NOT NULL,PRIMARY KEY(organization_id,fingerprint));
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['csv_capabilities','csv_analysis_requests','csv_parent_envelopes'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING (true) WITH CHECK (true)',t);
  EXECUTE format('GRANT SELECT,INSERT,UPDATE ON app.%I TO xs_gate',t);
 END LOOP;
 FOREACH t IN ARRAY ARRAY['csv_analysis_requests','csv_parent_envelopes'] LOOP
  EXECUTE format('CREATE TRIGGER immutable_csv BEFORE UPDATE OR DELETE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite()',t);
 END LOOP;
END $$;
CREATE FUNCTION app.csv_capability_heartbeat(p_worker uuid,p_available boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$ BEGIN
 INSERT INTO app.csv_capabilities VALUES(p_worker,p_available,clock_timestamp()) ON CONFLICT(worker_id) DO UPDATE SET available=excluded.available,observed_at=excluded.observed_at;
 RETURN true;
END $$;
CREATE FUNCTION app.csv_runtime_ready() RETURNS boolean LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT EXISTS(SELECT 1 FROM app.csv_capabilities WHERE available AND observed_at>clock_timestamp()-interval '45 seconds')
$$;
CREATE FUNCTION app.csv_analysis_readiness(p_org uuid,p_batch uuid,p_caps jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE ready jsonb; reasons jsonb; docs uuid[]; nlines integer; suppliers integer; pos integer; receipts integer; kinds text[]; valid boolean;
BEGIN
 ready:=app.analysis_readiness(p_org,p_batch);
 IF ready ? 'error' THEN RETURN ready; END IF;
 reasons:=ready->'reason_codes';
 SELECT coalesce(array_agg(document_id),'{}') INTO docs FROM app.batch_finalization_documents WHERE organization_id=p_org AND batch_id=p_batch AND disposition='included';
 SELECT count(*) FILTER(WHERE r.record_kind='invoice'),count(*) FILTER(WHERE r.record_kind='supplier'),count(*) FILTER(WHERE r.record_kind='po'),count(*) FILTER(WHERE r.record_kind='receipt')
 INTO nlines,suppliers,pos,receipts FROM app.source_rows s JOIN app.source_records r ON r.organization_id=s.organization_id AND r.id=s.source_record_id WHERE r.organization_id=p_org AND r.document_id=ANY(docs);
 SELECT array_agg(DISTINCT record_kind ORDER BY record_kind) INTO kinds FROM app.source_records WHERE organization_id=p_org AND document_id=ANY(docs);
 valid:=cardinality(docs)=4 AND kinds=ARRAY['invoice','po','receipt','supplier'] AND
  NOT EXISTS(SELECT document_id FROM app.source_records WHERE organization_id=p_org AND document_id=ANY(docs) GROUP BY document_id HAVING count(DISTINCT record_kind)<>1) AND
  NOT EXISTS(SELECT 1 FROM app.document_validations WHERE organization_id=p_org AND document_id=ANY(docs) AND detected_profile<>'csv');
 IF NOT coalesce(valid,false) THEN reasons:=reasons||'"unsupported_csv_layout"'; END IF;
 IF suppliers>10 OR pos>100 OR receipts>100 THEN reasons:=reasons||'"csv_reference_capacity_exceeded"'; END IF;
 IF (SELECT coalesce(sum(byte_count),0) FROM app.documents WHERE organization_id=p_org AND id=ANY(docs))>10000000 THEN reasons:=reasons||'"csv_byte_capacity_exceeded"'; END IF;
 IF (ready->>'invoice_count')::integer>LEAST(100,(p_caps->>'cases')::integer) OR nlines>LEAST(1000,(p_caps->>'lines')::integer) OR suppliers>10 OR pos>100 OR receipts>100 OR
  (SELECT coalesce(sum(byte_count),0) FROM app.documents WHERE organization_id=p_org AND id=ANY(docs))>10000000 THEN reasons:=reasons||'"analysis_capacity_exceeded"'; END IF;
 IF NOT app.csv_runtime_ready() THEN reasons:=reasons||'"csv_worker_unavailable"'; END IF;
 RETURN ready||jsonb_build_object('allowed',(ready->>'allowed')::boolean AND jsonb_array_length(reasons)=0,'reason_codes',reasons,'invoice_limit',LEAST(100,(p_caps->>'cases')::integer),'line_count',nlines,'line_limit',LEAST(1000,(p_caps->>'lines')::integer));
END $$;

CREATE OR REPLACE FUNCTION app.submit_owner_csv_analysis(p_org uuid,p_batch uuid,p_case uuid,p_key text,p_cmd jsonb,p_caps jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
#variable_conflict use_column
DECLARE b app.batches; c app.cases; h app.normalized_invoice_headers; l app.normalized_invoice_lines;
 rev app.case_revisions; ln app.case_line_revisions; pr app.field_provenance;
 ready jsonb; cfg jsonb; prior app.analysis_submissions; scope_key text; fp text; docs uuid[];
 sid uuid:=gen_random_uuid(); aid uuid:=gen_random_uuid(); snap uuid; cid uuid; rid uuid; lid uuid; req uuid;
 composition jsonb; old_comp jsonb; payload jsonb; ids uuid[]:='{}'; receipt jsonb; rawcfg jsonb;
 now_at timestamptz:=clock_timestamp(); references_json jsonb; links_json jsonb; registry_json jsonb; prov jsonb; original_provenance uuid; context_fp text; context_wire text;
BEGIN
 IF NOT app.member_access(p_org,true) OR NOT EXISTS(SELECT 1 FROM app.memberships WHERE organization_id=p_org AND user_id=app.context_uuid('xsyncrai.user_id') AND role='owner' AND revoked_at IS NULL) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 -- Configuration selection and installation use the same organization lock.
 PERFORM id FROM app.organizations WHERE id=p_org FOR SHARE;
 SELECT * INTO b FROM app.batches WHERE organization_id=p_org AND id=p_batch FOR UPDATE;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 IF p_case IS NOT NULL AND NOT EXISTS(SELECT 1 FROM app.cases WHERE organization_id=p_org AND batch_id=p_batch AND id=p_case) THEN RETURN jsonb_build_object('error','not_found'); END IF;
 PERFORM id FROM app.cases WHERE organization_id=p_org AND batch_id=p_batch ORDER BY id FOR UPDATE;
 scope_key:=CASE WHEN p_case IS NULL THEN 'batch:'||p_batch::text ELSE 'case:'||p_case::text END;
 fp:=app.analysis_fingerprint(p_cmd);
 SELECT * INTO prior FROM app.analysis_submissions WHERE organization_id=p_org AND scope=scope_key AND idempotency_key=p_key;
 IF FOUND THEN
  IF prior.command_fingerprint<>fp THEN RETURN jsonb_build_object('error','idempotency_conflict'); END IF;
  RETURN prior.receipt;
 END IF;
 IF p_key IS NULL OR length(p_key) NOT BETWEEN 1 AND 256 THEN RETURN jsonb_build_object('error','validation_error'); END IF;
 IF p_case IS NULL AND EXISTS(SELECT 1 FROM app.analysis_submissions WHERE organization_id=p_org AND batch_id=p_batch AND case_id IS NULL) THEN RETURN jsonb_build_object('error','batch_analysis_started'); END IF;
 ready:=app.csv_analysis_readiness(p_org,p_batch,p_caps); cfg:=ready->'configuration';
 IF cfg='null'::jsonb OR cfg IS NULL THEN RETURN jsonb_build_object('error','dependency_unavailable'); END IF;
 rawcfg:=p_cmd-'expected_context_generation'-'expected_case_version';
 IF rawcfg<>cfg OR p_cmd->>'expected_context_generation'<>b.context_generation::text THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
 -- Only the application server supplies matching through the private capability
 -- argument. It is absent from the public command and pinned into the immutable
 -- payload before requests are inserted. Idempotent retries return above this line.
 IF NOT (p_caps ? 'matching') THEN RETURN jsonb_build_object('error','dependency_unavailable'); END IF;
 IF p_caps ? 'matching' THEN
  IF p_caps->'matching'->>'mode' NOT IN ('openai','deterministic')
   OR jsonb_typeof(p_caps->'matching') IS DISTINCT FROM 'object'
   OR coalesce((p_caps->'matching'->'limits'->>'registry_cases')::integer,0) NOT BETWEEN 1 AND 3
  THEN RETURN jsonb_build_object('error','analysis_capacity_exceeded'); END IF;
  cfg:=cfg||jsonb_build_object('matching',p_caps->'matching');
 END IF;
 IF ready->'reason_codes' ? 'unsupported_origin' THEN RETURN jsonb_build_object('error','unsupported_origin'); END IF;
 IF jsonb_array_length(ready->'reason_codes')>0 THEN RETURN jsonb_build_object('error','batch_not_ready'); END IF;
 IF (ready->>'invoice_count')::integer>(p_caps->>'cases')::integer THEN RAISE EXCEPTION 'capacity' USING ERRCODE='54000'; END IF;
 SELECT array_agg(document_id ORDER BY document_id) INTO docs FROM app.batch_finalization_documents WHERE organization_id=p_org AND batch_id=p_batch AND disposition='included';
 IF (SELECT count(*) FROM app.normalized_invoice_lines l JOIN app.normalized_invoice_headers h ON h.organization_id=l.organization_id AND h.id=l.invoice_header_id JOIN app.document_normalizations n ON n.organization_id=h.organization_id AND n.id=h.normalization_id WHERE h.organization_id=p_org AND n.document_id=ANY(docs))>(p_caps->>'lines')::integer THEN RAISE EXCEPTION 'capacity' USING ERRCODE='54000'; END IF;
 IF p_case IS NULL THEN
  IF EXISTS(SELECT 1 FROM app.cases WHERE organization_id=p_org AND batch_id=p_batch) THEN RETURN jsonb_build_object('error','batch_analysis_started'); END IF;
  FOR h IN SELECT x.* FROM app.normalized_invoice_headers x JOIN app.document_normalizations n ON n.organization_id=x.organization_id AND n.id=x.normalization_id WHERE x.organization_id=p_org AND n.document_id=ANY(docs) ORDER BY x.source_record_id LOOP
   cid:=gen_random_uuid(); rid:=gen_random_uuid();
   INSERT INTO app.cases(id,organization_id,batch_id,source_record_id,business_pack_id,pack_version) VALUES(cid,p_org,p_batch,h.source_record_id,cfg->>'business_pack_id',cfg->>'pack_version');
   INSERT INTO app.case_revisions(id,organization_id,case_id,revision,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,classifications,changed_by)
   VALUES(rid,p_org,cid,1,h.invoice_number,h.supplier_id,h.supplier_name,h.remit_to_address,h.po_number,h.invoice_date,h.currency,h.tax,h.shipping,h.discount,h.invoice_total,h.classifications,app.context_uuid('xsyncrai.user_id'));
   INSERT INTO app.case_revision_link_sets VALUES(p_org,cid,rid,'current');
   FOR l IN SELECT * FROM app.normalized_invoice_lines WHERE organization_id=p_org AND invoice_header_id=h.id ORDER BY source_row_id LOOP
    lid:=gen_random_uuid();
    INSERT INTO app.case_lines(id,organization_id,case_id,source_row_id) VALUES(lid,p_org,cid,l.source_row_id);
    INSERT INTO app.case_line_revisions(id,organization_id,case_id,case_revision_id,line_id,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount,classifications)
    VALUES(gen_random_uuid(),p_org,cid,rid,lid,l.line_number,l.po_line_number,l.item_code,l.quantity,l.unit,l.unit_price,l.line_amount,l.classifications);
   END LOOP;
   FOR pr IN SELECT x.* FROM app.field_provenance x JOIN app.source_rows s ON s.organization_id=x.organization_id AND s.id=x.source_row_id WHERE x.organization_id=p_org AND s.source_record_id=h.source_record_id AND x.normalization_reference_id IS NOT NULL ORDER BY x.id LOOP
    original_provenance:=pr.id; pr.id:=gen_random_uuid(); pr.normalization_reference_id:=NULL; pr.case_revision_id:=rid; pr.created_at:=now_at;
    SELECT x.id INTO pr.line_revision_id FROM app.case_lines s JOIN app.case_line_revisions x ON x.organization_id=s.organization_id AND x.line_id=s.id WHERE s.organization_id=p_org AND s.case_id=cid AND s.source_row_id=pr.source_row_id AND x.case_revision_id=rid;
    INSERT INTO app.field_provenance SELECT pr.*;
    INSERT INTO app.provenance_inputs(id,organization_id,derived_id,input_id) VALUES(gen_random_uuid(),p_org,pr.id,original_provenance);
   END LOOP;
   INSERT INTO app.case_events(id,organization_id,case_id,event_type,actor_id,metadata) VALUES(gen_random_uuid(),p_org,cid,'case_created',app.context_uuid('xsyncrai.user_id'),jsonb_build_object('input_revision','1'));
  END LOOP;
 ELSE
  SELECT * INTO c FROM app.cases WHERE organization_id=p_org AND id=p_case;
  IF c.rejected_at IS NOT NULL THEN RETURN jsonb_build_object('error','case_not_editable'); END IF;
  IF c.version::text<>p_cmd->>'expected_case_version' THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
 END IF;
 -- All source versions are bounded to finalized included document membership.
 SELECT coalesce(jsonb_agg(v ORDER BY v->>'id'),'[]') INTO references_json FROM (
 SELECT to_jsonb(s) AS v FROM app.supplier_versions s JOIN app.source_records r ON r.organization_id=s.organization_id AND r.id=s.source_record_id WHERE s.organization_id=p_org AND r.document_id=ANY(docs)
 UNION ALL SELECT to_jsonb(s) FROM app.purchase_order_versions s JOIN app.source_records r ON r.organization_id=s.organization_id AND r.id=s.source_record_id WHERE s.organization_id=p_org AND r.document_id=ANY(docs)
 UNION ALL SELECT to_jsonb(s)||jsonb_build_object('ordered_quantity',s.ordered_quantity::text,'unit_price',s.unit_price::text) FROM app.purchase_order_line_versions s JOIN app.source_rows r ON r.organization_id=s.organization_id AND r.id=s.source_row_id JOIN app.source_records t ON t.organization_id=r.organization_id AND t.id=r.source_record_id WHERE s.organization_id=p_org AND t.document_id=ANY(docs)
 UNION ALL SELECT to_jsonb(s)||jsonb_build_object('received_quantity',s.received_quantity::text) FROM app.receipt_line_versions s JOIN app.source_rows r ON r.organization_id=s.organization_id AND r.id=s.source_row_id JOIN app.source_records t ON t.organization_id=r.organization_id AND t.id=r.source_record_id WHERE s.organization_id=p_org AND t.document_id=ANY(docs)
 UNION ALL SELECT to_jsonb(s) FROM app.email_versions s JOIN app.source_records r ON r.organization_id=s.organization_id AND r.id=s.source_record_id WHERE s.organization_id=p_org AND r.document_id=ANY(docs)
 ) vals;
 SELECT coalesce(jsonb_agg(to_jsonb(e) ORDER BY e.id),'[]') INTO links_json FROM app.evidence_links e JOIN app.cases t ON t.organization_id=e.organization_id AND t.id=e.case_id JOIN app.case_revisions r ON r.organization_id=t.organization_id AND r.case_id=t.id AND r.revision=t.input_revision JOIN app.case_revision_evidence_links m ON m.organization_id=e.organization_id AND m.revision_id=r.id AND m.link_id=e.id WHERE t.organization_id=p_org AND t.batch_id=p_batch;
 SELECT coalesce(jsonb_agg(jsonb_build_object('case_id',t.id,'source_record_id',t.source_record_id,'input_revision',t.input_revision::text,'revision_id',r.id,'rejected_at',t.rejected_at,'header',to_jsonb(r)||jsonb_build_object('tax',r.tax::text,'shipping',r.shipping::text,'discount',r.discount::text,'invoice_total',r.invoice_total::text),'lines',(SELECT coalesce(jsonb_agg(to_jsonb(x)||jsonb_build_object('quantity',x.quantity::text,'unit_price',x.unit_price::text,'line_amount',x.line_amount::text) ORDER BY x.line_id),'[]') FROM app.case_line_revisions x WHERE x.organization_id=p_org AND x.case_revision_id=r.id)) ORDER BY t.id),'[]') INTO registry_json FROM app.cases t JOIN app.case_revisions r ON r.organization_id=t.organization_id AND r.case_id=t.id AND r.revision=t.input_revision WHERE t.organization_id=p_org AND t.batch_id=p_batch;
 registry_json:=app.freeze_registry_rejections(p_org,registry_json);
 prov:='[]'::jsonb;
 composition:=jsonb_build_object('schema_version','application-analysis-v1','context_generation',b.context_generation::text,'registry',registry_json,'reference_records',references_json,'receipts',(SELECT coalesce(jsonb_agg(value ORDER BY value->>'id'),'[]') FROM jsonb_array_elements(references_json) WHERE value ? 'received_quantity'),'links',links_json,'findings',(SELECT coalesce(jsonb_agg(to_jsonb(f) ORDER BY f.id),'[]') FROM app.source_findings f JOIN app.source_rows r ON r.organization_id=f.organization_id AND r.id=f.source_row_id JOIN app.source_records t ON t.organization_id=r.organization_id AND t.id=r.source_record_id WHERE f.organization_id=p_org AND t.document_id=ANY(docs)),'completeness',jsonb_build_object('included_document_ids',docs,'evidence',(SELECT jsonb_agg(jsonb_build_object('document_id',d.id,'occurrence_id',d.occurrence_id,'content_hash',d.content_hash,'normalization_id',n.id,'adapter_version',n.adapter_version,'schema_version',n.schema_version,'validation_policy',v.policy_version) ORDER BY d.id) FROM app.documents d JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id WHERE d.organization_id=p_org AND d.id=ANY(docs))),'provenance',prov);
 IF composition::text ~ '(?i)"(password|token|secret|credentials|storage_key|private_path|fixture_id|family_id|split|generator_seed|expected_outcome|ground_truth|labels)"[[:space:]]*:' THEN RAISE EXCEPTION 'invalid runtime snapshot' USING ERRCODE='22023'; END IF;
 context_wire:=app.analysis_canonical(composition);
 IF octet_length(context_wire)>(p_caps->>'snapshot_bytes')::integer THEN RAISE EXCEPTION 'capacity' USING ERRCODE='54000'; END IF;
 context_fp:=encode(sha256(convert_to(context_wire,'UTF8')),'hex');
 SELECT id,composition INTO snap,old_comp FROM app.batch_snapshots WHERE organization_id=p_org AND batch_id=p_batch AND context_version=b.context_generation;
 IF snap IS NOT NULL AND old_comp-'provenance'=composition-'provenance' THEN composition:=old_comp; context_fp:=app.analysis_fingerprint(composition); END IF;
 IF snap IS NOT NULL AND old_comp<>composition THEN RAISE EXCEPTION 'context mismatch' USING ERRCODE='22023'; END IF;
 IF snap IS NULL THEN
  snap:=gen_random_uuid(); INSERT INTO app.batch_snapshots(id,organization_id,batch_id,context_version,schema_version,composition,content_fingerprint) VALUES(snap,p_org,p_batch,b.context_generation,'application-analysis-v1',composition,context_fp);
 END IF;
 INSERT INTO app.snapshot_analyses(id,organization_id,batch_id,snapshot_id,rule_set_id,execution_key,evaluator_version) VALUES(aid,p_org,p_batch,snap,(cfg->>'rule_set_id')::uuid,sid::text,cfg->>'evaluator_version');
 FOR c IN SELECT * FROM app.cases WHERE organization_id=p_org AND batch_id=p_batch AND (p_case IS NULL OR id=p_case) ORDER BY id LOOP
  SELECT * INTO rev FROM app.case_revisions WHERE organization_id=p_org AND case_id=c.id AND revision=c.input_revision;
  req:=gen_random_uuid();
  payload:=jsonb_build_object('schema_version','application-analysis-v1','request_id',req,'organization_id',p_org,'case_id',c.id,'batch_id',p_batch,'case_revision_id',rev.id,'input_revision',c.input_revision::text,'expected_case_version',(c.version+CASE WHEN p_case IS NULL THEN 0 ELSE 1 END)::text,'snapshot_id',snap,'snapshot_analysis_id',aid,'context_generation',b.context_generation::text,'configuration',cfg,'rule_definition',(SELECT definition FROM app.rule_sets WHERE organization_id=p_org AND id=(cfg->>'rule_set_id')::uuid),'case_input',(SELECT value FROM jsonb_array_elements(registry_json) WHERE value->>'case_id'=c.id::text),'context_fingerprint',context_fp);
  IF octet_length(app.analysis_canonical(payload))>(p_caps->>'request_bytes')::integer THEN RAISE EXCEPTION 'capacity' USING ERRCODE='54000'; END IF;
  INSERT INTO app.analysis_requests(id,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,idempotency_key,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version) VALUES(req,p_org,c.id,p_batch,rev.id,aid,sid::text,payload,app.analysis_fingerprint(payload),'application-analysis-v1',cfg->>'business_pack_id',cfg->>'pack_version',(payload->>'expected_case_version')::bigint);
  INSERT INTO app.csv_analysis_requests VALUES(req,p_org);
  INSERT INTO app.analysis_deliveries(id,organization_id,request_id) VALUES(gen_random_uuid(),p_org,req);
  UPDATE app.cases SET active_request_id=req,processing='queued',version=(payload->>'expected_case_version')::bigint,accepted_is_stale=accepted_is_stale OR (accepted_result_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM app.analysis_results z JOIN app.analysis_requests q ON q.organization_id=z.organization_id AND q.id=z.request_id JOIN app.snapshot_analyses a ON a.organization_id=q.organization_id AND a.id=q.snapshot_analysis_id WHERE z.organization_id=p_org AND z.id=c.accepted_result_id AND q.case_revision_id=rev.id AND a.snapshot_id=snap AND a.rule_set_id=(cfg->>'rule_set_id')::uuid)) WHERE organization_id=p_org AND id=c.id;
  INSERT INTO app.case_events(id,organization_id,case_id,event_type,actor_id,request_id,metadata) VALUES(gen_random_uuid(),p_org,c.id,'analysis_requested',app.context_uuid('xsyncrai.user_id'),req,jsonb_build_object('submission_id',sid,'context_generation',b.context_generation::text));
  ids:=array_append(ids,req);
 END LOOP;
 receipt:=jsonb_build_object('id',sid,'batch_id',p_batch,'case_id',p_case,'context_generation',b.context_generation::text,'created_at',now_at,'request_count',cardinality(ids),'requests_url','/api/v1/organizations/'||p_org::text||'/batches/'||p_batch::text||'/analysis-submissions/'||sid::text||'/requests');
 INSERT INTO app.analysis_submissions VALUES(sid,p_org,p_batch,p_case,scope_key,p_key,fp,receipt,app.context_uuid('xsyncrai.user_id'),now_at);
 INSERT INTO app.analysis_submission_requests SELECT p_org,sid,unnest(ids);
 UPDATE app.batches SET state='analyzing' WHERE organization_id=p_org AND id=p_batch;
 RETURN receipt;
EXCEPTION WHEN program_limit_exceeded THEN RETURN jsonb_build_object('error','analysis_capacity_exceeded');
END $$;
ALTER FUNCTION app.submit_owner_csv_analysis(uuid,uuid,uuid,text,jsonb,jsonb) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.submit_owner_csv_analysis(uuid,uuid,uuid,text,jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.submit_owner_csv_analysis(uuid,uuid,uuid,text,jsonb,jsonb) TO xs_app;


CREATE FUNCTION app.csv_sync_sources(p_request uuid,p_token uuid,p_generation bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; s app.batch_snapshots; docs jsonb; corrections jsonb; lines jsonb; env jsonb; shared jsonb; shared_fp text;
BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN NULL; END IF;
 IF NOT app.sync_authorized(p_request) THEN RAISE EXCEPTION 'evidence_unavailable' USING ERRCODE='22023'; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 SELECT b.* INTO s FROM app.snapshot_analyses a JOIN app.batch_snapshots b ON b.organization_id=a.organization_id AND b.id=a.snapshot_id WHERE a.organization_id=r.organization_id AND a.id=r.snapshot_analysis_id;
 IF jsonb_array_length(s.composition->'registry')>100 OR jsonb_array_length(s.composition->'completeness'->'included_document_ids')<>4 THEN RAISE EXCEPTION 'workflow_capacity_exceeded' USING ERRCODE='54000'; END IF;
 SELECT payload INTO env FROM app.sync_envelopes WHERE request_id=p_request;
 IF env IS NOT NULL THEN RETURN jsonb_build_object('large_csv',true,'envelope',env,'parent',(SELECT payload FROM app.csv_parent_envelopes WHERE organization_id=r.organization_id AND fingerprint::text=env->>'parent_fingerprint')); END IF;
 SELECT payload,fingerprint::text INTO shared,shared_fp FROM app.csv_parent_envelopes WHERE organization_id=r.organization_id AND EXISTS(SELECT 1 FROM jsonb_array_elements(payload->'requests') x WHERE x=r.input_payload) LIMIT 1;
 IF shared IS NOT NULL THEN RETURN jsonb_build_object('large_csv',true,'envelope',jsonb_build_object('transport_version','durable-csv-case-v1','parent_fingerprint',shared_fp,'request_id',p_request),'parent',shared); END IF;
 SELECT jsonb_agg(jsonb_build_object('document_id',d.id,'occurrence_id',d.occurrence_id,'content_hash',d.content_hash,'normalization_id',n.id,'profile',v.detected_profile,'storage_key',d.storage_key,'byte_count',d.byte_count,
 'source_records',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') FROM app.source_records x WHERE x.organization_id=r.organization_id AND x.document_id=d.id),
 'source_rows',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.record_number,x.id),'[]') FROM app.source_rows x JOIN app.source_records z ON z.organization_id=x.organization_id AND z.id=x.source_record_id WHERE x.organization_id=r.organization_id AND z.document_id=d.id),
 'normalization_references',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') FROM app.normalization_references x WHERE x.organization_id=r.organization_id AND x.normalization_id=n.id)) ORDER BY d.id) INTO docs
 FROM app.documents d JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 WHERE d.organization_id=r.organization_id AND d.id IN(SELECT value::uuid FROM jsonb_array_elements_text(s.composition->'completeness'->'included_document_ids'));
 SELECT coalesce(jsonb_agg(to_jsonb(cmd)||jsonb_build_object('operations',(SELECT jsonb_agg(to_jsonb(op) ORDER BY ordinal) FROM app.case_correction_operations op WHERE op.organization_id=cmd.organization_id AND op.command_id=cmd.id)) ORDER BY cmd.created_at,cmd.id),'[]') INTO corrections
 FROM app.case_correction_commands cmd JOIN app.case_revisions rev ON rev.organization_id=cmd.organization_id AND rev.id=cmd.revision_id
 JOIN jsonb_array_elements(s.composition->'registry') member ON member->>'case_id'=cmd.case_id::text
 WHERE cmd.organization_id=r.organization_id AND cmd.changed AND rev.revision<=(member->>'input_revision')::bigint;
 SELECT coalesce(jsonb_agg(jsonb_build_object('line_id',l.id::text,'source_row_id',l.source_row_id::text,'case_id',l.case_id::text) ORDER BY l.id),'[]') INTO lines
 FROM app.case_lines l JOIN jsonb_array_elements(s.composition->'registry') member ON member->>'case_id'=l.case_id::text
 WHERE l.organization_id=r.organization_id AND EXISTS(SELECT 1 FROM jsonb_array_elements(member->'lines') x WHERE x->>'line_id'=l.id::text);
 RETURN jsonb_build_object('large_csv',true,'requests',(
 SELECT jsonb_agg(coalesce(actual.input_payload,
   (r.input_payload-'request_id'-'case_id'-'case_revision_id'-'input_revision'-'expected_case_version'-'case_input')||jsonb_build_object(
    'request_id',substring(app.analysis_fingerprint(jsonb_build_array(s.id,member->>'case_id','comparison-only'))::text,1,32)::uuid,
    'case_id',member->'case_id','case_revision_id',member->'revision_id','input_revision',member->'input_revision',
    'expected_case_version',member->'input_revision','case_input',member)) ORDER BY member->>'case_id')
 FROM jsonb_array_elements(s.composition->'registry') member LEFT JOIN app.analysis_requests actual
 ON actual.organization_id=r.organization_id AND actual.snapshot_analysis_id=r.snapshot_analysis_id AND actual.case_id=(member->>'case_id')::uuid),
 'request',r.input_payload,'request_fingerprint',r.input_fingerprint,'context',s.composition,'documents',docs,'corrections',corrections,'line_sources',lines);
END $$;
CREATE FUNCTION app.csv_case_view(p_frame jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE parent jsonb; req jsonb;
BEGIN
 IF p_frame->>'transport_version' IS DISTINCT FROM 'durable-csv-case-v1' THEN RETURN p_frame; END IF;
 SELECT p.payload INTO parent FROM app.csv_parent_envelopes p JOIN app.csv_analysis_requests m ON m.organization_id=p.organization_id WHERE m.request_id=(p_frame->>'request_id')::uuid AND p.fingerprint::text=p_frame->>'parent_fingerprint';
 SELECT value INTO req FROM jsonb_array_elements(parent->'requests') WHERE value->>'request_id'=p_frame->>'request_id';
 IF parent IS NULL OR req IS NULL THEN RAISE EXCEPTION 'csv_parent_unavailable' USING ERRCODE='22023'; END IF;
 RETURN p_frame||jsonb_build_object('request',req,'request_fingerprint',app.analysis_fingerprint(req),'context',parent->'context','documents',parent->'documents','corrections',parent->'corrections','line_sources',parent->'line_sources');
END $$;
ALTER FUNCTION app.sync_sources(uuid,uuid,bigint) RENAME TO small_sync_sources;
CREATE FUNCTION app.sync_sources(p_request uuid,p_token uuid,p_generation bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$ BEGIN
 IF EXISTS(SELECT 1 FROM app.csv_analysis_requests WHERE request_id=p_request) THEN RETURN app.csv_sync_sources(p_request,p_token,p_generation); END IF;
 RETURN app.small_sync_sources(p_request,p_token,p_generation);
END $$;
ALTER FUNCTION app.sync_freeze(uuid,uuid,bigint,jsonb) RENAME TO small_sync_freeze;
CREATE FUNCTION app.sync_freeze(p_request uuid,p_token uuid,p_generation bigint,p_payload jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; parent jsonb; frame jsonb; source jsonb; prior jsonb;
BEGIN
 IF NOT EXISTS(SELECT 1 FROM app.csv_analysis_requests WHERE request_id=p_request) THEN RETURN app.small_sync_freeze(p_request,p_token,p_generation,p_payload); END IF;
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 IF NOT app.sync_authorized(p_request) THEN RAISE EXCEPTION 'evidence_unavailable' USING ERRCODE='22023'; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 frame:=p_payload->'envelope'; parent:=p_payload->'parent';
 SELECT payload INTO prior FROM app.sync_envelopes WHERE request_id=p_request;
 IF prior IS NOT NULL THEN
  IF prior IS DISTINCT FROM frame OR NOT EXISTS(SELECT 1 FROM app.csv_parent_envelopes WHERE organization_id=r.organization_id AND fingerprint::text=frame->>'parent_fingerprint' AND payload=parent) THEN RAISE EXCEPTION 'envelope_conflict' USING ERRCODE='23505'; END IF;
  RETURN true;
 END IF;
 IF frame->>'transport_version'='durable-csv-case-v1' AND frame->>'request_id'=p_request::text
 AND EXISTS(SELECT 1 FROM app.csv_parent_envelopes WHERE organization_id=r.organization_id AND fingerprint::text=frame->>'parent_fingerprint' AND payload=parent)
 AND EXISTS(SELECT 1 FROM jsonb_array_elements(parent->'requests') x WHERE x=r.input_payload) THEN
  INSERT INTO app.sync_envelopes VALUES(p_request,r.organization_id,frame,app.analysis_fingerprint(frame));
  RETURN true;
 END IF;
 source:=app.csv_sync_sources(p_request,p_token,p_generation);
 IF frame->>'transport_version' IS DISTINCT FROM 'durable-csv-case-v1' OR frame->>'request_id' IS DISTINCT FROM p_request::text OR frame->>'parent_fingerprint' IS DISTINCT FROM app.analysis_fingerprint(parent)::text OR parent->>'transport_version' IS DISTINCT FROM 'durable-csv-batch-v1'
 OR parent->>'organization_id' IS DISTINCT FROM r.organization_id::text OR parent->>'batch_id' IS DISTINCT FROM r.batch_id::text
 OR parent->'snapshot_id' IS DISTINCT FROM r.input_payload->'snapshot_id' OR parent->'context_generation' IS DISTINCT FROM r.input_payload->'context_generation'
 OR parent->'configuration' IS DISTINCT FROM r.input_payload->'configuration' OR parent->'requests' IS DISTINCT FROM source->'requests'
 OR parent->'context' IS DISTINCT FROM source->'context' OR parent->'corrections' IS DISTINCT FROM source->'corrections' OR parent->'line_sources' IS DISTINCT FROM source->'line_sources'
 OR (SELECT jsonb_agg(value-'content' ORDER BY value->>'document_id') FROM jsonb_array_elements(parent->'documents')) IS DISTINCT FROM (SELECT jsonb_agg(value-'storage_key'-'byte_count' ORDER BY value->>'document_id') FROM jsonb_array_elements(source->'documents'))
 OR octet_length(app.analysis_canonical(parent))>16777216 THEN RAISE EXCEPTION 'csv_envelope_mismatch' USING ERRCODE='22023'; END IF;
 INSERT INTO app.csv_parent_envelopes VALUES(r.organization_id,app.analysis_fingerprint(parent),parent) ON CONFLICT DO NOTHING;
 IF NOT EXISTS(SELECT 1 FROM app.csv_parent_envelopes WHERE organization_id=r.organization_id AND fingerprint=app.analysis_fingerprint(parent) AND payload=parent) THEN RAISE EXCEPTION 'csv_parent_conflict' USING ERRCODE='23505'; END IF;
 INSERT INTO app.sync_envelopes VALUES(p_request,r.organization_id,frame,app.analysis_fingerprint(frame));
 RETURN true;
END $$;

CREATE OR REPLACE FUNCTION app.csv_business_complete(p_payload jsonb,p_envelope jsonb) RETURNS boolean
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE member jsonb; ln jsonb; src jsonb; typ text; subject text; field text; frame_fp text;
 checks jsonb; lines jsonb; participation jsonb; cfg jsonb; n integer;
BEGIN
 frame_fp:=app.analysis_fingerprint(p_envelope);
 IF p_payload->>'parent_fingerprint' IS DISTINCT FROM p_envelope->>'parent_fingerprint' THEN RETURN false; END IF;
 p_envelope:=app.csv_case_view(p_envelope); cfg:=p_envelope->'request'->'configuration';
 IF p_payload->>'transport_version' IS DISTINCT FROM 'durable-csv-case-result-v1'
 OR p_payload->>'execution_kind' IS DISTINCT FROM 'csv-batch-business'
 OR p_payload->>'graph_version' IS DISTINCT FROM 'csv-batch-pipeline-v1'
 OR p_payload->>'mapping_version' IS DISTINCT FROM 'application-csv-source-v1'
 OR p_payload->'configuration' IS DISTINCT FROM cfg
 OR p_payload->'model_version' IS DISTINCT FROM cfg->'matching'->'model'
 OR p_payload->'prompt_version' IS DISTINCT FROM (CASE WHEN cfg->'matching'->>'mode'='deterministic' THEN 'null'::jsonb ELSE cfg->'matching'->'prompt_version' END)
 OR NOT coalesce((p_payload->>'provider_attempts')::integer BETWEEN 0 AND LEAST(24,(cfg->'matching'->'limits'->>'batch_requests')::integer),false)
 OR p_payload->'versions'->>'evaluator' IS DISTINCT FROM 'application-clearance-v1'
 OR jsonb_typeof(p_payload->'investigations') IS DISTINCT FROM 'array'
 OR jsonb_array_length(p_payload->'investigations')<>jsonb_array_length(p_envelope->'context'->'registry')
 OR jsonb_typeof(p_payload->'checks') IS DISTINCT FROM 'array' THEN RETURN false; END IF;
 FOREACH field IN ARRAY ARRAY['request_id','organization_id','batch_id','case_id','case_revision_id','input_revision','expected_case_version','snapshot_id','context_generation'] LOOP
  IF p_payload->field IS DISTINCT FROM p_envelope->'request'->field THEN RETURN false; END IF;
 END LOOP;
 IF p_payload->>'request_fingerprint' IS DISTINCT FROM p_envelope->>'request_fingerprint' OR p_payload->>'envelope_fingerprint' IS DISTINCT FROM frame_fp THEN RETURN false; END IF;
 n:=jsonb_array_length(p_payload->'checks');
 IF n=0 OR n>50000 OR (SELECT count(DISTINCT value->>'id') FROM jsonb_array_elements(p_payload->'checks'))<>n THEN RETURN false; END IF;
 SELECT jsonb_object_agg((value->>'scope')||':'||(value->>'subject')||':'||(value->>'check_type'),value) INTO checks FROM jsonb_array_elements(p_payload->'checks');
 IF (SELECT count(*) FROM jsonb_each(checks))<>n THEN RETURN false; END IF;
 SELECT coalesce(jsonb_object_agg((value->>'case_id')||':'||(value->>'line_id'),value),'{}') INTO lines FROM jsonb_array_elements(p_envelope->'line_sources');
 SELECT coalesce(jsonb_object_agg((c->>'check_type')||':'||(pt->>'case_id')||':'||(pt->>'line_id'),true),'{}') INTO participation
 FROM jsonb_array_elements(p_payload->'checks') c,jsonb_array_elements(c->'participants') pt
 WHERE c->>'execution_state'='completed' AND c->>'check_type' IN ('receipt_coverage','po_quantity_ceiling') AND pt->>'line_id' IS NOT NULL;
 FOR member IN SELECT value FROM jsonb_array_elements(p_envelope->'context'->'registry') LOOP
  FOREACH typ IN ARRAY ARRAY['record_structure','required_fields','currency_supported','supplier_identity','po_link','invoice_total_arithmetic','duplicate_detection'] LOOP
   IF checks->('invoice:'||(member->>'case_id')||':'||typ)->>'execution_state' IS DISTINCT FROM 'completed' THEN RETURN false; END IF;
  END LOOP;
  FOR ln IN SELECT value FROM jsonb_array_elements(member->'lines') LOOP
   src:=lines->((member->>'case_id')||':'||(ln->>'line_id'));
   IF src IS NULL THEN RETURN false; END IF;
   subject:=(member->>'case_id')||':records.'||(src->>'source_row_id');
   FOREACH typ IN ARRAY ARRAY['required_fields','line_arithmetic','po_line_link','unit_compatibility','unit_price_vs_po'] LOOP
    IF checks->('line:'||subject||':'||typ)->>'execution_state' IS DISTINCT FROM 'completed' THEN RETURN false; END IF;
   END LOOP;
   IF member->>'rejected_at' IS NULL THEN
    FOREACH typ IN ARRAY ARRAY['receipt_coverage','po_quantity_ceiling'] LOOP
     IF NOT participation ? (typ||':'||(member->>'case_id')||':'||(ln->>'line_id')) THEN RETURN false; END IF;
    END LOOP;
   END IF;
  END LOOP;
 END LOOP;
 RETURN true;
END $$;
ALTER FUNCTION app.business_complete(jsonb,jsonb) RENAME TO small_business_complete;
CREATE FUNCTION app.business_complete(p_payload jsonb,p_envelope jsonb) RETURNS boolean
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$ BEGIN
 IF p_envelope->>'transport_version'='durable-csv-case-v1' THEN RETURN app.csv_business_complete(p_payload,p_envelope); END IF;
 RETURN app.small_business_complete(p_payload,p_envelope);
END $$;
-- Preserve the current PDF/reviewer implementations; add only explicit CSV
-- branches and resolve private shared references where their readers need them.
DO $$ DECLARE definition text; BEGIN
 SELECT pg_get_functiondef('app.sync_import(uuid,uuid,bigint,jsonb)'::regprocedure) INTO definition;
 IF position('''durable-business-v4''' IN definition)=0 THEN RAISE EXCEPTION 'unexpected import version'; END IF;
 definition:=replace(definition,'''durable-business-v4'')','''durable-business-v4'',''durable-csv-case-result-v1'')');
 EXECUTE definition;
 SELECT pg_get_functiondef('app.business_promote(uuid,uuid,bigint,text)'::regprocedure) INTO definition;
 IF position('rule:=(r.input_payload' IN definition)=0 THEN RAISE EXCEPTION 'unexpected promotion version'; END IF;
 definition:=replace(definition,'rule:=(r.input_payload','envelope:=app.csv_case_view(envelope); rule:=(r.input_payload');
 definition:=replace(definition,'IF output->>''transport_version''=''durable-business-v3'' THEN','IF output->>''transport_version'' IN (''durable-business-v3'',''durable-csv-case-result-v1'') THEN');
 EXECUTE definition;
 SELECT pg_get_functiondef('app.business_observations(uuid,uuid,jsonb)'::regprocedure) INTO definition;
 definition:=replace(definition,'e.payload->''context''','app.csv_case_view(e.payload)->''context''');
 EXECUTE definition;
 SELECT pg_get_functiondef('app.business_claim()'::regprocedure) INTO definition;
 definition:=replace(definition,'''payload'',(SELECT payload FROM app.sync_results','''parent'',(SELECT p.payload FROM app.csv_parent_envelopes p JOIN app.sync_envelopes e ON e.organization_id=p.organization_id AND e.payload->>''parent_fingerprint''=p.fingerprint::text WHERE e.request_id=p.request_id),''payload'',(SELECT payload FROM app.sync_results');
 -- Use a differently named table alias: p is the existing promotion row variable.
 definition:=replace(definition,'SELECT p.payload FROM app.csv_parent_envelopes p JOIN app.sync_envelopes e ON e.organization_id=p.organization_id AND e.payload->>''parent_fingerprint''=p.fingerprint::text WHERE e.request_id=p.request_id','SELECT cp.payload FROM app.csv_parent_envelopes cp JOIN app.sync_envelopes e ON e.organization_id=cp.organization_id AND e.payload->>''parent_fingerprint''=cp.fingerprint::text WHERE e.request_id=p.request_id');
 EXECUTE definition;
 SELECT pg_get_functiondef('app.decision_basis(jsonb,jsonb,jsonb)'::regprocedure) INTO definition;
 definition:=replace(definition,'IMMUTABLE','STABLE SECURITY DEFINER');
 definition:=replace(definition,E'BEGIN\n',E'BEGIN\n p_envelope:=app.csv_case_view(p_envelope);\n');
 EXECUTE definition;
END $$;
DO $$ DECLARE fn regprocedure; BEGIN
 FOR fn IN SELECT oid::regprocedure FROM pg_proc WHERE pronamespace='app'::regnamespace AND proname IN ('csv_capability_heartbeat','csv_runtime_ready','csv_analysis_readiness','csv_sync_sources','csv_case_view','csv_business_complete','sync_sources','sync_freeze','business_complete') LOOP
  EXECUTE format('ALTER FUNCTION %s OWNER TO xs_gate',fn);
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC',fn);
 END LOOP;
END $$;
GRANT EXECUTE ON FUNCTION app.csv_capability_heartbeat(uuid,boolean),app.sync_sources(uuid,uuid,bigint),app.sync_freeze(uuid,uuid,bigint,jsonb) TO xs_sync;
GRANT EXECUTE ON FUNCTION app.csv_analysis_readiness(uuid,uuid,jsonb) TO xs_app;

-- CSV proof lookup is indexed once per publication. Retain every original
-- dependency while avoiding repeated full-array scans and shared-proof writes.
DO $migration$ DECLARE definition text; BEGIN
 SELECT pg_get_functiondef('app.business_observations(uuid,uuid,jsonb)'::regprocedure) INTO definition;
 IF position($old$  WITH RECURSIVE needed(key) AS (
   SELECT value FROM jsonb_array_elements_text(item->'provenance_ids')
   UNION SELECT parent.value FROM needed n,jsonb_array_elements(p_payload->'provenance') p,
       jsonb_array_elements_text(p->'parents') parent WHERE p->>'id'=n.key
  ) SELECT coalesce(jsonb_agg(p),'[]') INTO selected_nodes FROM jsonb_array_elements(p_payload->'provenance') p WHERE p->>'id' IN(SELECT key FROM needed);$old$ IN definition)=0 THEN RAISE EXCEPTION 'unexpected provenance publisher'; END IF;
 definition:=replace(definition,'selected_nodes jsonb;','selected_nodes jsonb; csv_nodes jsonb;');
 definition:=replace(definition,' rule:=(r.input_payload',
  $body$ IF p_payload->>'transport_version'='durable-csv-case-result-v1' THEN SELECT jsonb_object_agg(value->>'id',value) INTO csv_nodes FROM jsonb_array_elements(p_payload->'provenance'); END IF;
 rule:=(r.input_payload$body$);
 definition:=replace(definition,$old$  WITH RECURSIVE needed(key) AS (
   SELECT value FROM jsonb_array_elements_text(item->'provenance_ids')
   UNION SELECT parent.value FROM needed n,jsonb_array_elements(p_payload->'provenance') p,
       jsonb_array_elements_text(p->'parents') parent WHERE p->>'id'=n.key
  ) SELECT coalesce(jsonb_agg(p),'[]') INTO selected_nodes FROM jsonb_array_elements(p_payload->'provenance') p WHERE p->>'id' IN(SELECT key FROM needed);$old$,$new$  IF p_payload->>'transport_version'='durable-csv-case-result-v1' THEN
   -- Shared provenance is immutable and was checked at transport import. A
   -- sibling projection reuses it rather than recreating the complete proof.
   IF shared IS NOT NULL AND EXISTS(SELECT 1 FROM app.field_provenance WHERE organization_id=r.organization_id AND shared_check_id=shared) THEN CONTINUE; END IF;
   WITH RECURSIVE needed(key) AS (
    SELECT value FROM jsonb_array_elements_text(item->'provenance_ids')
    UNION SELECT parent.value FROM needed n,jsonb_array_elements_text(csv_nodes->n.key->'parents') parent
   ) SELECT coalesce(jsonb_agg(value),'[]') INTO selected_nodes FROM jsonb_each(csv_nodes) WHERE key IN(SELECT key FROM needed);
  ELSE
  WITH RECURSIVE needed(key) AS (
   SELECT value FROM jsonb_array_elements_text(item->'provenance_ids')
   UNION SELECT parent.value FROM needed n,jsonb_array_elements(p_payload->'provenance') p,
       jsonb_array_elements_text(p->'parents') parent WHERE p->>'id'=n.key
  ) SELECT coalesce(jsonb_agg(p),'[]') INTO selected_nodes FROM jsonb_array_elements(p_payload->'provenance') p WHERE p->>'id' IN(SELECT key FROM needed);
  END IF;$new$);
 EXECUTE definition;
END $migration$;
-- Every case projection carries the same globally verified checks. Compare
-- existing immutable content, then reuse its canonical fingerprint unchanged.
DO $migration$ DECLARE definition text; anchor text:=$anchor$  IF previous IS NOT NULL AND previous<>item THEN RAISE EXCEPTION 'shared_result_conflict' USING ERRCODE='23505'; END IF;$anchor$; BEGIN
 SELECT pg_get_functiondef('app.sync_import(uuid,uuid,bigint,jsonb)'::regprocedure) INTO definition;
 IF position(anchor IN definition)=0 THEN RAISE EXCEPTION 'unexpected shared import'; END IF;
 definition:=replace(definition,anchor,anchor||$body$
  IF p_payload->>'transport_version'='durable-csv-case-result-v1' AND previous IS NOT NULL THEN CONTINUE; END IF;$body$);
 EXECUTE definition;
END $migration$;
CREATE OR REPLACE FUNCTION app.business_schedule() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF NEW.payload->>'transport_version' IN ('durable-business-v2','durable-business-v3','durable-business-v4','durable-csv-case-result-v1') THEN
  INSERT INTO app.business_promotions(request_id,organization_id) VALUES(NEW.request_id,NEW.organization_id) ON CONFLICT DO NOTHING;
 END IF;
 RETURN NEW;
END $$;
CREATE FUNCTION app.csv_history_parent(p_org uuid,p_case uuid,p_run uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE parent jsonb;
BEGIN
 IF NOT app.member_access(p_org) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 SELECT p.payload INTO parent FROM app.analysis_requests r
 JOIN app.sync_envelopes e ON e.organization_id=r.organization_id AND e.request_id=r.id
 JOIN app.csv_parent_envelopes p ON p.organization_id=r.organization_id AND p.fingerprint::text=e.payload->>'parent_fingerprint'
 WHERE r.organization_id=p_org AND r.case_id=p_case AND r.id=p_run AND e.payload->>'transport_version'='durable-csv-case-v1';
 RETURN parent;
END $$;
ALTER FUNCTION app.csv_history_parent(uuid,uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.csv_history_parent(uuid,uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.csv_history_parent(uuid,uuid,uuid) TO xs_app;
-- Cache only immutable global result sections. The resulting fingerprint is
-- exactly the existing canonical JSON SHA-256, including each case's own header.
CREATE TABLE app.csv_result_sections(
 organization_id uuid NOT NULL,parent_fingerprint app.fingerprint NOT NULL,
 field_name text NOT NULL CHECK(field_name IN ('checks','provenance','explanations','notices','selected_ids','case_findings','blockers','investigations')),
 payload jsonb NOT NULL,canonical_value text NOT NULL CHECK(octet_length(canonical_value)<=33554432),
 PRIMARY KEY(organization_id,parent_fingerprint,field_name),
 FOREIGN KEY(organization_id,parent_fingerprint) REFERENCES app.csv_parent_envelopes(organization_id,fingerprint)
);
ALTER TABLE app.csv_result_sections ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.csv_result_sections FORCE ROW LEVEL SECURITY;
CREATE POLICY gate_access ON app.csv_result_sections TO xs_gate USING(true) WITH CHECK(true);
GRANT SELECT,INSERT ON app.csv_result_sections TO xs_gate;
CREATE TRIGGER immutable_csv BEFORE UPDATE OR DELETE ON app.csv_result_sections FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();
CREATE FUNCTION app.csv_result_fingerprint(p_org uuid,p_parent text,p_payload jsonb) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE field record; cached jsonb; encoded text; output text:='{'; separator text:='';
BEGIN
 IF p_payload->>'parent_fingerprint' IS DISTINCT FROM p_parent OR p_payload->>'organization_id' IS DISTINCT FROM p_org::text OR NOT EXISTS(SELECT 1 FROM app.csv_parent_envelopes WHERE organization_id=p_org AND fingerprint::text=p_parent) THEN RAISE EXCEPTION 'csv_parent_mismatch' USING ERRCODE='22023'; END IF;
 FOR field IN SELECT key,value FROM jsonb_each(p_payload) ORDER BY key COLLATE "C" LOOP
  IF field.key IN ('checks','provenance','explanations','notices','selected_ids','case_findings','blockers','investigations') THEN
   SELECT payload,canonical_value INTO cached,encoded FROM app.csv_result_sections WHERE organization_id=p_org AND parent_fingerprint::text=p_parent AND field_name=field.key;
   IF FOUND THEN
    IF cached IS DISTINCT FROM field.value THEN RAISE EXCEPTION 'csv_shared_section_conflict' USING ERRCODE='23505'; END IF;
   ELSE
    encoded:=app.analysis_canonical(field.value);
    INSERT INTO app.csv_result_sections VALUES(p_org,p_parent,field.key,field.value,encoded);
   END IF;
  ELSE encoded:=app.analysis_canonical(field.value);
  END IF;
  output:=output||separator||to_jsonb(field.key)::text||':'||encoded;
  separator:=',';
 END LOOP;
 output:=output||'}';
 IF octet_length(output)>33554432 THEN RAISE EXCEPTION 'csv_result_capacity' USING ERRCODE='54000'; END IF;
 RETURN encode(sha256(convert_to(output,'UTF8')),'hex');
END $$;
ALTER FUNCTION app.csv_result_fingerprint(uuid,text,jsonb) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.csv_result_fingerprint(uuid,text,jsonb) FROM PUBLIC;
DO $migration$ DECLARE definition text; BEGIN
 SELECT pg_get_functiondef('app.sync_import(uuid,uuid,bigint,jsonb)'::regprocedure) INTO definition;
 IF position('app.analysis_fingerprint(p_payload)' IN definition)=0 THEN RAISE EXCEPTION 'unexpected fingerprint publisher'; END IF;
 definition:=replace(definition,'app.analysis_fingerprint(p_payload)',
  $body$CASE WHEN p_payload->>'transport_version'='durable-csv-case-result-v1' THEN app.csv_result_fingerprint(r.organization_id,e.payload->>'parent_fingerprint',p_payload) ELSE app.analysis_fingerprint(p_payload) END$body$);
 EXECUTE definition;
END $migration$;

-- Bulk-insert verified CSV proof nodes/edges; retain the exact legacy publisher.
DO $migration$ DECLARE definition text; BEGIN
 SELECT pg_get_functiondef('app.business_observations(uuid,uuid,jsonb)'::regprocedure) INTO definition;
 IF position($old$  FOR node IN SELECT value FROM jsonb_array_elements(selected_nodes) LOOP
   pid:=app.business_uuid(scope_id,node->>'id');
   IF EXISTS(SELECT 1 FROM app.field_provenance WHERE id=pid) THEN CONTINUE; END IF;
   doc:=NULL; source:=NULL; loc:=NULL; kind:='derived';
   IF node->>'kind'='source' THEN
    loc:=node->'citation'->'location'; doc:=(node->'citation'->>'document_id')::uuid;
    IF EXISTS(SELECT 1 FROM app.source_rows WHERE organization_id=r.organization_id AND id=(node->'citation'->>'source_record_id')::uuid) THEN source:=(node->'citation'->>'source_record_id')::uuid; END IF;
    kind:=CASE WHEN loc->>'kind'='eml' THEN 'eml_'||(loc->>'part') ELSE loc->>'kind' END;
   END IF;
   INSERT INTO app.field_provenance(id,organization_id,document_id,source_row_id,check_result_id,shared_check_id,snapshot_id,rule_set_id,field_path,location_kind,record_number,column_name,page,header_name,char_start,char_end,text_raw,text_normalized,method)
   VALUES(pid,r.organization_id,doc,source,CASE WHEN shared IS NULL THEN ck ELSE NULL END,shared,snap,rule,item->>'check_type'||':'||(node->>'id'),kind,(loc->>'record')::integer,loc->>'column',(loc->>'page')::integer,loc->>'header_name',(loc->>'start')::integer,(loc->>'end')::integer,node->'citation'->>'text_raw',node->>'value',CASE WHEN node->>'kind' IN ('correction','confirmation') THEN node->>'kind' ELSE 'business_'||(node->>'kind') END);
  END LOOP;
  FOR node IN SELECT value FROM jsonb_array_elements(selected_nodes) LOOP
   FOR parent IN SELECT value FROM jsonb_array_elements_text(node->'parents') LOOP
    INSERT INTO app.provenance_inputs(id,organization_id,derived_id,input_id)
    VALUES(gen_random_uuid(),r.organization_id,app.business_uuid(scope_id,node->>'id'),app.business_uuid(scope_id,parent)) ON CONFLICT(organization_id,derived_id,input_id) DO NOTHING;
   END LOOP;
  END LOOP;
$old$ IN definition)=0 THEN RAISE EXCEPTION 'unexpected proof loops'; END IF;
 definition:=replace(definition,$old$  FOR node IN SELECT value FROM jsonb_array_elements(selected_nodes) LOOP
   pid:=app.business_uuid(scope_id,node->>'id');
   IF EXISTS(SELECT 1 FROM app.field_provenance WHERE id=pid) THEN CONTINUE; END IF;
   doc:=NULL; source:=NULL; loc:=NULL; kind:='derived';
   IF node->>'kind'='source' THEN
    loc:=node->'citation'->'location'; doc:=(node->'citation'->>'document_id')::uuid;
    IF EXISTS(SELECT 1 FROM app.source_rows WHERE organization_id=r.organization_id AND id=(node->'citation'->>'source_record_id')::uuid) THEN source:=(node->'citation'->>'source_record_id')::uuid; END IF;
    kind:=CASE WHEN loc->>'kind'='eml' THEN 'eml_'||(loc->>'part') ELSE loc->>'kind' END;
   END IF;
   INSERT INTO app.field_provenance(id,organization_id,document_id,source_row_id,check_result_id,shared_check_id,snapshot_id,rule_set_id,field_path,location_kind,record_number,column_name,page,header_name,char_start,char_end,text_raw,text_normalized,method)
   VALUES(pid,r.organization_id,doc,source,CASE WHEN shared IS NULL THEN ck ELSE NULL END,shared,snap,rule,item->>'check_type'||':'||(node->>'id'),kind,(loc->>'record')::integer,loc->>'column',(loc->>'page')::integer,loc->>'header_name',(loc->>'start')::integer,(loc->>'end')::integer,node->'citation'->>'text_raw',node->>'value',CASE WHEN node->>'kind' IN ('correction','confirmation') THEN node->>'kind' ELSE 'business_'||(node->>'kind') END);
  END LOOP;
  FOR node IN SELECT value FROM jsonb_array_elements(selected_nodes) LOOP
   FOR parent IN SELECT value FROM jsonb_array_elements_text(node->'parents') LOOP
    INSERT INTO app.provenance_inputs(id,organization_id,derived_id,input_id)
    VALUES(gen_random_uuid(),r.organization_id,app.business_uuid(scope_id,node->>'id'),app.business_uuid(scope_id,parent)) ON CONFLICT(organization_id,derived_id,input_id) DO NOTHING;
   END LOOP;
  END LOOP;
$old$,$new$  IF p_payload->>'transport_version'='durable-csv-case-result-v1' THEN
   INSERT INTO app.field_provenance(id,organization_id,document_id,source_row_id,check_result_id,shared_check_id,snapshot_id,rule_set_id,field_path,location_kind,record_number,column_name,page,header_name,char_start,char_end,text_raw,text_normalized,method)
   SELECT app.business_uuid(scope_id,n->>'id'),r.organization_id,
    CASE WHEN n->>'kind'='source' THEN (n->'citation'->>'document_id')::uuid END,
    sr.id,CASE WHEN shared IS NULL THEN ck ELSE NULL END,shared,snap,rule,item->>'check_type'||':'||(n->>'id'),
    CASE WHEN n->>'kind'='source' THEN n->'citation'->'location'->>'kind' ELSE 'derived' END,
    (n->'citation'->'location'->>'record')::integer,n->'citation'->'location'->>'column',
    (n->'citation'->'location'->>'page')::integer,n->'citation'->'location'->>'header_name',
    (n->'citation'->'location'->>'start')::integer,(n->'citation'->'location'->>'end')::integer,
    n->'citation'->>'text_raw',n->>'value',
    CASE WHEN n->>'kind' IN ('correction','confirmation') THEN n->>'kind' ELSE 'business_'||(n->>'kind') END
   FROM jsonb_array_elements(selected_nodes) n LEFT JOIN app.source_rows sr
    ON sr.organization_id=r.organization_id AND sr.id=(n->'citation'->>'source_record_id')::uuid
   ON CONFLICT(id) DO NOTHING;
   INSERT INTO app.provenance_inputs(id,organization_id,derived_id,input_id)
   SELECT gen_random_uuid(),r.organization_id,app.business_uuid(scope_id,n->>'id'),app.business_uuid(scope_id,edge.value)
   FROM jsonb_array_elements(selected_nodes) n CROSS JOIN LATERAL jsonb_array_elements_text(n->'parents') edge
   ON CONFLICT(organization_id,derived_id,input_id) DO NOTHING;
  ELSE
  FOR node IN SELECT value FROM jsonb_array_elements(selected_nodes) LOOP
   pid:=app.business_uuid(scope_id,node->>'id');
   IF EXISTS(SELECT 1 FROM app.field_provenance WHERE id=pid) THEN CONTINUE; END IF;
   doc:=NULL; source:=NULL; loc:=NULL; kind:='derived';
   IF node->>'kind'='source' THEN
    loc:=node->'citation'->'location'; doc:=(node->'citation'->>'document_id')::uuid;
    IF EXISTS(SELECT 1 FROM app.source_rows WHERE organization_id=r.organization_id AND id=(node->'citation'->>'source_record_id')::uuid) THEN source:=(node->'citation'->>'source_record_id')::uuid; END IF;
    kind:=CASE WHEN loc->>'kind'='eml' THEN 'eml_'||(loc->>'part') ELSE loc->>'kind' END;
   END IF;
   INSERT INTO app.field_provenance(id,organization_id,document_id,source_row_id,check_result_id,shared_check_id,snapshot_id,rule_set_id,field_path,location_kind,record_number,column_name,page,header_name,char_start,char_end,text_raw,text_normalized,method)
   VALUES(pid,r.organization_id,doc,source,CASE WHEN shared IS NULL THEN ck ELSE NULL END,shared,snap,rule,item->>'check_type'||':'||(node->>'id'),kind,(loc->>'record')::integer,loc->>'column',(loc->>'page')::integer,loc->>'header_name',(loc->>'start')::integer,(loc->>'end')::integer,node->'citation'->>'text_raw',node->>'value',CASE WHEN node->>'kind' IN ('correction','confirmation') THEN node->>'kind' ELSE 'business_'||(node->>'kind') END);
  END LOOP;
  FOR node IN SELECT value FROM jsonb_array_elements(selected_nodes) LOOP
   FOR parent IN SELECT value FROM jsonb_array_elements_text(node->'parents') LOOP
    INSERT INTO app.provenance_inputs(id,organization_id,derived_id,input_id)
    VALUES(gen_random_uuid(),r.organization_id,app.business_uuid(scope_id,node->>'id'),app.business_uuid(scope_id,parent)) ON CONFLICT(organization_id,derived_id,input_id) DO NOTHING;
   END LOOP;
  END LOOP;
  END IF;
$new$);
 definition:=replace(definition,'   INSERT INTO app.po_line_check_results',
  $body$   IF p_payload->>'transport_version'='durable-csv-case-result-v1' AND EXISTS(SELECT 1 FROM app.po_line_check_results WHERE organization_id=r.organization_id AND id=shared) THEN
    INSERT INTO app.business_shared_analyses VALUES(r.organization_id,r.snapshot_analysis_id,shared) ON CONFLICT DO NOTHING;
   ELSE
   INSERT INTO app.po_line_check_results$body$);
 definition:=replace(definition,E'  END IF;\n  IF applies THEN',E'   END IF;\n  END IF;\n  IF applies THEN');
 EXECUTE definition;
END $migration$;

-- Keep existing batches on their frozen transport, including subsequent reruns.
CREATE FUNCTION app.csv_batch_lane(p_org uuid,p_batch uuid) RETURNS text
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF NOT app.member_access(p_org) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 IF EXISTS(SELECT 1 FROM app.analysis_requests r LEFT JOIN app.csv_analysis_requests m ON m.organization_id=r.organization_id AND m.request_id=r.id WHERE r.organization_id=p_org AND r.batch_id=p_batch AND m.request_id IS NULL) THEN RETURN 'legacy'; END IF;
 IF EXISTS(SELECT 1 FROM app.analysis_requests r JOIN app.csv_analysis_requests m ON m.organization_id=r.organization_id AND m.request_id=r.id WHERE r.organization_id=p_org AND r.batch_id=p_batch) THEN RETURN 'csv'; END IF;
 RETURN NULL;
END $$;
ALTER FUNCTION app.csv_batch_lane(uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.csv_batch_lane(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.csv_batch_lane(uuid,uuid) TO xs_app;
DO $$ DECLARE definition text; BEGIN
 SELECT pg_get_functiondef('app.submit_owner_analysis(uuid,uuid,uuid,text,jsonb,jsonb)'::regprocedure) INTO definition;
 IF position('ready:=app.analysis_readiness(p_org,p_batch);' IN definition)=0 THEN RAISE EXCEPTION 'unexpected legacy admission'; END IF;
 definition:=replace(definition,'ready:=app.analysis_readiness(p_org,p_batch);',
  $body$IF app.csv_batch_lane(p_org,p_batch)='csv' THEN RETURN jsonb_build_object('error','dependency_unavailable'); END IF;
 ready:=app.analysis_readiness(p_org,p_batch);$body$);
 EXECUTE definition;
 SELECT pg_get_functiondef('app.submit_owner_csv_analysis(uuid,uuid,uuid,text,jsonb,jsonb)'::regprocedure) INTO definition;
 definition:=replace(definition,'ready:=app.csv_analysis_readiness(p_org,p_batch,p_caps);',
  $body$IF app.csv_batch_lane(p_org,p_batch)='legacy' THEN RETURN jsonb_build_object('error','dependency_unavailable'); END IF;
 ready:=app.csv_analysis_readiness(p_org,p_batch,p_caps);$body$);
 EXECUTE definition;
END $$;

-- CSV polling spans many leased observations; legacy progress keeps its bound.
ALTER TABLE app.stage_projections ADD COLUMN csv boolean NOT NULL DEFAULT false;
ALTER TABLE app.stage_projections DROP CONSTRAINT stage_projections_generation_check;
ALTER TABLE app.stage_projections ADD CONSTRAINT stage_projections_generation_check CHECK(generation BETWEEN 1 AND CASE WHEN csv THEN 1000000 ELSE 3 END);
CREATE FUNCTION app.guard_csv_progress_lane() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$ BEGIN
 IF NEW.csv IS DISTINCT FROM EXISTS(SELECT 1 FROM app.csv_analysis_requests WHERE organization_id=NEW.organization_id AND request_id=NEW.request_id) THEN RAISE EXCEPTION 'progress_lane_mismatch' USING ERRCODE='22023'; END IF;
 RETURN NEW;
END $$;
ALTER FUNCTION app.guard_csv_progress_lane() OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.guard_csv_progress_lane() FROM PUBLIC;
CREATE TRIGGER guard_csv_progress_lane BEFORE INSERT OR UPDATE ON app.stage_projections FOR EACH ROW EXECUTE FUNCTION app.guard_csv_progress_lane();
UPDATE app.stage_projections p SET csv=true WHERE EXISTS(SELECT 1 FROM app.csv_analysis_requests m WHERE m.organization_id=p.organization_id AND m.request_id=p.request_id);
DO $$ DECLARE definition text; BEGIN
 SELECT pg_get_functiondef('app.sync_progress(uuid,uuid,bigint,jsonb)'::regprocedure) INTO definition;
 IF position('INSERT INTO app.stage_projections(organization_id,request_id,workflow_job_id,generation,sequence,payload,last_progress_at)' IN definition)=0 THEN RAISE EXCEPTION 'unexpected progress writer'; END IF;
 definition:=replace(definition,'INSERT INTO app.stage_projections(organization_id,request_id,workflow_job_id,generation,sequence,payload,last_progress_at)',
  $body$IF EXISTS(SELECT 1 FROM app.csv_analysis_requests WHERE organization_id=j.organization_id AND request_id=p_request) AND (p_payload->>'attempt_generation')::bigint IS DISTINCT FROM p_generation THEN RAISE EXCEPTION 'progress_generation_mismatch' USING ERRCODE='22023'; END IF;
 INSERT INTO app.stage_projections(organization_id,request_id,workflow_job_id,generation,sequence,payload,last_progress_at,csv)$body$);
 definition:=replace(definition,$old$(p_payload->>'last_progress_at')::timestamptz)$old$,$new$(p_payload->>'last_progress_at')::timestamptz,EXISTS(SELECT 1 FROM app.csv_analysis_requests WHERE organization_id=j.organization_id AND request_id=p_request))$new$);
 EXECUTE definition;
 SELECT pg_get_functiondef('app.sync_claim()'::regprocedure) INTO definition;
 IF position($old$clock_timestamp()+interval '30 minutes'$old$ IN definition)=0 THEN RAISE EXCEPTION 'unexpected observation deadline'; END IF;
 definition:=replace(definition,$old$clock_timestamp()+interval '30 minutes'$old$,$body$clock_timestamp()+CASE WHEN EXISTS(SELECT 1 FROM app.csv_analysis_requests WHERE request_id=j.request_id AND organization_id=j.organization_id) THEN interval '60 minutes' ELSE interval '30 minutes' END$body$);
 EXECUTE definition;
END $$;

-- Completed immutable publication is a reusable completeness proof. Mutable
-- case currentness and reviewer decisions remain evaluated by their callers.
DO $$ DECLARE definition text; BEGIN
 SELECT pg_get_functiondef('app.csv_business_complete(jsonb,jsonb)'::regprocedure) INTO definition;
 IF position('frame_fp:=app.analysis_fingerprint(p_envelope);' IN definition)=0 THEN RAISE EXCEPTION 'unexpected CSV completeness reader'; END IF;
 definition:=replace(definition,'frame_fp:=app.analysis_fingerprint(p_envelope);',
 $body$IF p_payload->>'transport_version'='durable-csv-case-result-v1' AND p_envelope->>'transport_version'='durable-csv-case-v1' AND EXISTS(
  SELECT 1 FROM app.analysis_results a
  JOIN app.business_promotions p ON p.organization_id=a.organization_id AND p.request_id=a.request_id AND p.result_id=a.id AND p.state IN ('accepted','historical')
  JOIN app.sync_results s ON s.organization_id=a.organization_id AND s.request_id=a.request_id AND s.fingerprint=a.result_fingerprint
  JOIN app.sync_envelopes e ON e.organization_id=a.organization_id AND e.request_id=a.request_id
  WHERE a.organization_id=(p_payload->>'organization_id')::uuid AND a.request_id=(p_payload->>'request_id')::uuid AND a.payload=p_payload AND e.payload=p_envelope
 ) THEN RETURN true; END IF;
 frame_fp:=app.analysis_fingerprint(p_envelope);$body$);
 EXECUTE definition;
END $$;

-- CSV is a supported transport for currentness, never an unknown legacy tag.
-- The persisted graph scalar avoids repeatedly detoasting each global payload.
DO $$ DECLARE definition text; BEGIN
 SELECT pg_get_functiondef('app.business_current(uuid,uuid)'::regprocedure) INTO definition;
 IF position($old$IF a.payload->>'transport_version' NOT IN ('durable-business-v2','durable-business-v3','durable-business-v4') THEN RETURN true; END IF;$old$ IN definition)=0 THEN RAISE EXCEPTION 'unexpected currentness guard'; END IF;
 definition:=replace(definition,$old$IF a.payload->>'transport_version' NOT IN ('durable-business-v2','durable-business-v3','durable-business-v4') THEN RETURN true; END IF;$old$,
 $new$IF a.graph_version IS DISTINCT FROM 'csv-batch-pipeline-v1' THEN
  IF a.payload->>'transport_version' NOT IN ('durable-business-v2','durable-business-v3','durable-business-v4') THEN RETURN true; END IF;
 END IF;$new$);
 EXECUTE definition;
END $$;
