CREATE FUNCTION app.seed_pdf_case_provenance(p_org uuid,p_case uuid,p_revision uuid,p_preparation uuid) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE prep app.pdf_preparations; path text; field_name text; original text; boxes jsonb; purpose text; row_id uuid; line_revision uuid; ordinal integer;
BEGIN
 SELECT p.* INTO prep FROM app.pdf_preparations p JOIN app.cases c ON c.organization_id=p.organization_id AND c.source_record_id=p.source_record_id JOIN app.case_revisions r ON r.organization_id=c.organization_id AND r.case_id=c.id AND r.id=p_revision WHERE p.organization_id=p_org AND p.id=p_preparation AND c.id=p_case;
 IF NOT FOUND THEN RAISE EXCEPTION 'invalid PDF case anchors' USING ERRCODE='22023'; END IF;
 IF EXISTS(SELECT 1 FROM app.field_provenance WHERE organization_id=p_org AND case_revision_id=p_revision AND method IN ('pdf_prepared_region','pdf_document_anchor')) THEN RETURN; END IF;
 FOR path IN SELECT jsonb_array_elements_text(prep.payload->'field_paths') LOOP
  row_id:=NULL; line_revision:=NULL;
  IF path LIKE 'header.%' THEN field_name:=split_part(path,'.',2);
  ELSE
   ordinal:=split_part(path,'.',2)::integer; field_name:=split_part(path,'.',3);
   SELECT p.source_row_id,r.id INTO row_id,line_revision FROM app.pdf_preparation_lines p JOIN app.case_lines l ON l.organization_id=p.organization_id AND l.source_row_id=p.source_row_id JOIN app.case_line_revisions r ON r.organization_id=l.organization_id AND r.line_id=l.id AND r.case_revision_id=p_revision WHERE p.organization_id=p_org AND p.preparation_id=prep.id AND p.technical_ordinal=ordinal AND l.case_id=p_case;
   IF NOT FOUND THEN RAISE EXCEPTION 'missing PDF case line' USING ERRCODE='22023'; END IF;
  END IF;
  SELECT string_agg(value->>'text',' ' ORDER BY ord),jsonb_agg(value->'bbox' ORDER BY ord) INTO original,boxes FROM jsonb_array_elements(prep.payload->'regions') WITH ORDINALITY x(value,ord) WHERE value->>'field_path'=path;
  purpose:='pdf_prepared_region';
  IF original IS NULL THEN
   -- This cites a genuine document region, not an invented missing field value.
   -- The read contract/UI explicitly distinguish it from a field-value source.
   original:=prep.payload->'regions'->0->>'text'; boxes:=jsonb_build_array(prep.payload->'regions'->0->'bbox'); purpose:='pdf_document_anchor';
  END IF;
  INSERT INTO app.field_provenance(id,organization_id,document_id,source_row_id,case_revision_id,line_revision_id,field_path,location_kind,page,bboxes,text_raw,method,uncertainty,adapter_version,schema_version,method_version)
  VALUES(gen_random_uuid(),p_org,prep.document_id,row_id,p_revision,line_revision,field_name,'pdf',1,boxes,original,purpose,jsonb_build_object('status','not_extracted','source_role',purpose),'pdf-preparation-v1','pdf-preparation-v1','1');
 END LOOP;
END $$;
ALTER FUNCTION app.seed_pdf_case_provenance(uuid,uuid,uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.seed_pdf_case_provenance(uuid,uuid,uuid,uuid) FROM PUBLIC;

CREATE OR REPLACE FUNCTION app.correction_evidence_ready(p_org uuid,p_batch uuid,p_docs uuid[]) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE d uuid;
BEGIN
 IF EXISTS(SELECT 1 FROM app.document_validations WHERE organization_id=p_org AND document_id=ANY(p_docs) AND detected_profile='pdf') THEN
  RETURN app.member_access(p_org,true) AND app.pdf_analysis_evidence_ready(p_org,p_batch,p_docs);
 END IF;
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


-- Explicit adoption only for genuine pending PDF cases produced by 0023.
SET LOCAL ROLE xs_gate;
DO $$ DECLARE item record; BEGIN
 FOR item IN SELECT c.organization_id,c.id AS case_id,r.id AS revision_id,p.id AS preparation_id FROM app.cases c JOIN app.pdf_preparations p ON p.organization_id=c.organization_id AND p.source_record_id=c.source_record_id JOIN app.case_revisions r ON r.organization_id=c.organization_id AND r.case_id=c.id AND r.revision=1 LOOP
  PERFORM app.seed_pdf_case_provenance(item.organization_id,item.case_id,item.revision_id,item.preparation_id);
 END LOOP;
 UPDATE app.batches b SET context_generation=context_generation+1 WHERE EXISTS(SELECT 1 FROM app.cases c JOIN app.pdf_preparations p ON p.organization_id=c.organization_id AND p.source_record_id=c.source_record_id WHERE c.organization_id=b.organization_id AND c.batch_id=b.id);
 UPDATE app.cases c SET accepted_is_stale=true WHERE accepted_result_id IS NOT NULL AND EXISTS(SELECT 1 FROM app.cases sibling JOIN app.pdf_preparations p ON p.organization_id=sibling.organization_id AND p.source_record_id=sibling.source_record_id WHERE sibling.organization_id=c.organization_id AND sibling.batch_id=c.batch_id);
END $$;
SET LOCAL ROLE xs_app_owner;
