-- Work state is independent of document security and batch business state.
CREATE TABLE app.document_normalizations (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 organization_id uuid NOT NULL,
 document_id uuid NOT NULL,
 adapter_version text NOT NULL DEFAULT 'structured-v1' CHECK(adapter_version='structured-v1'),
 schema_version text NOT NULL DEFAULT 'fixture-v0.1' CHECK(schema_version='fixture-v0.1'),
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','running','retry_wait','succeeded','failed','deferred')),
 claim_token bigint NOT NULL DEFAULT 0 CHECK(claim_token>=0),
 lease_until timestamptz,
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts>=0),
 next_attempt_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 validated_hash app.fingerprint NOT NULL,
 policy_version text NOT NULL CHECK(policy_version='evidence-v1'),
 reason text CHECK(reason IN ('invalid_mapping','unsupported_layout','extraction_deferred','normalization_resource_limit','storage_integrity','dependency_unavailable')),
 record_count integer CHECK(record_count BETWEEN 0 AND 100000),
 finding_count integer CHECK(finding_count BETWEEN 0 AND 10000000),
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(organization_id,id),
 UNIQUE(organization_id,document_id,adapter_version),
 FOREIGN KEY(organization_id,document_id) REFERENCES app.documents(organization_id,id),
 CHECK((state='running')=(lease_until IS NOT NULL)),
 CHECK(state NOT IN ('failed','retry_wait','deferred') OR reason IS NOT NULL),
 CHECK(state<>'succeeded' OR (reason IS NULL AND record_count IS NOT NULL AND finding_count IS NOT NULL)),
 CHECK(state<>'deferred' OR reason='extraction_deferred'),
 CHECK(state<>'retry_wait' OR reason='dependency_unavailable')
);
CREATE INDEX normalization_due ON app.document_normalizations(next_attempt_at,document_id) WHERE state IN ('pending','running','retry_wait');

-- Result associations preserve legacy source tables and make retries auditable.
CREATE TABLE app.normalization_sources (
 organization_id uuid NOT NULL,
 normalization_id uuid NOT NULL,
 source_record_id uuid NOT NULL,
 PRIMARY KEY(organization_id,normalization_id,source_record_id),
 FOREIGN KEY(organization_id,normalization_id) REFERENCES app.document_normalizations(organization_id,id),
 FOREIGN KEY(organization_id,source_record_id) REFERENCES app.source_records(organization_id,id)
);
CREATE TABLE app.normalization_unmapped_rows (
 id uuid PRIMARY KEY,
 organization_id uuid NOT NULL,
 normalization_id uuid NOT NULL,
 record_number integer NOT NULL CHECK(record_number BETWEEN 2 AND 100000),
 payload_raw text NOT NULL,
 fields_raw jsonb NOT NULL CHECK(jsonb_typeof(fields_raw)='object'),
 findings jsonb NOT NULL CHECK(jsonb_typeof(findings)='array'),
 UNIQUE(organization_id,id),
 UNIQUE(organization_id,normalization_id,record_number),
 FOREIGN KEY(organization_id,normalization_id) REFERENCES app.document_normalizations(organization_id,id)
);
CREATE TABLE app.normalized_invoice_headers (
 id uuid PRIMARY KEY,
 organization_id uuid NOT NULL,
 normalization_id uuid NOT NULL,
 source_record_id uuid NOT NULL,
 invoice_number app.source_id,
 supplier_id app.source_id,
 supplier_name app.short_text,
 remit_to_address app.short_text,
 po_number app.source_id,
 invoice_date date,
 currency text COLLATE "C",
 tax app.amount,
 shipping app.amount,
 discount app.amount,
 invoice_total app.amount,
 classifications jsonb NOT NULL CHECK(jsonb_typeof(classifications)='object'),
 UNIQUE(organization_id,id),
 UNIQUE(organization_id,normalization_id,source_record_id),
 FOREIGN KEY(organization_id,normalization_id,source_record_id) REFERENCES app.normalization_sources(organization_id,normalization_id,source_record_id)
);
CREATE TABLE app.normalized_invoice_lines (
 id uuid PRIMARY KEY,
 organization_id uuid NOT NULL,
 invoice_header_id uuid NOT NULL,
 source_row_id uuid NOT NULL,
 line_number integer CHECK(line_number BETWEEN 1 AND 2147483647),
 po_line_number integer CHECK(po_line_number BETWEEN 1 AND 2147483647),
 item_code app.source_id,
 quantity app.qty,
 unit text COLLATE "C",
 unit_price app.price,
 line_amount app.amount,
 classifications jsonb NOT NULL CHECK(jsonb_typeof(classifications)='object'),
 UNIQUE(organization_id,id),
 UNIQUE(organization_id,invoice_header_id,source_row_id),
 FOREIGN KEY(organization_id,invoice_header_id) REFERENCES app.normalized_invoice_headers(organization_id,id),
 FOREIGN KEY(organization_id,source_row_id) REFERENCES app.source_rows(organization_id,id)
);
CREATE TABLE app.normalization_email_metadata (
 organization_id uuid NOT NULL,
 normalization_id uuid NOT NULL,
 email_version_id uuid NOT NULL,
 headers_raw jsonb NOT NULL CHECK(jsonb_typeof(headers_raw)='array'),
 sender_address text,
 sent_at timestamptz,
 findings jsonb NOT NULL CHECK(jsonb_typeof(findings)='array'),
 PRIMARY KEY(organization_id,normalization_id,email_version_id),
 FOREIGN KEY(organization_id,normalization_id) REFERENCES app.document_normalizations(organization_id,id),
 FOREIGN KEY(organization_id,email_version_id) REFERENCES app.email_versions(organization_id,id)
);
CREATE TABLE app.normalization_references (
 id uuid PRIMARY KEY,
 organization_id uuid NOT NULL,
 normalization_id uuid NOT NULL,
 occurrence_id uuid NOT NULL,
 document_id uuid NOT NULL,
 source_row_id uuid,
 unmapped_row_id uuid,
 field_path text NOT NULL CHECK(length(field_path) BETWEEN 1 AND 256),
 location jsonb NOT NULL CHECK(jsonb_typeof(location)='object' AND location->>'kind' IN ('csv','eml')),
 text_raw text NOT NULL,
 text_normalized text,
 FOREIGN KEY(organization_id,normalization_id) REFERENCES app.document_normalizations(organization_id,id),
 FOREIGN KEY(organization_id,document_id) REFERENCES app.documents(organization_id,id),
 FOREIGN KEY(organization_id,occurrence_id) REFERENCES app.ingestion_occurrences(organization_id,id),
 FOREIGN KEY(organization_id,source_row_id) REFERENCES app.source_rows(organization_id,id),
 FOREIGN KEY(organization_id,unmapped_row_id) REFERENCES app.normalization_unmapped_rows(organization_id,id),
 CHECK(num_nonnulls(source_row_id,unmapped_row_id)<=1)
);

DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['document_normalizations','normalization_sources','normalization_unmapped_rows','normalized_invoice_headers','normalized_invoice_lines','normalization_email_metadata','normalization_references'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING (true) WITH CHECK (true)',t);
  EXECUTE format('CREATE POLICY owner_read ON app.%I FOR SELECT TO xs_app USING (app.member_access(organization_id))',t);
  EXECUTE format('GRANT SELECT ON app.%I TO xs_app',t);
  EXECUTE format('GRANT SELECT,INSERT ON app.%I TO xs_gate',t);
  IF t<>'document_normalizations' THEN
   EXECUTE format('CREATE TRIGGER immutable_normalization BEFORE UPDATE OR DELETE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite()',t);
  END IF;
 END LOOP;
END $$;
GRANT UPDATE ON app.document_normalizations TO xs_gate;
