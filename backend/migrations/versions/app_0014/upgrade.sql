CREATE TABLE app.owner_batch_origins (
 organization_id uuid NOT NULL, batch_id uuid NOT NULL, actor_id uuid NOT NULL REFERENCES app.users(id),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(organization_id,batch_id),
 FOREIGN KEY(organization_id,batch_id) REFERENCES app.batches(organization_id,id)
);
CREATE TABLE app.owner_occurrence_origins (
 organization_id uuid NOT NULL, batch_id uuid NOT NULL, occurrence_id uuid NOT NULL,
 operation_id uuid NOT NULL, actor_id uuid NOT NULL REFERENCES app.users(id),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(organization_id,occurrence_id),
 FOREIGN KEY(organization_id,batch_id) REFERENCES app.owner_batch_origins(organization_id,batch_id),
 FOREIGN KEY(organization_id,batch_id,occurrence_id) REFERENCES app.ingestion_occurrences(organization_id,batch_id,id),
 FOREIGN KEY(organization_id,operation_id) REFERENCES app.intake_operations(organization_id,id)
);
CREATE TABLE app.analysis_configurations (
 organization_id uuid NOT NULL, rule_set_id uuid NOT NULL,
 schema_version text NOT NULL CHECK(schema_version='application-analysis-v1'),
 evaluator_version text NOT NULL CHECK(evaluator_version='fixture-v0.1-zero-v1'),
 definition_fingerprint app.fingerprint NOT NULL,
 PRIMARY KEY(organization_id,rule_set_id),
 FOREIGN KEY(organization_id,rule_set_id) REFERENCES app.rule_sets(organization_id,id)
);
CREATE TABLE app.analysis_selections (
 organization_id uuid PRIMARY KEY REFERENCES app.organizations(id), rule_set_id uuid NOT NULL,
 FOREIGN KEY(organization_id,rule_set_id) REFERENCES app.analysis_configurations(organization_id,rule_set_id)
);
CREATE TABLE app.analysis_submissions (
 id uuid PRIMARY KEY, organization_id uuid NOT NULL, batch_id uuid NOT NULL, case_id uuid,
 scope text NOT NULL, idempotency_key text NOT NULL CHECK(length(idempotency_key) BETWEEN 1 AND 256),
 command_fingerprint app.fingerprint NOT NULL, receipt jsonb NOT NULL,
 actor_id uuid NOT NULL REFERENCES app.users(id), created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(organization_id,id), UNIQUE(organization_id,scope,idempotency_key),
 CHECK(scope=CASE WHEN case_id IS NULL THEN 'batch:'||batch_id::text ELSE 'case:'||case_id::text END),
 FOREIGN KEY(organization_id,batch_id) REFERENCES app.batches(organization_id,id),
 FOREIGN KEY(organization_id,batch_id,case_id) REFERENCES app.cases(organization_id,batch_id,id)
);
CREATE UNIQUE INDEX analysis_one_initial_start ON app.analysis_submissions(organization_id,batch_id) WHERE case_id IS NULL;
CREATE TABLE app.analysis_submission_requests (
 organization_id uuid NOT NULL, submission_id uuid NOT NULL, request_id uuid NOT NULL,
 PRIMARY KEY(organization_id,submission_id,request_id), UNIQUE(organization_id,request_id),
 FOREIGN KEY(organization_id,submission_id) REFERENCES app.analysis_submissions(organization_id,id),
 FOREIGN KEY(organization_id,request_id) REFERENCES app.analysis_requests(organization_id,id)
);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['owner_batch_origins','owner_occurrence_origins','analysis_configurations','analysis_selections','analysis_submissions','analysis_submission_requests'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY owner_read ON app.%I FOR SELECT TO xs_app USING(app.member_access(organization_id))',t);
  EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING(true) WITH CHECK(true)',t);
  EXECUTE format('GRANT SELECT ON app.%I TO xs_app',t);
  EXECUTE format('GRANT SELECT,INSERT ON app.%I TO xs_gate',t);
  IF t<>'analysis_selections' THEN
   EXECUTE format('CREATE TRIGGER immutable_analysis BEFORE UPDATE OR DELETE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite()',t);
  END IF;
 END LOOP;
END $$;
GRANT UPDATE ON app.analysis_selections TO xs_gate;

-- Only the application owner-upload capability can attest origin. xs_client
-- has no EXECUTE and direct attestation writes are unavailable to xs_app.
CREATE FUNCTION app.attest_owner_origin(p_org uuid,p_batch uuid,p_occ uuid DEFAULT NULL) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE op app.intake_operations;
BEGIN
 IF NOT app.member_access(p_org,true) OR NOT EXISTS(SELECT 1 FROM app.memberships WHERE organization_id=p_org AND user_id=app.context_uuid('xsyncrai.user_id') AND role='owner' AND revoked_at IS NULL) THEN RETURN; END IF;
 IF p_occ IS NULL THEN
  IF NOT EXISTS(SELECT 1 FROM app.batches WHERE organization_id=p_org AND id=p_batch AND created_by=app.context_uuid('xsyncrai.user_id')) THEN RETURN; END IF;
  INSERT INTO app.owner_batch_origins VALUES(p_org,p_batch,app.context_uuid('xsyncrai.user_id'),clock_timestamp()) ON CONFLICT DO NOTHING;
  RETURN;
 END IF;
 SELECT * INTO op FROM app.intake_operations WHERE organization_id=p_org AND batch_id=p_batch AND occurrence_id=p_occ AND state='admitted' AND intake_scope='owner-batch:'||p_batch::text;
 IF NOT FOUND OR NOT EXISTS(SELECT 1 FROM app.owner_batch_origins WHERE organization_id=p_org AND batch_id=p_batch) THEN RETURN; END IF;
 IF NOT EXISTS(SELECT 1 FROM app.ingestion_occurrences WHERE organization_id=p_org AND id=p_occ AND batch_id=p_batch AND request_id IS NULL AND intake_scope=op.intake_scope AND idempotency_key=op.idempotency_key AND payload_fingerprint=op.payload_fingerprint) THEN RETURN; END IF;
 IF NOT EXISTS(SELECT 1 FROM app.intake_attempts WHERE organization_id=p_org AND operation_id=op.id AND kind='initial' AND state='admitted' AND cleanup_state='retained') THEN RETURN; END IF;
 IF NOT EXISTS(SELECT 1 FROM app.intake_event_context x JOIN app.audit_events e ON e.organization_id=x.organization_id AND e.id=x.event_id WHERE x.organization_id=p_org AND x.batch_id=p_batch AND x.occurrence_id=p_occ AND x.context_quality='current' AND e.event_type='intake_admitted' AND e.actor_kind='owner' AND e.user_id=app.context_uuid('xsyncrai.user_id')) THEN RETURN; END IF;
 INSERT INTO app.owner_occurrence_origins VALUES(p_org,p_batch,p_occ,op.id,app.context_uuid('xsyncrai.user_id'),clock_timestamp()) ON CONFLICT DO NOTHING;
END $$;
ALTER FUNCTION app.attest_owner_origin(uuid,uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.attest_owner_origin(uuid,uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.attest_owner_origin(uuid,uuid,uuid) TO xs_app;

-- Origin anchors cannot be relinked after admission. Transfer state remains mutable.
CREATE FUNCTION app.guard_intake_origin() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,app AS $$
BEGIN
 IF (NEW.organization_id,NEW.batch_id,NEW.intake_scope,NEW.idempotency_key) IS DISTINCT FROM (OLD.organization_id,OLD.batch_id,OLD.intake_scope,OLD.idempotency_key) OR
 (OLD.state='admitted' AND (NEW.occurrence_id,NEW.payload,NEW.payload_fingerprint,NEW.state) IS DISTINCT FROM (OLD.occurrence_id,OLD.payload,OLD.payload_fingerprint,OLD.state)) THEN
  RAISE EXCEPTION 'immutable admission origin' USING ERRCODE='55000';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER protect_intake_origin BEFORE UPDATE ON app.intake_operations FOR EACH ROW EXECUTE FUNCTION app.guard_intake_origin();

CREATE FUNCTION app.guard_document_origin() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,app AS $$
BEGIN
 IF (NEW.organization_id,NEW.occurrence_id,NEW.submitted_ordinal) IS DISTINCT FROM (OLD.organization_id,OLD.occurrence_id,OLD.submitted_ordinal) THEN RAISE EXCEPTION 'immutable document origin' USING ERRCODE='55000'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER protect_document_origin BEFORE UPDATE ON app.documents FOR EACH ROW EXECUTE FUNCTION app.guard_document_origin();

-- Explicit upgrade adopts only demonstrable owner-created/admitted lineage.
INSERT INTO app.owner_batch_origins
 SELECT b.organization_id,b.id,b.created_by,b.created_at FROM app.batches b
 WHERE EXISTS(SELECT 1 FROM app.memberships m WHERE m.organization_id=b.organization_id AND m.user_id=b.created_by AND m.role='owner' AND m.revoked_at IS NULL)
 AND EXISTS(SELECT 1 FROM app.intake_operations o JOIN app.intake_event_context x ON x.organization_id=o.organization_id AND x.occurrence_id=o.occurrence_id JOIN app.audit_events e ON e.organization_id=x.organization_id AND e.id=x.event_id WHERE o.organization_id=b.organization_id AND o.batch_id=b.id AND o.state='admitted' AND x.context_quality='current' AND e.user_id=b.created_by AND e.event_type='intake_admitted' AND e.actor_kind='owner');
INSERT INTO app.owner_occurrence_origins
 SELECT o.organization_id,o.batch_id,o.occurrence_id,o.id,e.user_id,e.created_at
 FROM app.intake_operations o JOIN app.owner_batch_origins b ON b.organization_id=o.organization_id AND b.batch_id=o.batch_id
 JOIN app.ingestion_occurrences i ON i.organization_id=o.organization_id AND i.id=o.occurrence_id AND i.batch_id=o.batch_id AND i.request_id IS NULL AND i.intake_scope=o.intake_scope AND i.idempotency_key=o.idempotency_key AND i.payload_fingerprint=o.payload_fingerprint
 JOIN app.intake_event_context x ON x.organization_id=o.organization_id AND x.occurrence_id=o.occurrence_id AND x.batch_id=o.batch_id AND x.context_quality='current'
 JOIN app.audit_events e ON e.organization_id=x.organization_id AND e.id=x.event_id AND e.user_id=b.actor_id AND e.event_type='intake_admitted' AND e.actor_kind='owner'
 WHERE o.state='admitted' AND o.intake_scope='owner-batch:'||o.batch_id::text
 AND EXISTS(SELECT 1 FROM app.intake_attempts a WHERE a.organization_id=o.organization_id AND a.operation_id=o.id AND a.kind='initial' AND a.state='admitted' AND a.cleanup_state='retained')
 ON CONFLICT DO NOTHING;

CREATE FUNCTION app.analysis_evidence_ready(p_org uuid,p_batch uuid,p_docs uuid[]) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE d uuid;
BEGIN
 IF NOT app.member_access(p_org) THEN RETURN false; END IF;
 PERFORM id FROM app.organizations WHERE id=p_org AND validation_enabled FOR SHARE;
 IF NOT FOUND THEN RETURN false; END IF;
 FOR d IN SELECT DISTINCT x FROM unnest(p_docs) x ORDER BY x LOOP
  PERFORM document_id FROM app.document_validations WHERE organization_id=p_org AND document_id=d FOR SHARE;
  PERFORM id FROM app.document_normalizations WHERE organization_id=p_org AND document_id=d FOR SHARE;
  PERFORM id FROM app.documents WHERE organization_id=p_org AND id=d FOR SHARE;
  IF NOT EXISTS(SELECT 1 FROM app.documents doc
    JOIN app.document_validations v ON v.organization_id=doc.organization_id AND v.document_id=doc.id
    JOIN app.document_normalizations n ON n.organization_id=doc.organization_id AND n.document_id=doc.id
    JOIN app.batch_finalization_documents f ON f.organization_id=doc.organization_id AND f.document_id=doc.id
    JOIN app.intake_operations o ON o.organization_id=doc.organization_id AND o.occurrence_id=doc.occurrence_id
    WHERE doc.organization_id=p_org AND doc.id=d AND f.batch_id=p_batch AND f.disposition='included' AND doc.state='finalized'
     AND o.state='admitted' AND v.state='succeeded' AND v.validated_hash=doc.content_hash AND v.policy_version='evidence-v1'
     AND n.state='succeeded' AND n.validated_hash=doc.content_hash AND n.policy_version=v.policy_version)
  THEN RETURN false; END IF;
 END LOOP;
 RETURN true;
END $$;
ALTER FUNCTION app.analysis_evidence_ready(uuid,uuid,uuid[]) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.analysis_evidence_ready(uuid,uuid,uuid[]) FROM PUBLIC;

CREATE FUNCTION app.analysis_readiness(p_org uuid,p_batch uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE b app.batches; cfg jsonb; reasons jsonb:='[]'; sub jsonb; docs uuid[]; n integer; eligible boolean;
BEGIN
 IF NOT app.member_access(p_org) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 SELECT * INTO b FROM app.batches WHERE organization_id=p_org AND id=p_batch;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 SELECT jsonb_build_object('business_pack_id',r.business_pack_id,'pack_version',r.pack_version,'rule_set_id',r.id,'schema_version',a.schema_version,'evaluator_version',a.evaluator_version,'definition_fingerprint',a.definition_fingerprint)
 INTO cfg FROM app.analysis_selections s JOIN app.analysis_configurations a USING(organization_id,rule_set_id) JOIN app.rule_sets r ON r.organization_id=s.organization_id AND r.id=s.rule_set_id WHERE s.organization_id=p_org;
 SELECT receipt INTO sub FROM app.analysis_submissions WHERE organization_id=p_org AND batch_id=p_batch AND case_id IS NULL;
 SELECT coalesce(array_agg(document_id ORDER BY document_id),'{}') INTO docs FROM app.batch_finalization_documents WHERE organization_id=p_org AND batch_id=p_batch AND disposition='included';
 IF cfg IS NULL THEN reasons:=reasons||'"analysis_configuration_unavailable"'; END IF;
 IF cardinality(docs)=0 THEN reasons:=reasons||'"intake_not_finalized"'; END IF;
 IF NOT EXISTS(SELECT 1 FROM app.owner_batch_origins WHERE organization_id=p_org AND batch_id=p_batch) OR EXISTS(
 SELECT 1 FROM app.documents d JOIN app.ingestion_occurrences i ON i.organization_id=d.organization_id AND i.id=d.occurrence_id
 WHERE d.organization_id=p_org AND d.id=ANY(docs) AND (i.request_id IS NOT NULL OR NOT EXISTS(SELECT 1 FROM app.owner_occurrence_origins o JOIN app.intake_operations z ON z.organization_id=o.organization_id AND z.id=o.operation_id WHERE o.organization_id=p_org AND o.batch_id=p_batch AND o.occurrence_id=i.id AND z.state='admitted' AND z.occurrence_id=i.id AND z.payload->'files'->d.submitted_ordinal->>'content_hash'=d.content_hash AND (z.payload->'files'->d.submitted_ordinal->>'byte_count')::bigint=d.byte_count AND z.payload->'files'->d.submitted_ordinal->>'filename'=d.filename))) THEN reasons:=reasons||'"unsupported_origin"'; END IF;
 IF cardinality(docs)>0 AND NOT app.analysis_evidence_ready(p_org,p_batch,docs) THEN reasons:=reasons||'"evidence_not_ready"'; END IF;
 IF EXISTS(SELECT 1 FROM app.documents d LEFT JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id WHERE d.organization_id=p_org AND d.id=ANY(docs) AND (n.state IS DISTINCT FROM 'succeeded' OR n.adapter_version IS DISTINCT FROM 'structured-v1' OR n.schema_version IS DISTINCT FROM 'fixture-v0.1')) THEN reasons:=reasons||'"interpretation_not_ready"'; END IF;
 IF EXISTS(SELECT 1 FROM app.normalization_unmapped_rows u JOIN app.document_normalizations n ON n.organization_id=u.organization_id AND n.id=u.normalization_id WHERE n.organization_id=p_org AND n.document_id=ANY(docs)) THEN reasons:=reasons||'"unmapped_source_rows"'; END IF;
 SELECT count(*) INTO n FROM app.normalized_invoice_headers h JOIN app.document_normalizations v ON v.organization_id=h.organization_id AND v.id=h.normalization_id WHERE h.organization_id=p_org AND v.document_id=ANY(docs);
 IF n=0 THEN reasons:=reasons||'"no_supported_invoices"'; END IF;
 SELECT EXISTS(SELECT 1 FROM app.memberships WHERE organization_id=p_org AND user_id=app.context_uuid('xsyncrai.user_id') AND role='owner' AND revoked_at IS NULL) INTO eligible;
 RETURN jsonb_build_object('allowed',eligible AND jsonb_array_length(reasons)=0 AND sub IS NULL,'owner_eligible',eligible,'reason_codes',reasons,'invoice_count',n,'expected_context_generation',b.context_generation::text,'configuration',cfg,'submission',sub);
END $$;
ALTER FUNCTION app.analysis_readiness(uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.analysis_readiness(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.analysis_readiness(uuid,uuid) TO xs_app;

CREATE FUNCTION app.analysis_canonical(v jsonb) RETURNS text LANGUAGE sql IMMUTABLE SET search_path=pg_catalog,app AS $$
 SELECT CASE jsonb_typeof(v)
 WHEN 'object' THEN '{'||coalesce((SELECT string_agg(to_jsonb(key)::text||':'||app.analysis_canonical(value),',' ORDER BY key COLLATE "C") FROM jsonb_each(v)),'')||'}'
 WHEN 'array' THEN '['||coalesce((SELECT string_agg(app.analysis_canonical(value),',' ORDER BY ord) FROM jsonb_array_elements(v) WITH ORDINALITY x(value,ord)),'')||']'
 ELSE v::text END
$$;
CREATE FUNCTION app.analysis_fingerprint(v jsonb) RETURNS text LANGUAGE sql IMMUTABLE SET search_path=pg_catalog,app AS $$ SELECT encode(sha256(convert_to(app.analysis_canonical(v),'UTF8')),'hex') $$;
ALTER FUNCTION app.analysis_canonical(jsonb) OWNER TO xs_gate;
ALTER FUNCTION app.analysis_fingerprint(jsonb) OWNER TO xs_gate;

GRANT INSERT ON app.cases,app.case_lines,app.case_revisions,app.case_line_revisions,app.batch_snapshots,app.snapshot_analyses,app.analysis_requests,app.analysis_deliveries,app.case_events,app.provenance_inputs TO xs_gate;

CREATE FUNCTION app.submit_owner_analysis(p_org uuid,p_batch uuid,p_case uuid,p_key text,p_cmd jsonb,p_caps jsonb) RETURNS jsonb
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
 ready:=app.analysis_readiness(p_org,p_batch); cfg:=ready->'configuration';
 IF cfg='null'::jsonb OR cfg IS NULL THEN RETURN jsonb_build_object('error','dependency_unavailable'); END IF;
 rawcfg:=p_cmd-'expected_context_generation'-'expected_case_version';
 IF rawcfg<>cfg OR p_cmd->>'expected_context_generation'<>b.context_generation::text THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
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
 SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') INTO prov FROM app.field_provenance x WHERE x.organization_id=p_org AND (x.document_id=ANY(docs) OR x.case_revision_id IN(SELECT r.id FROM app.case_revisions r JOIN app.cases t ON t.organization_id=r.organization_id AND t.id=r.case_id WHERE t.organization_id=p_org AND t.batch_id=p_batch AND r.revision=t.input_revision));
 composition:=jsonb_build_object('schema_version','application-analysis-v1','context_generation',b.context_generation::text,'registry',registry_json,'reference_records',references_json,'receipts',(SELECT coalesce(jsonb_agg(value ORDER BY value->>'id'),'[]') FROM jsonb_array_elements(references_json) WHERE value ? 'received_quantity'),'links',links_json,'findings',(SELECT coalesce(jsonb_agg(to_jsonb(f) ORDER BY f.id),'[]') FROM app.source_findings f JOIN app.source_rows r ON r.organization_id=f.organization_id AND r.id=f.source_row_id JOIN app.source_records t ON t.organization_id=r.organization_id AND t.id=r.source_record_id WHERE f.organization_id=p_org AND t.document_id=ANY(docs)),'completeness',jsonb_build_object('included_document_ids',docs,'evidence',(SELECT jsonb_agg(jsonb_build_object('document_id',d.id,'occurrence_id',d.occurrence_id,'content_hash',d.content_hash,'normalization_id',n.id,'adapter_version',n.adapter_version,'schema_version',n.schema_version,'validation_policy',v.policy_version) ORDER BY d.id) FROM app.documents d JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id WHERE d.organization_id=p_org AND d.id=ANY(docs))),'provenance',prov);
 IF composition::text ~ '(?i)"(password|token|secret|credentials|storage_key|private_path|fixture_id|family_id|split|generator_seed|expected_outcome|ground_truth|labels)"[[:space:]]*:' THEN RAISE EXCEPTION 'invalid runtime snapshot' USING ERRCODE='22023'; END IF;
 context_wire:=app.analysis_canonical(composition);
 IF octet_length(context_wire)>(p_caps->>'snapshot_bytes')::integer THEN RAISE EXCEPTION 'capacity' USING ERRCODE='54000'; END IF;
 context_fp:=encode(sha256(convert_to(context_wire,'UTF8')),'hex');
 SELECT id,composition INTO snap,old_comp FROM app.batch_snapshots WHERE organization_id=p_org AND batch_id=p_batch AND context_version=b.context_generation;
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
ALTER FUNCTION app.submit_owner_analysis(uuid,uuid,uuid,text,jsonb,jsonb) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.submit_owner_analysis(uuid,uuid,uuid,text,jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.submit_owner_analysis(uuid,uuid,uuid,text,jsonb,jsonb) TO xs_app;
