CREATE FUNCTION app.pdf_sync_authorized(p_request uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; s app.batch_snapshots; ids uuid[]; did uuid;
BEGIN
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 SELECT b.* INTO s FROM app.snapshot_analyses a JOIN app.batch_snapshots b ON b.organization_id=a.organization_id AND b.id=a.snapshot_id WHERE a.organization_id=r.organization_id AND a.id=r.snapshot_analysis_id;
 SELECT array_agg(value::uuid) INTO ids FROM jsonb_array_elements_text(s.composition->'completeness'->'included_document_ids');
 PERFORM id FROM app.organizations WHERE id=r.organization_id FOR SHARE;
 FOREACH did IN ARRAY coalesce(ids,'{}'::uuid[]) LOOP
  PERFORM document_id FROM app.document_validations WHERE organization_id=r.organization_id AND document_id=did FOR SHARE;
  PERFORM id FROM app.document_normalizations WHERE organization_id=r.organization_id AND document_id=did FOR SHARE;
  PERFORM id FROM app.documents WHERE organization_id=r.organization_id AND id=did FOR SHARE;
 END LOOP;

 RETURN cardinality(ids)>0 AND EXISTS(SELECT 1 FROM app.organizations WHERE id=r.organization_id AND validation_enabled) AND NOT EXISTS(
 SELECT 1 FROM unnest(ids) wanted LEFT JOIN app.documents d ON d.organization_id=r.organization_id AND d.id=wanted
 LEFT JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 LEFT JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id LEFT JOIN app.pdf_preparations p ON p.organization_id=d.organization_id AND p.document_id=d.id
 LEFT JOIN app.intake_operations op ON op.organization_id=d.organization_id AND op.occurrence_id=d.occurrence_id
 WHERE d.id IS NULL OR d.state<>'finalized' OR v.state IS DISTINCT FROM 'succeeded' OR v.policy_version IS DISTINCT FROM 'evidence-v1' OR v.validated_hash IS DISTINCT FROM d.content_hash OR NOT coalesce((v.detected_profile IN ('csv','eml') AND n.state='succeeded' AND n.validated_hash=d.content_hash AND n.policy_version=v.policy_version) OR (v.detected_profile='pdf' AND p.content_hash=d.content_hash AND p.parser_version=r.input_payload->'configuration'->'extraction'->>'parser_version'),false) OR op.state IS DISTINCT FROM 'admitted'
 OR NOT EXISTS(SELECT 1 FROM app.batch_finalization_documents f WHERE f.organization_id=r.organization_id AND f.batch_id=r.batch_id AND f.document_id=d.id AND f.disposition='included')
 OR NOT EXISTS(SELECT 1 FROM app.owner_occurrence_origins o WHERE o.organization_id=r.organization_id AND o.batch_id=r.batch_id AND o.occurrence_id=d.occurrence_id)) AND NOT EXISTS(
 SELECT 1 FROM jsonb_array_elements(s.composition->'completeness'->'evidence') e LEFT JOIN app.documents d ON d.organization_id=r.organization_id AND d.id=(e->>'document_id')::uuid LEFT JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id LEFT JOIN app.pdf_preparations p ON p.organization_id=d.organization_id AND p.document_id=d.id
 WHERE d.id IS NULL OR d.content_hash::text<>e->>'content_hash' OR CASE WHEN e->>'adapter_version'='pdf-preparation-v1' THEN p.id::text IS DISTINCT FROM e->>'normalization_id' OR p.preparation_fingerprint::text IS DISTINCT FROM e->>'preparation_fingerprint' OR p.content_hash IS DISTINCT FROM d.content_hash ELSE n.id::text IS DISTINCT FROM e->>'normalization_id' OR n.state IS DISTINCT FROM 'succeeded' END);
END $$;
CREATE FUNCTION app.pdf_sync_sources(p_request uuid,p_token uuid,p_generation bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; s app.batch_snapshots; docs jsonb; corrections jsonb; lines jsonb; env jsonb;
BEGIN
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN NULL; END IF;
 IF NOT app.sync_authorized(p_request) THEN RAISE EXCEPTION 'evidence_unavailable' USING ERRCODE='22023'; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 SELECT b.* INTO s FROM app.snapshot_analyses a JOIN app.batch_snapshots b ON b.organization_id=a.organization_id AND b.id=a.snapshot_id WHERE a.organization_id=r.organization_id AND a.id=r.snapshot_analysis_id;
 IF jsonb_array_length(s.composition->'registry')>100 OR jsonb_array_length(s.composition->'completeness'->'included_document_ids')>16 OR
 (SELECT coalesce(sum(d.byte_count),0) FROM app.documents d WHERE d.organization_id=r.organization_id AND d.id IN(SELECT value::uuid FROM jsonb_array_elements_text(s.composition->'completeness'->'included_document_ids')))>10000000 OR
 (SELECT count(*) FROM app.source_rows x JOIN app.source_records z ON z.organization_id=x.organization_id AND z.id=x.source_record_id WHERE x.organization_id=r.organization_id AND z.document_id IN(SELECT value::uuid FROM jsonb_array_elements_text(s.composition->'completeness'->'included_document_ids')))*jsonb_array_length(s.composition->'registry')>1000
 THEN RAISE EXCEPTION 'workflow_capacity_exceeded' USING ERRCODE='54000'; END IF;
 SELECT payload INTO env FROM app.sync_envelopes WHERE request_id=p_request;
 IF env IS NOT NULL THEN RETURN jsonb_build_object('envelope',env); END IF;
 SELECT jsonb_agg(jsonb_build_object('document_id',d.id,'occurrence_id',d.occurrence_id,'content_hash',d.content_hash,'normalization_id',CASE WHEN v.detected_profile='pdf' THEN p.id ELSE n.id END,'profile',v.detected_profile,'storage_key',d.storage_key,'byte_count',d.byte_count,
 'source_records',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') FROM app.source_records x WHERE x.organization_id=r.organization_id AND x.document_id=d.id),
 'source_rows',(SELECT coalesce(jsonb_agg(to_jsonb(x)||CASE WHEN v.detected_profile='pdf' THEN jsonb_build_object('technical_ordinal',l.technical_ordinal) ELSE '{}'::jsonb END ORDER BY x.record_number,x.id),'[]') FROM app.source_rows x JOIN app.source_records z ON z.organization_id=x.organization_id AND z.id=x.source_record_id LEFT JOIN app.pdf_preparation_lines l ON l.organization_id=x.organization_id AND l.source_row_id=x.id WHERE x.organization_id=r.organization_id AND z.document_id=d.id),
 'normalization_references',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') FROM app.normalization_references x WHERE x.organization_id=r.organization_id AND x.normalization_id=n.id))||CASE WHEN v.detected_profile='pdf' THEN jsonb_build_object('preparation',p.payload,'preparation_fingerprint',p.preparation_fingerprint) ELSE '{}'::jsonb END ORDER BY d.id) INTO docs
 FROM app.documents d LEFT JOIN app.document_normalizations n ON n.organization_id=d.organization_id AND n.document_id=d.id LEFT JOIN app.pdf_preparations p ON p.organization_id=d.organization_id AND p.document_id=d.id JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 WHERE d.organization_id=r.organization_id AND d.id IN(SELECT value::uuid FROM jsonb_array_elements_text(s.composition->'completeness'->'included_document_ids'));
 SELECT coalesce(jsonb_agg(to_jsonb(cmd)||jsonb_build_object('operations',(SELECT jsonb_agg(to_jsonb(op) ORDER BY ordinal) FROM app.case_correction_operations op WHERE op.organization_id=cmd.organization_id AND op.command_id=cmd.id)) ORDER BY cmd.created_at,cmd.id),'[]') INTO corrections
 FROM app.case_correction_commands cmd JOIN app.case_revisions rev ON rev.organization_id=cmd.organization_id AND rev.id=cmd.revision_id
 JOIN jsonb_array_elements(s.composition->'registry') member ON member->>'case_id'=cmd.case_id::text
 WHERE cmd.organization_id=r.organization_id AND cmd.changed AND rev.revision<=(member->>'input_revision')::bigint;
 SELECT coalesce(jsonb_agg(jsonb_build_object('line_id',l.id::text,'source_row_id',l.source_row_id::text,'case_id',l.case_id::text) ORDER BY l.id),'[]') INTO lines
 FROM app.case_lines l JOIN jsonb_array_elements(s.composition->'registry') member ON member->>'case_id'=l.case_id::text
 WHERE l.organization_id=r.organization_id AND EXISTS(SELECT 1 FROM jsonb_array_elements(member->'lines') x WHERE x->>'line_id'=l.id::text);
 RETURN jsonb_build_object('request',r.input_payload,'request_fingerprint',r.input_fingerprint,'context',s.composition,'documents',docs,'corrections',corrections,'line_sources',lines);
END $$;
ALTER FUNCTION app.sync_authorized(uuid) RENAME TO legacy_sync_authorized;
ALTER FUNCTION app.sync_sources(uuid,uuid,bigint) RENAME TO legacy_sync_sources;
ALTER FUNCTION app.sync_freeze(uuid,uuid,bigint,jsonb) RENAME TO legacy_sync_freeze;
CREATE FUNCTION app.sync_authorized(p_request uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF EXISTS(SELECT 1 FROM app.analysis_requests WHERE id=p_request AND input_payload->'configuration' ? 'extraction') THEN RETURN app.pdf_sync_authorized(p_request); END IF;
 RETURN app.legacy_sync_authorized(p_request);
END $$;
CREATE FUNCTION app.sync_sources(p_request uuid,p_token uuid,p_generation bigint) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF EXISTS(SELECT 1 FROM app.analysis_requests WHERE id=p_request AND input_payload->'configuration' ? 'extraction') THEN RETURN app.pdf_sync_sources(p_request,p_token,p_generation); END IF;
 RETURN app.legacy_sync_sources(p_request,p_token,p_generation);
END $$;
CREATE FUNCTION app.sync_freeze(p_request uuid,p_token uuid,p_generation bigint,p_payload jsonb) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; prior jsonb;
BEGIN
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 IF NOT (r.input_payload->'configuration' ? 'extraction') THEN RETURN app.legacy_sync_freeze(p_request,p_token,p_generation,p_payload); END IF;
 IF NOT app.sync_owned(p_request,p_token,p_generation) THEN RETURN false; END IF;
 IF NOT app.sync_authorized(p_request) THEN RAISE EXCEPTION 'evidence_unavailable' USING ERRCODE='22023'; END IF;
 IF p_payload->'request' IS DISTINCT FROM r.input_payload OR p_payload->>'request_fingerprint' IS DISTINCT FROM r.input_fingerprint::text OR p_payload->>'transport_version' IS DISTINCT FROM 'durable-business-v4' OR p_payload->>'mapping_version' IS DISTINCT FROM 'application-source-v4' OR p_payload->>'graph_version' IS DISTINCT FROM 'business-pipeline-v3' THEN RAISE EXCEPTION 'envelope_mismatch' USING ERRCODE='22023'; END IF;
 IF NOT EXISTS(SELECT 1 FROM app.snapshot_analyses a JOIN app.batch_snapshots b ON b.organization_id=a.organization_id AND b.id=a.snapshot_id WHERE a.organization_id=r.organization_id AND a.id=r.snapshot_analysis_id AND b.composition=p_payload->'context') OR (SELECT array_agg(value->>'document_id' ORDER BY value->>'document_id') FROM jsonb_array_elements(p_payload->'documents')) IS DISTINCT FROM (SELECT array_agg(value ORDER BY value) FROM jsonb_array_elements_text(p_payload->'context'->'completeness'->'included_document_ids')) THEN RAISE EXCEPTION 'frozen_context_mismatch' USING ERRCODE='22023'; END IF;
 SELECT payload INTO prior FROM app.sync_envelopes WHERE request_id=p_request;
 IF prior IS NOT NULL AND prior<>p_payload THEN RAISE EXCEPTION 'envelope_conflict' USING ERRCODE='23505'; END IF;
 INSERT INTO app.sync_envelopes VALUES(p_request,r.organization_id,p_payload,app.analysis_fingerprint(p_payload)) ON CONFLICT DO NOTHING;
 RETURN true;
END $$;
ALTER FUNCTION app.pdf_sync_authorized(uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_sync_authorized(uuid) FROM PUBLIC;
ALTER FUNCTION app.pdf_sync_sources(uuid,uuid,bigint) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_sync_sources(uuid,uuid,bigint) FROM PUBLIC;
ALTER FUNCTION app.sync_authorized(uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.sync_authorized(uuid) FROM PUBLIC;
ALTER FUNCTION app.sync_sources(uuid,uuid,bigint) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.sync_sources(uuid,uuid,bigint) FROM PUBLIC;
ALTER FUNCTION app.sync_freeze(uuid,uuid,bigint,jsonb) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.sync_freeze(uuid,uuid,bigint,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.sync_authorized(uuid),app.sync_sources(uuid,uuid,bigint),app.sync_freeze(uuid,uuid,bigint,jsonb) TO xs_sync;
