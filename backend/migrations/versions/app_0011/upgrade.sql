ALTER TABLE app.normalization_references ADD CONSTRAINT normalization_reference_tenant UNIQUE(organization_id,id);
-- Extend targets without relaxing pre-existing producers' location contracts.
ALTER TABLE app.field_provenance
 ADD COLUMN normalization_reference_id uuid,
 ADD COLUMN normalization_id uuid,
 ADD COLUMN adapter_version text,
 ADD COLUMN schema_version text,
 ADD COLUMN method_version text,
 ADD COLUMN source_processed_at timestamptz,
 ADD CONSTRAINT intake_reference_fk FOREIGN KEY(organization_id,normalization_reference_id) REFERENCES app.normalization_references(organization_id,id),
 ADD CONSTRAINT intake_normalization_fk FOREIGN KEY(organization_id,normalization_id) REFERENCES app.document_normalizations(organization_id,id),
 ADD CONSTRAINT intake_reference_unique UNIQUE(organization_id,normalization_reference_id);
-- Locate old unnamed checks by definition, preserving their exact predicates.
DO $$ DECLARE r record; BEGIN
 FOR r IN SELECT conname,pg_get_constraintdef(oid) AS def FROM pg_constraint
 WHERE conrelid='app.field_provenance'::regclass AND contype='c' LOOP
  IF r.def LIKE '%num_nonnulls%' OR r.def LIKE '%location_kind =%' THEN
   EXECUTE format('ALTER TABLE app.field_provenance DROP CONSTRAINT %I',r.conname);
   EXECUTE format('ALTER TABLE app.field_provenance ADD CONSTRAINT %I CHECK (normalization_reference_id IS NOT NULL OR (%s))',r.conname,substring(r.def FROM 8 FOR length(r.def)-8));
  END IF;
 END LOOP;
END $$;
ALTER TABLE app.field_provenance ADD CONSTRAINT intake_provenance_shape CHECK (
 normalization_reference_id IS NULL OR (
 normalization_id IS NOT NULL AND document_id IS NOT NULL AND adapter_version IS NOT NULL
 AND schema_version IS NOT NULL AND method_version='1' AND method='deterministic_adapter'
 AND uncertainty='{"status":"not_applicable"}'::jsonb AND text_raw IS NOT NULL
 AND case_revision_id IS NULL AND line_revision_id IS NULL AND evidence_link_id IS NULL
 AND check_result_id IS NULL AND shared_check_id IS NULL AND snapshot_id IS NULL AND rule_set_id IS NULL
 AND ((location_kind='csv' AND record_number>0 AND column_name IS NOT NULL)
 OR (location_kind='eml_header' AND header_name IS NOT NULL AND char_start>=0 AND char_end>=char_start)
 OR (location_kind='eml_body' AND char_start>=0 AND char_end>=char_start))) IS TRUE);
CREATE INDEX intake_provenance_page ON app.field_provenance(organization_id,document_id,created_at,id) WHERE normalization_reference_id IS NOT NULL;

CREATE TABLE app.intake_event_context (
 event_id uuid PRIMARY KEY REFERENCES app.audit_events(id),
 organization_id uuid NOT NULL REFERENCES app.organizations(id),
 batch_id uuid,
 occurrence_id uuid,
 document_id uuid,
 normalization_id uuid,
 claim_token bigint CHECK(claim_token>0),
 request_id uuid,
 client_id uuid,
 upload_session_id uuid,
 context_quality text NOT NULL CHECK(context_quality IN ('current','legacy_unknown')),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(organization_id,event_id),
 FOREIGN KEY(organization_id,batch_id) REFERENCES app.batches(organization_id,id),
 FOREIGN KEY(organization_id,occurrence_id) REFERENCES app.ingestion_occurrences(organization_id,id),
 FOREIGN KEY(organization_id,document_id) REFERENCES app.documents(organization_id,id),
 FOREIGN KEY(organization_id,normalization_id) REFERENCES app.document_normalizations(organization_id,id),
 FOREIGN KEY(organization_id,request_id) REFERENCES app.upload_requests(organization_id,id),
 FOREIGN KEY(organization_id,client_id) REFERENCES app.clients(organization_id,id),
 FOREIGN KEY(organization_id,upload_session_id) REFERENCES app.upload_sessions(organization_id,id)
);
CREATE INDEX intake_event_batch ON app.intake_event_context(organization_id,batch_id,created_at,event_id);
ALTER TABLE app.intake_event_context ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.intake_event_context FORCE ROW LEVEL SECURITY;
CREATE POLICY owner_read ON app.intake_event_context FOR SELECT TO xs_app USING(app.member_access(organization_id));
CREATE POLICY gate_access ON app.intake_event_context TO xs_gate USING(true) WITH CHECK(true);
GRANT SELECT ON app.intake_event_context TO xs_app;
GRANT SELECT,INSERT ON app.intake_event_context TO xs_gate;
CREATE TRIGGER immutable_intake_event_context BEFORE UPDATE OR DELETE ON app.intake_event_context FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();
GRANT INSERT ON app.field_provenance TO xs_gate;

-- A single mapping function is shared by live reference publication and explicit adoption.
CREATE FUNCTION app.record_intake_provenance(p_org uuid,p_ref uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 INSERT INTO app.field_provenance(id,organization_id,normalization_reference_id,normalization_id,
 document_id,source_row_id,field_path,location_kind,record_number,column_name,header_name,char_start,char_end,
 text_raw,text_normalized,method,uncertainty,adapter_version,schema_version,method_version,source_processed_at)
 SELECT gen_random_uuid(),r.organization_id,r.id,r.normalization_id,r.document_id,r.source_row_id,r.field_path,
 CASE WHEN r.location->>'kind'='csv' THEN 'csv' WHEN r.location->>'part'='header' THEN 'eml_header' ELSE 'eml_body' END,
 (r.location->>'record')::integer,r.location->>'column',r.location->>'header_name',
 (r.location->>'start')::integer,(r.location->>'end')::integer,r.text_raw,r.text_normalized,
 'deterministic_adapter','{"status":"not_applicable"}',n.adapter_version,n.schema_version,'1',
 CASE WHEN n.state='succeeded' THEN n.updated_at ELSE clock_timestamp() END
 FROM app.normalization_references r JOIN app.document_normalizations n ON n.organization_id=r.organization_id AND n.id=r.normalization_id
 WHERE r.organization_id=p_org AND r.id=p_ref
 ON CONFLICT(organization_id,normalization_reference_id) DO NOTHING;
END $$;
ALTER FUNCTION app.record_intake_provenance(uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.record_intake_provenance(uuid,uuid) FROM PUBLIC;
CREATE FUNCTION app.intake_reference_insert() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN PERFORM app.record_intake_provenance(NEW.organization_id,NEW.id); RETURN NEW; END $$;
ALTER FUNCTION app.intake_reference_insert() OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.intake_reference_insert() FROM PUBLIC;
CREATE TRIGGER intake_reference_publish AFTER INSERT ON app.normalization_references FOR EACH ROW EXECUTE FUNCTION app.intake_reference_insert();

-- Audit insertion is already restricted by actor and producer capabilities.
CREATE FUNCTION app.record_intake_event(p_event uuid,p_legacy boolean DEFAULT false) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE e app.audit_events; d app.documents; o app.ingestion_occurrences; req app.upload_requests; n uuid; token bigint;
BEGIN
 SELECT * INTO e FROM app.audit_events WHERE id=p_event;
 IF e.organization_id IS NULL OR e.event_type NOT IN ('intake_admitted','intake_cleanup','validation_claimed','validation_succeeded','validation_failed','validation_retry_wait','normalization_claimed','normalization_succeeded','normalization_failed','normalization_retry_wait','normalization_deferred','submission_finalized') THEN RETURN; END IF;
 IF e.metadata ? 'document_id' THEN
  SELECT * INTO d FROM app.documents WHERE organization_id=e.organization_id AND id=(e.metadata->>'document_id')::uuid;
  SELECT * INTO o FROM app.ingestion_occurrences WHERE organization_id=e.organization_id AND id=d.occurrence_id;
 ELSIF e.metadata ? 'occurrence_id' THEN
  SELECT * INTO o FROM app.ingestion_occurrences WHERE organization_id=e.organization_id AND id=(e.metadata->>'occurrence_id')::uuid;
 END IF;
 IF o.request_id IS NOT NULL THEN SELECT * INTO req FROM app.upload_requests WHERE organization_id=e.organization_id AND id=o.request_id; END IF;
 IF req.id IS NULL AND e.upload_session_id IS NOT NULL THEN
  SELECT r.* INTO req FROM app.upload_sessions us JOIN app.upload_requests r ON r.organization_id=us.organization_id AND r.id=us.request_id WHERE us.organization_id=e.organization_id AND us.id=e.upload_session_id;
 END IF;
 IF d.id IS NOT NULL THEN
  IF e.event_type LIKE 'normalization_%' THEN
   SELECT id,CASE WHEN p_legacy THEN NULL ELSE claim_token END INTO n,token FROM app.document_normalizations WHERE organization_id=e.organization_id AND document_id=d.id;
  ELSIF NOT p_legacy THEN SELECT claim_token INTO token FROM app.document_validations WHERE organization_id=e.organization_id AND document_id=d.id; END IF;
 END IF;
 INSERT INTO app.intake_event_context(event_id,organization_id,batch_id,occurrence_id,document_id,normalization_id,claim_token,request_id,client_id,upload_session_id,context_quality,created_at)
 VALUES(e.id,e.organization_id,coalesce(o.batch_id,req.batch_id,(SELECT id FROM app.batches WHERE organization_id=e.organization_id AND id=nullif(e.metadata->>'batch_id','')::uuid)),o.id,d.id,n,nullif(token,0),coalesce(o.request_id,req.id),req.client_id,e.upload_session_id,
 CASE WHEN p_legacy THEN 'legacy_unknown' ELSE 'current' END,e.created_at)
 ON CONFLICT(event_id) DO NOTHING;
END $$;
ALTER FUNCTION app.record_intake_event(uuid,boolean) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.record_intake_event(uuid,boolean) FROM PUBLIC;
CREATE FUNCTION app.intake_audit_insert() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 PERFORM app.record_intake_event(NEW.id,false);
 RETURN NEW;
END $$;
ALTER FUNCTION app.intake_audit_insert() OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.intake_audit_insert() FROM PUBLIC;
CREATE TRIGGER intake_audit_publish AFTER INSERT ON app.audit_events FOR EACH ROW EXECUTE FUNCTION app.intake_audit_insert();
GRANT SELECT ON app.audit_events TO xs_gate,xs_app;
CREATE POLICY intake_audit_read ON app.audit_events FOR SELECT TO xs_app USING (
 app.member_access(organization_id) AND EXISTS(SELECT 1 FROM app.intake_event_context c WHERE c.event_id=id AND c.organization_id=audit_events.organization_id));
CREATE FUNCTION app.intake_audit_metadata() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,app AS $$
DECLARE allowed text[]; k text; v jsonb;
BEGIN
 allowed:=CASE
 WHEN NEW.event_type='intake_admitted' THEN ARRAY['occurrence_id','file_count']
 WHEN NEW.event_type='intake_cleanup' THEN ARRAY['removed','failed','batch_id']
 WHEN NEW.event_type LIKE 'validation_%' THEN ARRAY['document_id','claim_token','reason']
 WHEN NEW.event_type LIKE 'normalization_%' THEN ARRAY['document_id','claim_token','reason','records','findings']
 ELSE NULL END;
 IF allowed IS NOT NULL AND (jsonb_typeof(NEW.metadata)<>'object' OR EXISTS(SELECT 1 FROM jsonb_object_keys(NEW.metadata) AS keys(name) WHERE NOT keys.name=ANY(allowed))) THEN
 RAISE EXCEPTION 'invalid audit metadata' USING ERRCODE='22023'; END IF;
 IF allowed IS NOT NULL THEN
  FOR k,v IN SELECT * FROM jsonb_each(NEW.metadata) LOOP
   IF k IN ('document_id','occurrence_id','batch_id') THEN
    IF jsonb_typeof(v)<>'string' OR (v#>>'{}') !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' THEN RAISE EXCEPTION 'invalid audit identity' USING ERRCODE='22023'; END IF;
   ELSIF k='reason' THEN
    IF v<>'null'::jsonb AND (jsonb_typeof(v)<>'string' OR (v#>>'{}') NOT IN ('empty_file','type_mismatch','malformed_content','unsupported_content','unsafe_content','malware_detected','validation_resource_limit','storage_integrity','scanner_unavailable','scanner_error','invalid_mapping','unsupported_layout','extraction_deferred','normalization_resource_limit','dependency_unavailable')) THEN RAISE EXCEPTION 'invalid audit reason' USING ERRCODE='22023'; END IF;
   ELSE
    IF jsonb_typeof(v)<>'number' OR (v#>>'{}') !~ '^[0-9]{1,12}$' THEN RAISE EXCEPTION 'invalid audit count' USING ERRCODE='22023'; END IF;
   END IF;
  END LOOP;
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION app.intake_audit_metadata() FROM PUBLIC;
CREATE TRIGGER intake_audit_allowlist BEFORE INSERT ON app.audit_events FOR EACH ROW EXECUTE FUNCTION app.intake_audit_metadata();

CREATE FUNCTION app.intake_provenance_ready(p_org uuid) RETURNS boolean
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF NOT app.member_access(p_org) THEN RETURN false; END IF;
 RETURN NOT EXISTS(
  SELECT 1 FROM app.normalization_references r WHERE r.organization_id=p_org AND NOT EXISTS(
   SELECT 1 FROM app.field_provenance f WHERE f.organization_id=r.organization_id AND f.normalization_reference_id=r.id))
 AND NOT EXISTS(
  SELECT 1 FROM app.audit_events e WHERE e.organization_id=p_org
  AND e.event_type IN ('intake_admitted','intake_cleanup','validation_claimed','validation_succeeded','validation_failed','validation_retry_wait','normalization_claimed','normalization_succeeded','normalization_failed','normalization_retry_wait','normalization_deferred','submission_finalized')
  AND NOT EXISTS(SELECT 1 FROM app.intake_event_context x WHERE x.organization_id=e.organization_id AND x.event_id=e.id));
END $$;
ALTER FUNCTION app.intake_provenance_ready(uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.intake_provenance_ready(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.intake_provenance_ready(uuid) TO xs_app;
