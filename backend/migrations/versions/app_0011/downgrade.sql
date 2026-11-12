DROP FUNCTION app.intake_provenance_ready(uuid);
DROP TRIGGER intake_audit_allowlist ON app.audit_events;
DROP TRIGGER intake_audit_publish ON app.audit_events;
DROP TRIGGER intake_reference_publish ON app.normalization_references;
DROP FUNCTION app.intake_audit_metadata();
DROP FUNCTION app.intake_audit_insert();
DROP FUNCTION app.intake_reference_insert();
DROP FUNCTION app.record_intake_event(uuid,boolean);
DROP FUNCTION app.record_intake_provenance(uuid,uuid);
DROP POLICY intake_audit_read ON app.audit_events;
REVOKE SELECT ON app.audit_events FROM xs_app;
DROP TABLE app.intake_event_context;
ALTER TABLE app.field_provenance DISABLE TRIGGER immutable_field_provenance;
GRANT DELETE ON app.field_provenance TO xs_gate;
SET LOCAL ROLE xs_gate;
DELETE FROM app.field_provenance WHERE normalization_reference_id IS NOT NULL;
SET LOCAL ROLE xs_app_owner;
REVOKE DELETE,INSERT ON app.field_provenance FROM xs_gate;
ALTER TABLE app.field_provenance ENABLE TRIGGER immutable_field_provenance;
DROP INDEX app.intake_provenance_page;
ALTER TABLE app.field_provenance DROP CONSTRAINT intake_provenance_shape;
DO $$ DECLARE r record; BEGIN
 FOR r IN SELECT conname FROM pg_constraint WHERE conrelid='app.field_provenance'::regclass AND contype='c' AND pg_get_constraintdef(oid) LIKE '%normalization_reference_id%' LOOP
 EXECUTE format('ALTER TABLE app.field_provenance DROP CONSTRAINT %I',r.conname); END LOOP;
END $$;
ALTER TABLE app.field_provenance
 DROP COLUMN normalization_reference_id,DROP COLUMN normalization_id,DROP COLUMN adapter_version,
 DROP COLUMN schema_version,DROP COLUMN method_version,DROP COLUMN source_processed_at;
-- Original names and expressions are restored by the revision runner.

ALTER TABLE app.normalization_references DROP CONSTRAINT normalization_reference_tenant;
