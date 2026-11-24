CREATE FUNCTION app.pdf_analysis_evidence_ready(p_org uuid,p_batch uuid,p_docs uuid[]) RETURNS boolean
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
    LEFT JOIN app.document_normalizations n ON n.organization_id=doc.organization_id AND n.document_id=doc.id
    LEFT JOIN app.pdf_preparations p ON p.organization_id=doc.organization_id AND p.document_id=doc.id
    JOIN app.batch_finalization_documents f ON f.organization_id=doc.organization_id AND f.document_id=doc.id
    JOIN app.intake_operations o ON o.organization_id=doc.organization_id AND o.occurrence_id=doc.occurrence_id
    WHERE doc.organization_id=p_org AND doc.id=d AND f.batch_id=p_batch AND f.disposition='included' AND doc.state='finalized'
     AND o.state='admitted' AND v.state='succeeded' AND v.validated_hash=doc.content_hash AND v.policy_version='evidence-v1'
     AND ((v.detected_profile IN ('csv','eml') AND n.state='succeeded' AND n.validated_hash=doc.content_hash AND n.policy_version=v.policy_version AND n.adapter_version='structured-v1' AND n.schema_version='fixture-v0.1') OR (v.detected_profile='pdf' AND p.content_hash=doc.content_hash)))
  THEN RETURN false; END IF;
 END LOOP;
 RETURN true;
END $$;
ALTER FUNCTION app.pdf_analysis_evidence_ready(uuid,uuid,uuid[]) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_analysis_evidence_ready(uuid,uuid,uuid[]) FROM PUBLIC;

CREATE FUNCTION app.pdf_analysis_readiness(p_org uuid,p_batch uuid,p_extraction jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE b app.batches; cfg jsonb; reasons jsonb:='[]'; sub jsonb; docs uuid[]; n integer; eligible boolean; pdf_count integer; row_count bigint; total_bytes bigint;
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
 IF cardinality(docs)>0 AND NOT app.pdf_analysis_evidence_ready(p_org,p_batch,docs) THEN reasons:=reasons||'"evidence_not_ready"'; END IF;
 IF EXISTS(SELECT 1 FROM app.documents d JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id LEFT JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id LEFT JOIN app.pdf_preparations p ON p.organization_id=d.organization_id AND p.document_id=d.id WHERE d.organization_id=p_org AND d.id=ANY(docs) AND ((v.detected_profile='pdf' AND (p.id IS NULL OR p.parser_version IS DISTINCT FROM p_extraction->>'parser_version')) OR (v.detected_profile<>'pdf' AND (n.state IS DISTINCT FROM 'succeeded' OR n.adapter_version IS DISTINCT FROM 'structured-v1' OR n.schema_version IS DISTINCT FROM 'fixture-v0.1')))) THEN reasons:=reasons||'"interpretation_not_ready"'; END IF;
 IF EXISTS(SELECT 1 FROM app.normalization_unmapped_rows u JOIN app.document_normalizations n ON n.organization_id=u.organization_id AND n.id=u.normalization_id WHERE n.organization_id=p_org AND n.document_id=ANY(docs)) THEN reasons:=reasons||'"unmapped_source_rows"'; END IF;
 SELECT count(*) INTO n FROM app.normalized_invoice_headers h JOIN app.document_normalizations v ON v.organization_id=h.organization_id AND v.id=h.normalization_id WHERE h.organization_id=p_org AND v.document_id=ANY(docs);
 SELECT count(*) INTO pdf_count FROM app.pdf_preparations WHERE organization_id=p_org AND document_id=ANY(docs);
 n:=n+pdf_count;
 IF n=0 THEN reasons:=reasons||'"no_supported_invoices"'; END IF;
 IF p_extraction IS NULL OR p_extraction->>'mode' IS DISTINCT FROM 'openai' OR NOT EXISTS(SELECT 1 FROM app.pdf_capability_heartbeats WHERE available AND observed_at>clock_timestamp()-interval '45 seconds') THEN reasons:=reasons||'"pdf_extraction_unavailable"'; END IF;
 SELECT coalesce(sum(byte_count),0) INTO total_bytes FROM app.documents WHERE organization_id=p_org AND id=ANY(docs);
 SELECT count(*) INTO row_count FROM app.source_rows r JOIN app.source_records s ON s.organization_id=r.organization_id AND s.id=r.source_record_id WHERE r.organization_id=p_org AND s.document_id=ANY(docs);
 IF cardinality(docs)>16 OR total_bytes>10000000 OR n>100 OR n*cardinality(docs)>256 OR n*row_count>1000 OR pdf_count>least(3,coalesce((p_extraction->'limits'->>'pdf_documents')::integer,0)) THEN reasons:=reasons||'"analysis_capacity_exceeded"'; END IF;
 SELECT EXISTS(SELECT 1 FROM app.memberships WHERE organization_id=p_org AND user_id=app.context_uuid('xsyncrai.user_id') AND role='owner' AND revoked_at IS NULL) INTO eligible;
 RETURN jsonb_build_object('allowed',eligible AND jsonb_array_length(reasons)=0 AND sub IS NULL,'owner_eligible',eligible,'reason_codes',reasons,'invoice_count',n,'expected_context_generation',b.context_generation::text,'configuration',cfg,'submission',sub);
END $$;
ALTER FUNCTION app.pdf_analysis_readiness(uuid,uuid,jsonb) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_analysis_readiness(uuid,uuid,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.pdf_analysis_readiness(uuid,uuid,jsonb) TO xs_app;

