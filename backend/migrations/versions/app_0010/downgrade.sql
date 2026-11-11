-- Only called by the revision's disposable-target guard. No legacy row changes.
-- Capture exactly this revision's generated sources before removing associations.
SET LOCAL ROLE xs_gate;
CREATE TEMP TABLE normalization_rollback_sources ON COMMIT DROP AS
SELECT DISTINCT organization_id,source_record_id FROM app.normalization_sources;
GRANT SELECT ON pg_temp.normalization_rollback_sources TO xs_app_owner;
SET LOCAL ROLE xs_app_owner;
DROP FUNCTION app.publish_normalization(uuid,uuid,bigint);
DROP POLICY gate_normalization_lock ON app.intake_operations;
REVOKE UPDATE(id) ON app.intake_operations FROM xs_gate;
REVOKE INSERT ON app.source_records,app.source_rows,app.source_findings,app.supplier_versions,app.purchase_order_versions,app.purchase_order_line_versions,app.receipt_line_versions,app.email_versions FROM xs_gate;
DROP FUNCTION app.fail_normalization(uuid,uuid,bigint,text);
DROP FUNCTION app.renew_normalization(uuid,uuid,bigint);
DROP FUNCTION app.normalization_descriptor(uuid,uuid,bigint);
DROP FUNCTION app.claim_normalization();
DROP TABLE app.normalization_references;
DROP TABLE app.normalization_email_metadata;
DROP TABLE app.normalized_invoice_lines;
DROP TABLE app.normalized_invoice_headers;
DROP TABLE app.normalization_unmapped_rows;
DROP TABLE app.normalization_sources;
-- Existing source tables are immutable in normal operation. Within this
-- guarded administrative transaction only, remove revision-owned output.
-- Foreign keys stay active: downstream use refuses the entire downgrade.
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['source_records','source_rows','source_findings','supplier_versions','purchase_order_versions','purchase_order_line_versions','receipt_line_versions','email_versions'] LOOP
  EXECUTE format('ALTER TABLE app.%I DISABLE TRIGGER %I',t,'immutable_'||t);
  EXECUTE format('GRANT DELETE ON app.%I TO xs_gate',t);
 END LOOP;
END $$;
SET LOCAL ROLE xs_gate;
DELETE FROM app.purchase_order_line_versions x USING app.source_rows r,pg_temp.normalization_rollback_sources s
WHERE x.organization_id=r.organization_id AND x.source_row_id=r.id AND r.organization_id=s.organization_id AND r.source_record_id=s.source_record_id;
DELETE FROM app.receipt_line_versions x USING app.source_rows r,pg_temp.normalization_rollback_sources s
WHERE x.organization_id=r.organization_id AND x.source_row_id=r.id AND r.organization_id=s.organization_id AND r.source_record_id=s.source_record_id;
DELETE FROM app.source_findings x USING app.source_rows r,pg_temp.normalization_rollback_sources s
WHERE x.organization_id=r.organization_id AND x.source_row_id=r.id AND r.organization_id=s.organization_id AND r.source_record_id=s.source_record_id;
DELETE FROM app.supplier_versions x USING pg_temp.normalization_rollback_sources s WHERE x.organization_id=s.organization_id AND x.source_record_id=s.source_record_id;
DELETE FROM app.purchase_order_versions x USING pg_temp.normalization_rollback_sources s WHERE x.organization_id=s.organization_id AND x.source_record_id=s.source_record_id;
DELETE FROM app.email_versions x USING pg_temp.normalization_rollback_sources s WHERE x.organization_id=s.organization_id AND x.source_record_id=s.source_record_id;
DELETE FROM app.source_rows x USING pg_temp.normalization_rollback_sources s WHERE x.organization_id=s.organization_id AND x.source_record_id=s.source_record_id;
DELETE FROM app.source_records x USING pg_temp.normalization_rollback_sources s WHERE x.organization_id=s.organization_id AND x.id=s.source_record_id;
SET LOCAL ROLE xs_app_owner;
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['source_records','source_rows','source_findings','supplier_versions','purchase_order_versions','purchase_order_line_versions','receipt_line_versions','email_versions'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE TRIGGER %I',t,'immutable_'||t);
  EXECUTE format('REVOKE DELETE ON app.%I FROM xs_gate',t);
 END LOOP;
END $$;
DROP TABLE app.document_normalizations;
