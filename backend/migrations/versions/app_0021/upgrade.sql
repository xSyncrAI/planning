CREATE OR REPLACE FUNCTION app.business_complete(p_payload jsonb,p_envelope jsonb) RETURNS boolean LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog,app AS $$
DECLARE member jsonb; ln jsonb; src jsonb; typ text; subject text; identity_field text;
BEGIN
 IF NOT coalesce((
  (p_payload->>'transport_version'='durable-business-v2' AND p_payload->>'execution_kind'='deterministic-business'
   AND p_payload->>'graph_version'='business-pipeline-v1' AND p_payload->>'mapping_version'='application-source-v2'
   AND p_payload->'model_version'='null'::jsonb AND p_payload->'prompt_version'='null'::jsonb AND p_payload->>'provider_attempts'='0')
  OR (p_payload->>'transport_version'='durable-business-v3' AND p_payload->>'execution_kind'='assisted-business'
   AND p_payload->>'graph_version'='business-pipeline-v2' AND p_payload->>'mapping_version'='application-source-v3'
   AND p_payload->'model_version'=p_envelope->'request'->'configuration'->'matching'->'model'
   AND p_payload->>'prompt_version'=p_envelope->'request'->'configuration'->'matching'->>'prompt_version'
   AND (p_payload->>'provider_attempts')::integer BETWEEN 0 AND LEAST(24,coalesce((p_envelope->'request'->'configuration'->'matching'->'limits'->>'batch_requests')::integer,6))
   AND jsonb_typeof(p_payload->'investigations')='array'
   AND jsonb_array_length(p_payload->'investigations')=jsonb_array_length(p_envelope->'context'->'registry'))
 ),false) OR p_payload->'versions'->>'evaluator' IS DISTINCT FROM 'application-clearance-v1'
 OR p_payload->'configuration' IS DISTINCT FROM p_envelope->'request'->'configuration'
 OR jsonb_typeof(p_payload->'checks') IS DISTINCT FROM 'array' OR jsonb_array_length(p_payload->'checks')=0 THEN RETURN false; END IF;
 FOREACH identity_field IN ARRAY ARRAY['request_id','organization_id','batch_id','case_id','case_revision_id','input_revision','expected_case_version','snapshot_id','context_generation'] LOOP
  IF p_payload->identity_field IS DISTINCT FROM p_envelope->'request'->identity_field THEN RETURN false; END IF;
 END LOOP;
 IF p_payload->>'request_fingerprint' IS DISTINCT FROM p_envelope->>'request_fingerprint' OR p_payload->>'envelope_fingerprint' IS DISTINCT FROM app.analysis_fingerprint(p_envelope)::text THEN RETURN false; END IF;
 IF (SELECT count(*)<>count(DISTINCT value->>'id') FROM jsonb_array_elements(p_payload->'checks')) THEN RETURN false; END IF;
 FOR member IN SELECT value FROM jsonb_array_elements(p_envelope->'context'->'registry') LOOP
  FOREACH typ IN ARRAY ARRAY['record_structure','required_fields','currency_supported','supplier_identity','po_link','invoice_total_arithmetic','duplicate_detection'] LOOP
   IF (SELECT count(*) FROM jsonb_array_elements(p_payload->'checks') c WHERE c->>'scope'='invoice' AND c->>'subject'=member->>'case_id' AND c->>'check_type'=typ AND c->>'execution_state'='completed')<>1 THEN RETURN false; END IF;
  END LOOP;
  FOR ln IN SELECT value FROM jsonb_array_elements(member->'lines') LOOP
   SELECT value INTO src FROM jsonb_array_elements(p_envelope->'line_sources') WHERE value->>'line_id'=ln->>'line_id' AND value->>'case_id'=member->>'case_id';
   IF src IS NULL THEN RETURN false; END IF;
   subject:=(member->>'case_id')||':records.'||(src->>'source_row_id');
   FOREACH typ IN ARRAY ARRAY['required_fields','line_arithmetic','po_line_link','unit_compatibility','unit_price_vs_po'] LOOP
    IF (SELECT count(*) FROM jsonb_array_elements(p_payload->'checks') c WHERE c->>'scope'='line' AND c->>'subject'=subject AND c->>'check_type'=typ AND c->>'execution_state'='completed')<>1 THEN RETURN false; END IF;
   END LOOP;
   IF member->>'rejected_at' IS NULL THEN
    FOREACH typ IN ARRAY ARRAY['receipt_coverage','po_quantity_ceiling'] LOOP
     IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_payload->'checks') c, jsonb_array_elements(c->'participants') pt WHERE c->>'check_type'=typ AND c->>'execution_state'='completed' AND pt->>'case_id'=member->>'case_id' AND pt->>'line_id'=ln->>'line_id') THEN RETURN false; END IF;
    END LOOP;
   END IF;
  END LOOP;
 END LOOP;
 RETURN true;
END $$;

