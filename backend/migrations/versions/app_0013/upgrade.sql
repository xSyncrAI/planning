ALTER TABLE app.batches ADD COLUMN context_generation bigint NOT NULL DEFAULT 1 CHECK(context_generation>0);
UPDATE app.batches b SET context_generation=greatest(1,coalesce((SELECT max(s.context_version) FROM app.batch_snapshots s WHERE s.organization_id=b.organization_id AND s.batch_id=b.id),1));
ALTER TABLE app.evidence_links ADD CONSTRAINT correction_link_case_identity UNIQUE(organization_id,case_id,id);

CREATE TABLE app.case_revision_link_sets (
 organization_id uuid NOT NULL, case_id uuid NOT NULL, revision_id uuid NOT NULL,
 quality text NOT NULL CHECK(quality IN ('current','legacy_current','unknown')),
 PRIMARY KEY(organization_id,case_id,revision_id),
 FOREIGN KEY(organization_id,case_id,revision_id) REFERENCES app.case_revisions(organization_id,case_id,id)
);
CREATE TABLE app.case_revision_evidence_links (
 organization_id uuid NOT NULL, case_id uuid NOT NULL, revision_id uuid NOT NULL, link_id uuid NOT NULL,
 PRIMARY KEY(organization_id,case_id,revision_id,link_id),
 FOREIGN KEY(organization_id,case_id,revision_id) REFERENCES app.case_revision_link_sets(organization_id,case_id,revision_id),
 FOREIGN KEY(organization_id,case_id,link_id) REFERENCES app.evidence_links(organization_id,case_id,id)
);
CREATE TABLE app.case_correction_commands (
 id uuid PRIMARY KEY, organization_id uuid NOT NULL, case_id uuid NOT NULL,
 idempotency_key text NOT NULL CHECK(length(idempotency_key) BETWEEN 1 AND 256),
 payload_fingerprint app.fingerprint NOT NULL,
 actor_id uuid NOT NULL REFERENCES app.users(id), authority_reference text NOT NULL,
 rationale text NOT NULL CHECK(length(rationale) BETWEEN 1 AND 4096),
 base_revision_id uuid NOT NULL, revision_id uuid NOT NULL, changed boolean NOT NULL,
 receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object'),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(organization_id,case_id,id), UNIQUE(organization_id,case_id,idempotency_key),
 FOREIGN KEY(organization_id,case_id,base_revision_id) REFERENCES app.case_revisions(organization_id,case_id,id),
 FOREIGN KEY(organization_id,case_id,revision_id) REFERENCES app.case_revisions(organization_id,case_id,id)
);
CREATE TABLE app.case_correction_operations (
 id uuid PRIMARY KEY, organization_id uuid NOT NULL, case_id uuid NOT NULL, command_id uuid NOT NULL,
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 10000),
 target text NOT NULL, before_value jsonb, after_value jsonb, replacement_raw text,
 citation_ids uuid[] NOT NULL CHECK(cardinality(citation_ids) BETWEEN 1 AND 32),
 UNIQUE(organization_id,case_id,command_id,ordinal), UNIQUE(organization_id,id),
 FOREIGN KEY(organization_id,case_id,command_id) REFERENCES app.case_correction_commands(organization_id,case_id,id)
);
CREATE TABLE app.case_correction_provenance (
 organization_id uuid NOT NULL, operation_id uuid NOT NULL, provenance_id uuid NOT NULL,
 PRIMARY KEY(organization_id,operation_id,provenance_id),
 FOREIGN KEY(organization_id,operation_id) REFERENCES app.case_correction_operations(organization_id,id),
 FOREIGN KEY(organization_id,provenance_id) REFERENCES app.field_provenance(organization_id,id)
);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['case_revision_link_sets','case_revision_evidence_links','case_correction_commands','case_correction_operations','case_correction_provenance'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY owner_read ON app.%I FOR SELECT TO xs_app USING(app.member_access(organization_id))',t);
  EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING(true) WITH CHECK(true)',t);
  EXECUTE format('GRANT SELECT ON app.%I TO xs_app',t);
  EXECUTE format('GRANT SELECT,INSERT ON app.%I TO xs_gate',t);
  EXECUTE format('CREATE TRIGGER immutable_correction BEFORE UPDATE OR DELETE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite()',t);
 END LOOP;
END $$;
CREATE INDEX correction_history_page ON app.case_correction_commands(organization_id,case_id,created_at,id);

-- Backfill only membership that is actually known. Historical sets remain unknown.
INSERT INTO app.case_revision_link_sets
SELECT r.organization_id,r.case_id,r.id,CASE WHEN r.revision=c.input_revision THEN 'legacy_current' ELSE 'unknown' END
FROM app.case_revisions r JOIN app.cases c ON c.organization_id=r.organization_id AND c.id=r.case_id;
INSERT INTO app.case_revision_evidence_links
SELECT s.organization_id,s.case_id,s.revision_id,e.id FROM app.case_revision_link_sets s
JOIN app.evidence_links e ON e.organization_id=s.organization_id AND e.case_id=s.case_id WHERE s.quality='legacy_current';

CREATE FUNCTION app.lock_case_correction(p_org uuid,p_case uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE b uuid; r app.cases;
BEGIN
 IF NOT app.member_access(p_org,true) OR NOT EXISTS(SELECT 1 FROM app.memberships WHERE organization_id=p_org AND user_id=app.context_uuid('xsyncrai.user_id') AND role='owner' AND revoked_at IS NULL) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 SELECT batch_id INTO b FROM app.cases WHERE organization_id=p_org AND id=p_case;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 PERFORM id FROM app.batches WHERE organization_id=p_org AND id=b FOR UPDATE;
 PERFORM id FROM app.cases WHERE organization_id=p_org AND batch_id=b ORDER BY id FOR UPDATE;
 SELECT * INTO r FROM app.cases WHERE organization_id=p_org AND id=p_case;
 RETURN to_jsonb(r);
END $$;
ALTER FUNCTION app.lock_case_correction(uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.lock_case_correction(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.lock_case_correction(uuid,uuid) TO xs_app;

-- Validated snapshot publication. The backend asserts transaction context, as
-- with existing business capabilities; actors and ownership are never payload fields.
CREATE FUNCTION app.publish_case_correction(p_org uuid,p_case uuid,p_expected bigint,p_key text,p_fingerprint text,p_rationale text,p_header jsonb,p_lines jsonb,p_links jsonb,p_operations jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE c app.cases; base app.case_revisions; r app.case_revisions; lr app.case_line_revisions; e app.evidence_links;
 command uuid:=gen_random_uuid(); rid uuid:=gen_random_uuid(); oid uuid; pid uuid; j jsonb; item jsonb; cid uuid; actor uuid;
 receipt jsonb; prior app.case_correction_commands; generation bigint; changed boolean; n integer:=0; lid uuid; did uuid; docs uuid[];
BEGIN
 j:=app.lock_case_correction(p_org,p_case);
 IF j ? 'error' THEN RETURN j; END IF;
 SELECT * INTO c FROM app.cases WHERE organization_id=p_org AND id=p_case;
 actor:=app.context_uuid('xsyncrai.user_id');
 SELECT * INTO prior FROM app.case_correction_commands WHERE organization_id=p_org AND case_id=p_case AND idempotency_key=p_key;
 IF FOUND THEN
  IF prior.payload_fingerprint<>p_fingerprint THEN RETURN jsonb_build_object('error','idempotency_conflict'); END IF;
  RETURN prior.receipt;
 END IF;
 IF c.version<>p_expected THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
 IF c.rejected_at IS NOT NULL THEN RETURN jsonb_build_object('error','case_not_editable'); END IF;
 IF jsonb_typeof(p_operations)<>'array' OR jsonb_array_length(p_operations)>10000 OR jsonb_typeof(p_lines)<>'array' OR jsonb_typeof(p_links)<>'array' THEN RAISE EXCEPTION 'invalid snapshot' USING ERRCODE='22023'; END IF;
 SELECT * INTO base FROM app.case_revisions WHERE organization_id=p_org AND case_id=p_case AND revision=c.input_revision;
 IF NOT FOUND THEN RAISE EXCEPTION 'missing revision' USING ERRCODE='22023'; END IF;
 changed:=jsonb_array_length(p_operations)>0;
 -- Publication rechecks evidence scope as well as the application validator.
 IF changed THEN
  SELECT array_agg(DISTINCT p.document_id) INTO docs FROM jsonb_array_elements(p_operations) op
   CROSS JOIN LATERAL jsonb_array_elements_text(op->'citation_ids') citation
   JOIN app.field_provenance p ON p.organization_id=p_org AND p.id=citation.value::uuid;
  IF docs IS NULL OR NOT app.correction_evidence_ready(p_org,c.batch_id,docs) THEN RAISE EXCEPTION 'invalid evidence authority' USING ERRCODE='22023'; END IF;
 END IF;
 SELECT context_generation INTO generation FROM app.batches WHERE organization_id=p_org AND id=c.batch_id;
 IF changed THEN
  r:=jsonb_populate_record(base,p_header);
  r.id:=rid; r.organization_id:=p_org; r.case_id:=p_case; r.revision:=c.input_revision+1;
  r.changed_by:=actor; r.correction_reason:=p_rationale; r.created_at:=clock_timestamp();
  INSERT INTO app.case_revisions SELECT r.*;
  IF jsonb_array_length(p_lines)<>(SELECT count(*) FROM app.case_line_revisions WHERE organization_id=p_org AND case_id=p_case AND case_revision_id=base.id) THEN RAISE EXCEPTION 'incomplete lines' USING ERRCODE='22023'; END IF;
  FOR item IN SELECT value FROM jsonb_array_elements(p_lines) LOOP
   SELECT * INTO lr FROM app.case_line_revisions WHERE organization_id=p_org AND case_id=p_case AND case_revision_id=base.id AND line_id=(item->>'line_id')::uuid;
   IF NOT FOUND THEN RAISE EXCEPTION 'invalid line' USING ERRCODE='22023'; END IF;
   lr:=jsonb_populate_record(lr,item); lr.id:=gen_random_uuid(); lr.organization_id:=p_org; lr.case_id:=p_case; lr.case_revision_id:=rid; lr.created_at:=clock_timestamp();
   INSERT INTO app.case_line_revisions SELECT lr.*;
  END LOOP;
  INSERT INTO app.case_revision_link_sets VALUES(p_org,p_case,rid,'current');
  FOR item IN SELECT value FROM jsonb_array_elements(p_links) LOOP
   lid:=nullif(item->>'id','')::uuid;
   IF lid IS NULL THEN
    e:=jsonb_populate_record(NULL::app.evidence_links,item); e.id:=gen_random_uuid(); e.organization_id:=p_org; e.case_id:=p_case; e.created_at:=clock_timestamp(); e.confirmed_by:=CASE WHEN e.state='confirmed' THEN actor ELSE NULL END;
    SELECT s.document_id INTO did FROM app.source_records s WHERE s.organization_id=p_org AND s.id=coalesce(
     (SELECT source_record_id FROM app.supplier_versions WHERE organization_id=p_org AND id=e.supplier_version_id),
     (SELECT source_record_id FROM app.purchase_order_versions WHERE organization_id=p_org AND id=e.po_version_id),
     (SELECT po.source_record_id FROM app.purchase_order_line_versions pl JOIN app.purchase_order_versions po ON po.organization_id=pl.organization_id AND po.id=pl.po_version_id WHERE pl.organization_id=p_org AND pl.id=e.po_line_version_id),
     (SELECT sr.source_record_id FROM app.receipt_line_versions v JOIN app.source_rows sr ON sr.organization_id=v.organization_id AND sr.id=v.source_row_id WHERE v.organization_id=p_org AND v.id=e.receipt_version_id),
     (SELECT source_record_id FROM app.email_versions WHERE organization_id=p_org AND id=e.email_version_id));
    IF did IS NULL OR (NOT app.correction_evidence_ready(p_org,c.batch_id,ARRAY[did]) AND NOT (
     e.state='candidate' AND EXISTS(SELECT 1 FROM app.evidence_links old JOIN app.case_revision_evidence_links m ON m.organization_id=old.organization_id AND m.link_id=old.id
      WHERE m.organization_id=p_org AND m.case_id=p_case AND m.revision_id=base.id
       AND old.line_id IS NOT DISTINCT FROM e.line_id AND old.supplier_version_id IS NOT DISTINCT FROM e.supplier_version_id
       AND old.po_version_id IS NOT DISTINCT FROM e.po_version_id AND old.po_line_version_id IS NOT DISTINCT FROM e.po_line_version_id
       AND old.receipt_version_id IS NOT DISTINCT FROM e.receipt_version_id AND old.email_version_id IS NOT DISTINCT FROM e.email_version_id)))
    THEN RAISE EXCEPTION 'invalid target authority' USING ERRCODE='22023'; END IF;
    INSERT INTO app.evidence_links SELECT e.*; lid:=e.id;
   END IF;
   INSERT INTO app.case_revision_evidence_links VALUES(p_org,p_case,rid,lid);
  END LOOP;
  UPDATE app.batches SET context_generation=context_generation+1 WHERE organization_id=p_org AND id=c.batch_id RETURNING context_generation INTO generation;
  UPDATE app.cases SET version=version+1,accepted_is_stale=(accepted_result_id IS NOT NULL) OR accepted_is_stale
   WHERE organization_id=p_org AND batch_id=c.batch_id AND rejected_at IS NULL;
  UPDATE app.cases SET input_revision=input_revision+1,confirmed_supplier_version_id=(SELECT e2.supplier_version_id FROM app.evidence_links e2 JOIN app.case_revision_evidence_links m ON m.organization_id=e2.organization_id AND m.link_id=e2.id WHERE m.organization_id=p_org AND m.case_id=p_case AND m.revision_id=rid AND e2.state='confirmed' AND e2.supplier_version_id IS NOT NULL)
   WHERE organization_id=p_org AND id=p_case;
  INSERT INTO app.case_events(id,organization_id,case_id,event_type,actor_id,metadata)
   SELECT gen_random_uuid(),p_org,x.id,CASE WHEN x.id=p_case THEN 'case_corrected' ELSE 'batch_context_invalidated' END,actor,jsonb_build_object('command_id',command,'context_generation',generation)
   FROM app.cases x WHERE x.organization_id=p_org AND x.batch_id=c.batch_id AND x.rejected_at IS NULL;
 ELSE rid:=base.id;
 END IF;
 receipt:=jsonb_build_object('command_id',command,'changed',changed,'input_revision',(c.input_revision+CASE WHEN changed THEN 1 ELSE 0 END)::text,'case_version',(c.version+CASE WHEN changed THEN 1 ELSE 0 END)::text,'batch_context_generation',generation::text,'correction_url','/api/v1/organizations/'||p_org||'/cases/'||p_case||'/corrections/'||command,'case_url','/api/v1/organizations/'||p_org||'/cases/'||p_case);
 INSERT INTO app.case_correction_commands(id,organization_id,case_id,idempotency_key,payload_fingerprint,actor_id,authority_reference,rationale,base_revision_id,revision_id,changed,receipt)
 VALUES(command,p_org,p_case,p_key,p_fingerprint,actor,'owner:'||actor,p_rationale,base.id,rid,changed,receipt);
 FOR item IN SELECT value FROM jsonb_array_elements(p_operations) LOOP
  n:=n+1; oid:=gen_random_uuid();
  INSERT INTO app.case_correction_operations(id,organization_id,case_id,command_id,ordinal,target,before_value,after_value,replacement_raw,citation_ids)
   VALUES(oid,p_org,p_case,command,n,item->>'target',item->'before_value',item->'after_value',item->>'replacement_raw',ARRAY(SELECT value::uuid FROM jsonb_array_elements_text(item->'citation_ids')));
  FOR cid IN SELECT value::uuid FROM jsonb_array_elements_text(item->'citation_ids') LOOP
   pid:=gen_random_uuid();
   INSERT INTO app.field_provenance(id,organization_id,document_id,case_revision_id,field_path,location_kind,record_number,column_name,page,bboxes,header_name,char_start,char_end,text_raw,text_normalized,method)
    SELECT pid,p_org,document_id,rid,item->>'target',location_kind,record_number,column_name,page,bboxes,header_name,char_start,char_end,text_raw,text_normalized,'correction'
    FROM app.field_provenance WHERE organization_id=p_org AND id=cid AND document_id IS NOT NULL AND location_kind<>'derived';
   IF NOT FOUND THEN RAISE EXCEPTION 'invalid correction citation' USING ERRCODE='22023'; END IF;
   INSERT INTO app.case_correction_provenance VALUES(p_org,oid,pid);
  END LOOP;
 END LOOP;
 RETURN receipt;
END $$;
ALTER FUNCTION app.publish_case_correction(uuid,uuid,bigint,text,text,text,jsonb,jsonb,jsonb,jsonb) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.publish_case_correction(uuid,uuid,bigint,text,text,text,jsonb,jsonb,jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.publish_case_correction(uuid,uuid,bigint,text,text,text,jsonb,jsonb,jsonb,jsonb) TO xs_app;
GRANT INSERT ON app.case_revisions,app.case_line_revisions,app.evidence_links,app.field_provenance TO xs_gate;

CREATE FUNCTION app.correction_evidence_ready(p_org uuid,p_batch uuid,p_docs uuid[]) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE d uuid;
BEGIN
 IF NOT app.member_access(p_org,true) THEN RETURN false; END IF;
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
ALTER FUNCTION app.correction_evidence_ready(uuid,uuid,uuid[]) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.correction_evidence_ready(uuid,uuid,uuid[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.correction_evidence_ready(uuid,uuid,uuid[]) TO xs_app;
