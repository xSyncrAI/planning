CREATE FUNCTION app.pdf_case_snapshot(p_org uuid,p_case uuid) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE c app.cases; revision app.case_revisions; preparation app.pdf_preparations; rec jsonb; member jsonb; doc jsonb; corrections jsonb; bindings jsonb; rows jsonb; configuration jsonb; envelope jsonb; state text; error text;
BEGIN
 IF NOT app.member_access(p_org,false) THEN RETURN NULL; END IF;
 SELECT * INTO c FROM app.cases WHERE organization_id=p_org AND id=p_case;
 SELECT * INTO preparation FROM app.pdf_preparations WHERE organization_id=p_org AND source_record_id=c.source_record_id;
 IF preparation.id IS NULL THEN RETURN NULL; END IF;
 SELECT * INTO revision FROM app.case_revisions WHERE organization_id=p_org AND case_id=p_case AND app.case_revisions.revision=c.input_revision;
 SELECT i.payload INTO rec FROM app.pdf_interpretations i JOIN app.analysis_pdf_interpretations a ON a.organization_id=i.organization_id AND a.interpretation_id=i.id WHERE a.organization_id=p_org AND a.result_id=c.accepted_result_id AND i.document_id=preparation.document_id;
 SELECT payload->'configuration' INTO configuration FROM app.analysis_results WHERE organization_id=p_org AND id=c.accepted_result_id;
 IF configuration IS NULL THEN SELECT input_payload->'configuration' INTO configuration FROM app.analysis_requests WHERE organization_id=p_org AND id=c.active_request_id; END IF;
 SELECT last_error INTO error FROM app.sync_jobs WHERE organization_id=p_org AND request_id=c.active_request_id;
 SELECT jsonb_build_object('case_id',p_case,'source_record_id',c.source_record_id,'revision_id',revision.id,'input_revision',c.input_revision::text,'header',to_jsonb(revision),'lines',(SELECT coalesce(jsonb_agg(to_jsonb(l)||jsonb_build_object('line_id',l.line_id) ORDER BY l.line_id),'[]') FROM app.case_line_revisions l WHERE l.organization_id=p_org AND l.case_revision_id=revision.id)) INTO member;
 WITH latest AS (
  SELECT DISTINCT ON(op.target) cmd.id AS command_id,to_jsonb(op) AS operation
  FROM app.case_correction_commands cmd JOIN app.case_revisions r ON r.organization_id=cmd.organization_id AND r.id=cmd.revision_id
  JOIN app.case_correction_operations op ON op.organization_id=cmd.organization_id AND op.command_id=cmd.id
  WHERE cmd.organization_id=p_org AND cmd.case_id=p_case AND cmd.changed AND r.revision<=c.input_revision AND op.target<>'links'
  ORDER BY op.target,cmd.created_at DESC,cmd.id DESC,op.ordinal DESC
 ) SELECT coalesce(jsonb_agg(to_jsonb(cmd)||jsonb_build_object('operations',(SELECT jsonb_agg(operation ORDER BY operation->>'target') FROM latest WHERE command_id=cmd.id)) ORDER BY cmd.created_at,cmd.id),'[]') INTO corrections FROM app.case_correction_commands cmd WHERE cmd.organization_id=p_org AND cmd.id IN(SELECT command_id FROM latest);
 SELECT coalesce(jsonb_agg(jsonb_build_object('case_id',p_case,'line_id',l.id,'source_row_id',l.source_row_id) ORDER BY l.id),'[]') INTO bindings FROM app.case_lines l WHERE l.organization_id=p_org AND l.case_id=p_case;
 SELECT jsonb_agg(jsonb_build_object('id',l.source_row_id,'source_record_id',preparation.source_record_id,'technical_ordinal',l.technical_ordinal) ORDER BY l.technical_ordinal) INTO rows FROM app.pdf_preparation_lines l WHERE l.organization_id=p_org AND l.preparation_id=preparation.id;
 doc:=jsonb_build_object('document_id',preparation.document_id,'profile','pdf','source_records',jsonb_build_array(jsonb_build_object('id',preparation.source_record_id)),'source_rows',rows,'preparation',preparation.payload);
 envelope:=jsonb_build_object('request',jsonb_build_object('organization_id',p_org,'configuration',configuration),'context',jsonb_build_object('registry',jsonb_build_array(member)),'documents',jsonb_build_array(doc),'corrections',corrections,'line_sources',bindings);
 RETURN jsonb_build_object('effective',CASE WHEN rec IS NULL THEN member ELSE app.pdf_effective_input(jsonb_build_object('extractions',jsonb_build_array(rec)),envelope,p_case::text) END,'record',rec,'member',member,'preparation',preparation.payload,'document',doc,'corrections',corrections,'line_sources',bindings,'configuration',configuration,'document_id',preparation.document_id,'preparation_id',preparation.id,'preparation_fingerprint',preparation.preparation_fingerprint,'current',c.accepted_result_id IS NOT NULL AND app.business_current(p_org,p_case),'last_error',error);
END $$;
ALTER FUNCTION app.pdf_case_snapshot(uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_case_snapshot(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.pdf_case_snapshot(uuid,uuid) TO xs_app;
