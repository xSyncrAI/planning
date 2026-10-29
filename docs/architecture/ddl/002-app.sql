-- Reference application schema, PostgreSQL 18. All FK deletes default to NO ACTION.

SET ROLE xs_app_owner;

CREATE DOMAIN app.qty AS NUMERIC CONSTRAINT qty_exact CHECK (VALUE NOT IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND abs(VALUE) < 1e12::numeric AND VALUE = trunc(VALUE,3));

CREATE DOMAIN app.price AS NUMERIC CONSTRAINT price_exact CHECK (VALUE NOT IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND abs(VALUE) < 1e12::numeric AND VALUE = trunc(VALUE,4));

CREATE DOMAIN app.amount AS NUMERIC CONSTRAINT amount_exact CHECK (VALUE NOT IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND abs(VALUE) < 1e16::numeric AND VALUE = trunc(VALUE,2));

CREATE DOMAIN app.source_id AS text COLLATE "C" CHECK (length(VALUE) BETWEEN 1 AND 256 AND VALUE ~ '^[A-Za-z0-9_./-]+$');

CREATE DOMAIN app.short_text AS text CHECK (length(VALUE)<=4096);

CREATE DOMAIN app.fingerprint AS text CHECK (VALUE ~ '^[0-9a-f]{64}$');

CREATE TABLE app.users (
    id uuid PRIMARY KEY,
    email_display text NOT NULL,
    email_key text COLLATE "C" NOT NULL UNIQUE CHECK (email_key=lower(btrim(email_key)) AND length(email_key) BETWEEN 3 AND 320),
    display_name app.short_text NOT NULL,
    verified_at timestamptz,
    disabled_at timestamptz,
    credential_version bigint NOT NULL DEFAULT 1 CHECK (credential_version>0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE app.organizations (
    id uuid PRIMARY KEY,
    name app.short_text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE app.memberships (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    user_id uuid NOT NULL REFERENCES app.users(id),
    role text NOT NULL CHECK (role IN ('owner','reviewer','viewer')),
    revoked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    UNIQUE (organization_id,user_id)
);

CREATE TABLE app.user_credentials (
    id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES app.users(id),
    kind text NOT NULL CHECK (kind IN ('password','provider')),
    password_hash text,
    provider text,
    provider_subject text,
    version bigint NOT NULL CHECK (version>0),
    CHECK ((kind='password' AND password_hash IS NOT NULL AND provider IS NULL AND provider_subject IS NULL) OR (kind='provider' AND password_hash IS NULL AND provider IS NOT NULL AND provider_subject IS NOT NULL)),
    UNIQUE (user_id,kind),
    UNIQUE (provider,provider_subject),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE app.owner_sessions (
    id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES app.users(id),
    secret_digest bytea NOT NULL UNIQUE CHECK (octet_length(secret_digest)=32),
    credential_version bigint NOT NULL CHECK (credential_version>0),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    CHECK (expires_at>created_at),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE app.account_tokens (
    id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES app.users(id),
    purpose text NOT NULL CHECK (purpose IN ('verify_email','reset_password')),
    secret_digest bytea NOT NULL UNIQUE CHECK (octet_length(secret_digest)=32),
    expires_at timestamptz NOT NULL,
    consumed_at timestamptz,
    CHECK (expires_at>created_at),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE app.batches (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    name app.short_text NOT NULL,
    state text NOT NULL DEFAULT 'staging' CHECK (state IN ('staging','ready','analyzing','failed')),
    context_version bigint NOT NULL DEFAULT 1 CHECK (context_version>0),
    created_by uuid NOT NULL REFERENCES app.users(id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id)
);

CREATE TABLE app.clients (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    name app.short_text NOT NULL,
    email text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id)
);

CREATE TABLE app.upload_requests (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    batch_id uuid NOT NULL,
    client_id uuid NOT NULL,
    created_by uuid NOT NULL REFERENCES app.users(id),
    destination_email text NOT NULL,
    secret_digest bytea NOT NULL UNIQUE CHECK (octet_length(secret_digest)=32),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    submitted_at timestamptz,
    failed_attempts integer NOT NULL DEFAULT 0 CHECK (failed_attempts BETWEEN 0 AND 5),
    code_generation integer NOT NULL DEFAULT 0 CHECK (code_generation>=0),
    last_sent_at timestamptz,
    CHECK (expires_at>created_at),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,batch_id) REFERENCES app.batches(organization_id,id),
    FOREIGN KEY (organization_id,client_id) REFERENCES app.clients(organization_id,id),
    UNIQUE (organization_id,batch_id,id)
);

CREATE TABLE app.upload_challenges (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    request_id uuid NOT NULL,
    generation integer NOT NULL CHECK (generation>0),
    code_verifier bytea NOT NULL CHECK (octet_length(code_verifier)=32),
    key_version text NOT NULL,
    expires_at timestamptz NOT NULL,
    consumed_at timestamptz,
    CHECK (expires_at>created_at),
    UNIQUE (organization_id,request_id,generation),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,request_id) REFERENCES app.upload_requests(organization_id,id)
);

CREATE TABLE app.upload_sessions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    request_id uuid NOT NULL,
    secret_digest bytea NOT NULL UNIQUE CHECK (octet_length(secret_digest)=32),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    CHECK (expires_at>created_at),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,request_id) REFERENCES app.upload_requests(organization_id,id),
    UNIQUE (organization_id,request_id,id)
);

CREATE TABLE app.mail_throttle_events (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    request_id uuid NOT NULL,
    recipient_digest bytea NOT NULL,
    ip_digest bytea NOT NULL,
    event_kind text NOT NULL CHECK (event_kind IN ('code_send','verify_failure','login_failure','recovery')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,request_id) REFERENCES app.upload_requests(organization_id,id)
);

CREATE TABLE app.ingestion_occurrences (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    batch_id uuid NOT NULL,
    intake_scope text NOT NULL,
    idempotency_key text NOT NULL,
    payload_fingerprint app.fingerprint NOT NULL,
    request_id uuid,
    UNIQUE (organization_id,intake_scope,idempotency_key),
    UNIQUE (organization_id,batch_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,batch_id) REFERENCES app.batches(organization_id,id),
    FOREIGN KEY (organization_id,batch_id,request_id) REFERENCES app.upload_requests(organization_id,batch_id,id)
);

CREATE TABLE app.documents (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    occurrence_id uuid NOT NULL,
    storage_key text NOT NULL UNIQUE,
    filename app.short_text NOT NULL,
    content_hash app.fingerprint,
    media_type text,
    byte_count bigint NOT NULL CHECK (byte_count>=0),
    state text NOT NULL CHECK (state IN ('staged','quarantined','validated','failed','finalized')),
    failure_code text,
    cleanup_after timestamptz,
    finalized_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,occurrence_id) REFERENCES app.ingestion_occurrences(organization_id,id)
);

CREATE TABLE app.client_submissions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    request_id uuid NOT NULL,
    session_id uuid NOT NULL,
    idempotency_key text NOT NULL,
    payload_fingerprint app.fingerprint NOT NULL,
    file_count integer NOT NULL CHECK (file_count BETWEEN 1 AND 10),
    UNIQUE (organization_id,request_id),
    UNIQUE (organization_id,request_id,idempotency_key),
    UNIQUE (organization_id,request_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,request_id) REFERENCES app.upload_requests(organization_id,id),
    FOREIGN KEY (organization_id,request_id,session_id) REFERENCES app.upload_sessions(organization_id,request_id,id)
);

CREATE TABLE app.submission_files (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    request_id uuid NOT NULL,
    submission_id uuid NOT NULL,
    document_id uuid NOT NULL,
    UNIQUE (organization_id,document_id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,request_id) REFERENCES app.upload_requests(organization_id,id),
    FOREIGN KEY (organization_id,document_id) REFERENCES app.documents(organization_id,id),
    FOREIGN KEY (organization_id,request_id,submission_id) REFERENCES app.client_submissions(organization_id,request_id,id)
);

CREATE TABLE app.source_records (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    document_id uuid NOT NULL,
    record_kind text NOT NULL CHECK (record_kind IN ('invoice','supplier','po','receipt','email')),
    source_record_id text COLLATE "C" NOT NULL,
    schema_version text NOT NULL,
    UNIQUE (organization_id,document_id,source_record_id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,document_id) REFERENCES app.documents(organization_id,id)
);

CREATE TABLE app.source_rows (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    source_record_id uuid NOT NULL,
    record_number integer NOT NULL CHECK (record_number>0),
    claimed_line_number text,
    payload_raw text NOT NULL,
    fields_raw jsonb NOT NULL CHECK (jsonb_typeof(fields_raw)='object'),
    UNIQUE (organization_id,source_record_id,record_number),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,source_record_id) REFERENCES app.source_records(organization_id,id)
);

CREATE TABLE app.source_findings (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    source_row_id uuid NOT NULL,
    field_path text,
    category text NOT NULL CHECK (category IN ('input','unsupported','structure')),
    code text NOT NULL,
    raw_value text,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,source_row_id) REFERENCES app.source_rows(organization_id,id)
);

CREATE TABLE app.supplier_versions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    source_record_id uuid NOT NULL,
    schema_version text NOT NULL,
    classifications jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(classifications)='object'),
    supplier_id app.source_id,
    supplier_name app.short_text,
    email_domain app.short_text,
    remit_to_address app.short_text,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,source_record_id) REFERENCES app.source_records(organization_id,id)
);

CREATE TABLE app.purchase_order_versions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    source_record_id uuid NOT NULL,
    schema_version text NOT NULL,
    classifications jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(classifications)='object'),
    po_number app.source_id,
    supplier_id app.source_id,
    po_date date,
    currency text COLLATE "C",
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,source_record_id) REFERENCES app.source_records(organization_id,id)
);

CREATE TABLE app.purchase_order_line_versions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    po_version_id uuid NOT NULL,
    source_row_id uuid NOT NULL,
    po_line_number integer,
    item_code app.source_id,
    description app.short_text,
    ordered_quantity app.qty,
    unit text COLLATE "C",
    unit_price app.price,
    classifications jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,po_version_id) REFERENCES app.purchase_order_versions(organization_id,id),
    FOREIGN KEY (organization_id,source_row_id) REFERENCES app.source_rows(organization_id,id)
);

CREATE TABLE app.receipt_line_versions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    source_row_id uuid NOT NULL,
    receipt_id app.source_id,
    receipt_line_id integer,
    receipt_date date,
    supplier_id app.source_id,
    po_number app.source_id,
    po_line_number integer,
    item_code app.source_id,
    received_quantity app.qty,
    unit text COLLATE "C",
    classifications jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,source_row_id) REFERENCES app.source_rows(organization_id,id)
);

CREATE TABLE app.email_versions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    source_record_id uuid NOT NULL,
    schema_version text NOT NULL,
    classifications jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(classifications)='object'),
    sender_raw text,
    date_raw text,
    message_id_raw text,
    recipient_raw text,
    subject_raw text,
    body_canonical text NOT NULL,
    normalization_version text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,source_record_id) REFERENCES app.source_records(organization_id,id)
);

CREATE TABLE app.cases (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    batch_id uuid NOT NULL,
    source_record_id uuid NOT NULL,
    business_pack_id text NOT NULL,
    pack_version text NOT NULL,
    input_revision bigint NOT NULL DEFAULT 1 CHECK (input_revision>0),
    version bigint NOT NULL DEFAULT 1 CHECK (version>0),
    processing text NOT NULL DEFAULT 'not_started' CHECK (processing IN ('not_started','queued','running','completed','failed')),
    last_accepted_outcome text CHECK (last_accepted_outcome IN ('pending','awaiting_review','auto_cleared','human_resolved')),
    rejected_at timestamptz,
    accepted_is_stale boolean NOT NULL DEFAULT false,
    active_request_id uuid,
    accepted_result_id uuid,
    confirmed_supplier_version_id uuid,
    UNIQUE (organization_id,source_record_id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,batch_id) REFERENCES app.batches(organization_id,id),
    FOREIGN KEY (organization_id,source_record_id) REFERENCES app.source_records(organization_id,id),
    FOREIGN KEY (organization_id,confirmed_supplier_version_id) REFERENCES app.supplier_versions(organization_id,id),
    UNIQUE (organization_id,batch_id,id)
);

CREATE TABLE app.case_revisions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    revision bigint NOT NULL CHECK (revision>0),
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
    classifications jsonb NOT NULL DEFAULT '{}'::jsonb,
    changed_by uuid REFERENCES app.users(id),
    correction_reason text,
    UNIQUE (organization_id,case_id,revision),
    UNIQUE (organization_id,case_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id) REFERENCES app.cases(organization_id,id)
);

CREATE TABLE app.case_lines (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    source_row_id uuid NOT NULL,
    UNIQUE (organization_id,case_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id) REFERENCES app.cases(organization_id,id),
    FOREIGN KEY (organization_id,source_row_id) REFERENCES app.source_rows(organization_id,id)
);

CREATE TABLE app.case_line_revisions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    case_revision_id uuid NOT NULL,
    line_id uuid NOT NULL,
    line_number integer,
    po_line_number integer,
    item_code app.source_id,
    quantity app.qty,
    unit text COLLATE "C",
    unit_price app.price,
    line_amount app.amount,
    classifications jsonb NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (organization_id,case_revision_id,line_id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id,case_revision_id) REFERENCES app.case_revisions(organization_id,case_id,id),
    FOREIGN KEY (organization_id,case_id,line_id) REFERENCES app.case_lines(organization_id,case_id,id)
);

CREATE TABLE app.evidence_links (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    line_id uuid,
    supplier_version_id uuid,
    po_version_id uuid,
    po_line_version_id uuid,
    receipt_version_id uuid,
    email_version_id uuid,
    state text NOT NULL CHECK (state IN ('candidate','confirmed','rejected')),
    method text NOT NULL,
    confirmed_by uuid REFERENCES app.users(id),
    uncertainty jsonb,
    CHECK (num_nonnulls(supplier_version_id,po_version_id,po_line_version_id,receipt_version_id,email_version_id)=1),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id) REFERENCES app.cases(organization_id,id),
    FOREIGN KEY (organization_id,supplier_version_id) REFERENCES app.supplier_versions(organization_id,id),
    FOREIGN KEY (organization_id,po_version_id) REFERENCES app.purchase_order_versions(organization_id,id),
    FOREIGN KEY (organization_id,po_line_version_id) REFERENCES app.purchase_order_line_versions(organization_id,id),
    FOREIGN KEY (organization_id,receipt_version_id) REFERENCES app.receipt_line_versions(organization_id,id),
    FOREIGN KEY (organization_id,email_version_id) REFERENCES app.email_versions(organization_id,id),
    FOREIGN KEY (organization_id,case_id,line_id) REFERENCES app.case_lines(organization_id,case_id,id)
);

CREATE TABLE app.rule_sets (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    business_pack_id text NOT NULL,
    pack_version text NOT NULL,
    rule_version text NOT NULL,
    definition jsonb NOT NULL,
    UNIQUE (organization_id,business_pack_id,pack_version,rule_version),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id)
);

CREATE TABLE app.batch_snapshots (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    batch_id uuid NOT NULL,
    context_version bigint NOT NULL CHECK (context_version>0),
    schema_version text NOT NULL,
    composition jsonb NOT NULL CHECK (jsonb_typeof(composition)='object'),
    content_fingerprint app.fingerprint NOT NULL,
    UNIQUE (organization_id,batch_id,context_version),
    UNIQUE (organization_id,batch_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,batch_id) REFERENCES app.batches(organization_id,id)
);

CREATE TABLE app.snapshot_analyses (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    batch_id uuid NOT NULL,
    snapshot_id uuid NOT NULL,
    rule_set_id uuid NOT NULL,
    execution_key text NOT NULL,
    evaluator_version text NOT NULL,
    UNIQUE (organization_id,snapshot_id,execution_key),
    UNIQUE (organization_id,batch_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,rule_set_id) REFERENCES app.rule_sets(organization_id,id),
    FOREIGN KEY (organization_id,batch_id,snapshot_id) REFERENCES app.batch_snapshots(organization_id,batch_id,id)
);

CREATE TABLE app.analysis_requests (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    batch_id uuid NOT NULL,
    case_revision_id uuid NOT NULL,
    snapshot_analysis_id uuid NOT NULL,
    idempotency_key text NOT NULL,
    input_payload jsonb NOT NULL,
    input_fingerprint app.fingerprint NOT NULL,
    schema_version text NOT NULL,
    business_pack_id text NOT NULL,
    pack_version text NOT NULL,
    expected_case_version bigint NOT NULL CHECK (expected_case_version>0),
    UNIQUE (organization_id,case_id,id),
    UNIQUE (organization_id,case_id,idempotency_key),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,batch_id,case_id) REFERENCES app.cases(organization_id,batch_id,id),
    FOREIGN KEY (organization_id,case_id,case_revision_id) REFERENCES app.case_revisions(organization_id,case_id,id),
    FOREIGN KEY (organization_id,batch_id,snapshot_analysis_id) REFERENCES app.snapshot_analyses(organization_id,batch_id,id)
);

CREATE TABLE app.analysis_deliveries (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    request_id uuid NOT NULL UNIQUE,
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','submitted','imported','failed')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts>=0),
    next_attempt_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    last_error text,
    lease_token uuid,
    lease_expires_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,request_id) REFERENCES app.analysis_requests(organization_id,id)
);

CREATE TABLE app.analysis_results (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    request_id uuid NOT NULL UNIQUE,
    payload jsonb NOT NULL,
    result_fingerprint app.fingerprint NOT NULL,
    disposition text NOT NULL CHECK (disposition IN ('accepted','historical','invalid')),
    model_version text,
    prompt_version text,
    graph_version text,
    UNIQUE (organization_id,case_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id,request_id) REFERENCES app.analysis_requests(organization_id,case_id,id)
);

ALTER TABLE app.cases ADD CONSTRAINT case_active_request_fk FOREIGN KEY (organization_id,id,active_request_id) REFERENCES app.analysis_requests(organization_id,case_id,id) DEFERRABLE INITIALLY DEFERRED;

ALTER TABLE app.cases ADD CONSTRAINT case_accepted_result_fk FOREIGN KEY (organization_id,id,accepted_result_id) REFERENCES app.analysis_results(organization_id,case_id,id) DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE app.check_results (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    result_id uuid NOT NULL,
    line_id uuid,
    check_type text NOT NULL,
    execution_state text NOT NULL CHECK (execution_state IN ('not_run','pending','processing_failed','completed')),
    result text CHECK (result IN ('pass','fail','unable_to_evaluate','not_applicable')),
    reason_code text,
    compared_values jsonb NOT NULL DEFAULT '{}'::jsonb,
    CHECK ((execution_state='completed')=(result IS NOT NULL)),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id,result_id) REFERENCES app.analysis_results(organization_id,case_id,id),
    FOREIGN KEY (organization_id,case_id,line_id) REFERENCES app.case_lines(organization_id,case_id,id),
    UNIQUE NULLS NOT DISTINCT (organization_id,result_id,line_id,check_type),
    UNIQUE (organization_id,case_id,id)
);

CREATE TABLE app.po_line_check_results (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    snapshot_analysis_id uuid NOT NULL,
    po_line_key text COLLATE "C" NOT NULL,
    check_type text NOT NULL,
    execution_state text NOT NULL CHECK (execution_state IN ('not_run','pending','processing_failed','completed')),
    result text CHECK (result IN ('pass','fail','unable_to_evaluate','not_applicable')),
    reason_code text,
    compared_values jsonb NOT NULL DEFAULT '{}'::jsonb,
    CHECK ((execution_state='completed')=(result IS NOT NULL)),
    UNIQUE (organization_id,snapshot_analysis_id,po_line_key,check_type),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,snapshot_analysis_id) REFERENCES app.snapshot_analyses(organization_id,id)
);

CREATE TABLE app.check_participations (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    shared_check_id uuid NOT NULL,
    case_id uuid NOT NULL,
    line_id uuid NOT NULL,
    demand_class text NOT NULL CHECK (demand_class IN ('confirmed','potential','unbounded')),
    quantity app.qty,
    uncertainty_scope jsonb,
    CHECK ((demand_class='unbounded' AND quantity IS NULL) OR (demand_class<>'unbounded' AND quantity IS NOT NULL AND quantity>0)),
    UNIQUE (organization_id,shared_check_id,line_id,demand_class),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,shared_check_id) REFERENCES app.po_line_check_results(organization_id,id),
    FOREIGN KEY (organization_id,case_id) REFERENCES app.cases(organization_id,id),
    FOREIGN KEY (organization_id,case_id,line_id) REFERENCES app.case_lines(organization_id,case_id,id)
);

CREATE TABLE app.issues (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    line_id uuid,
    check_type text NOT NULL,
    subject_key text NOT NULL,
    category text NOT NULL CHECK (category IN ('business','input','unsupported')),
    UNIQUE (organization_id,case_id,check_type,subject_key),
    UNIQUE (organization_id,case_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id) REFERENCES app.cases(organization_id,id),
    FOREIGN KEY (organization_id,case_id,line_id) REFERENCES app.case_lines(organization_id,case_id,id)
);

CREATE TABLE app.issue_observations (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    issue_id uuid NOT NULL,
    check_result_id uuid NOT NULL,
    scope_fingerprint app.fingerprint NOT NULL,
    scope_version text NOT NULL,
    scope_content jsonb NOT NULL,
    uncertain boolean NOT NULL,
    UNIQUE (organization_id,case_id,issue_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id,issue_id) REFERENCES app.issues(organization_id,case_id,id),
    FOREIGN KEY (organization_id,case_id,check_result_id) REFERENCES app.check_results(organization_id,case_id,id)
);

CREATE TABLE app.case_decisions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    actor_id uuid NOT NULL REFERENCES app.users(id),
    kind text NOT NULL CHECK (kind IN ('resolve','reject','request_more')),
    authority_basis text NOT NULL CHECK (length(btrim(authority_basis))>0),
    rationale text NOT NULL CHECK (length(btrim(rationale))>0),
    expected_version bigint NOT NULL CHECK (expected_version>0),
    idempotency_key text NOT NULL,
    payload_fingerprint app.fingerprint NOT NULL,
    UNIQUE (organization_id,case_id,id),
    UNIQUE (organization_id,case_id,idempotency_key),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id) REFERENCES app.cases(organization_id,id)
);

CREATE TABLE app.decision_scopes (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    decision_id uuid NOT NULL,
    issue_id uuid NOT NULL,
    observation_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id,decision_id) REFERENCES app.case_decisions(organization_id,case_id,id),
    FOREIGN KEY (organization_id,case_id,issue_id,observation_id) REFERENCES app.issue_observations(organization_id,case_id,issue_id,id),
    UNIQUE (organization_id,decision_id,issue_id)
);

CREATE TABLE app.field_provenance (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    document_id uuid,
    source_row_id uuid,
    case_revision_id uuid,
    line_revision_id uuid,
    evidence_link_id uuid,
    check_result_id uuid,
    shared_check_id uuid,
    snapshot_id uuid,
    rule_set_id uuid,
    field_path text NOT NULL,
    location_kind text NOT NULL CHECK (location_kind IN ('csv','pdf','eml_header','eml_body','derived')),
    record_number integer,
    column_name text,
    page integer,
    bboxes jsonb,
    header_name text,
    char_start integer,
    char_end integer,
    text_raw text,
    text_normalized text,
    method text NOT NULL,
    uncertainty jsonb,
    CHECK (num_nonnulls(source_row_id,case_revision_id,line_revision_id,evidence_link_id,check_result_id,shared_check_id)>=1),
    CHECK (((location_kind='csv' AND document_id IS NOT NULL AND record_number>0 AND column_name IS NOT NULL AND text_raw IS NOT NULL) OR (location_kind='pdf' AND document_id IS NOT NULL AND page>0 AND text_raw IS NOT NULL) OR (location_kind='eml_header' AND document_id IS NOT NULL AND header_name IS NOT NULL AND text_raw IS NOT NULL) OR (location_kind='eml_body' AND document_id IS NOT NULL AND char_start>=0 AND char_end>char_start AND text_raw IS NOT NULL) OR (location_kind='derived' AND snapshot_id IS NOT NULL AND rule_set_id IS NOT NULL)) IS TRUE),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,document_id) REFERENCES app.documents(organization_id,id),
    FOREIGN KEY (organization_id,source_row_id) REFERENCES app.source_rows(organization_id,id),
    FOREIGN KEY (organization_id,case_revision_id) REFERENCES app.case_revisions(organization_id,id),
    FOREIGN KEY (organization_id,line_revision_id) REFERENCES app.case_line_revisions(organization_id,id),
    FOREIGN KEY (organization_id,evidence_link_id) REFERENCES app.evidence_links(organization_id,id),
    FOREIGN KEY (organization_id,check_result_id) REFERENCES app.check_results(organization_id,id),
    FOREIGN KEY (organization_id,shared_check_id) REFERENCES app.po_line_check_results(organization_id,id),
    FOREIGN KEY (organization_id,snapshot_id) REFERENCES app.batch_snapshots(organization_id,id),
    FOREIGN KEY (organization_id,rule_set_id) REFERENCES app.rule_sets(organization_id,id)
);

CREATE TABLE app.provenance_inputs (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    derived_id uuid NOT NULL,
    input_id uuid NOT NULL,
    CHECK (derived_id<>input_id),
    UNIQUE (organization_id,derived_id,input_id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,derived_id) REFERENCES app.field_provenance(organization_id,id),
    FOREIGN KEY (organization_id,input_id) REFERENCES app.field_provenance(organization_id,id)
);

CREATE TABLE app.decision_evidence (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    decision_id uuid NOT NULL,
    provenance_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,provenance_id) REFERENCES app.field_provenance(organization_id,id),
    FOREIGN KEY (organization_id,case_id,decision_id) REFERENCES app.case_decisions(organization_id,case_id,id)
);

CREATE TABLE app.case_events (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES app.organizations(id),
    case_id uuid NOT NULL,
    event_type text NOT NULL,
    actor_id uuid REFERENCES app.users(id),
    request_id uuid,
    decision_id uuid,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (organization_id,id),
    FOREIGN KEY (organization_id,case_id) REFERENCES app.cases(organization_id,id),
    FOREIGN KEY (organization_id,case_id,request_id) REFERENCES app.analysis_requests(organization_id,case_id,id),
    FOREIGN KEY (organization_id,case_id,decision_id) REFERENCES app.case_decisions(organization_id,case_id,id)
);

CREATE TABLE app.audit_events (
    id uuid PRIMARY KEY,
    organization_id uuid REFERENCES app.organizations(id),
    actor_kind text NOT NULL CHECK (actor_kind IN ('owner','client','service','anonymous')),
    user_id uuid REFERENCES app.users(id),
    upload_session_id uuid,
    service_name text,
    event_type text NOT NULL,
    correlation_id uuid NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    CHECK ((actor_kind='owner' AND user_id IS NOT NULL) OR (actor_kind='client' AND upload_session_id IS NOT NULL AND organization_id IS NOT NULL) OR (actor_kind='service' AND service_name IS NOT NULL) OR actor_kind='anonymous'),
    FOREIGN KEY (organization_id,upload_session_id) REFERENCES app.upload_sessions(organization_id,id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX case_queue ON app.cases (organization_id,last_accepted_outcome,created_at,id);

CREATE INDEX case_supplier ON app.cases (organization_id,confirmed_supplier_version_id);

CREATE INDEX case_batch ON app.cases (organization_id,batch_id);

CREATE INDEX analysis_deliveries_60_idx ON app.analysis_deliveries (next_attempt_at,id) WHERE state IN ('pending','submitted');

CREATE INDEX case_events_61_idx ON app.case_events (organization_id,case_id,created_at,id);

CREATE INDEX audit_events_62_idx ON app.audit_events (organization_id,created_at,id);

CREATE INDEX mail_throttle_events_63_idx ON app.mail_throttle_events (recipient_digest,created_at);

CREATE INDEX mail_throttle_events_64_idx ON app.mail_throttle_events (ip_digest,created_at);

CREATE INDEX fk_upload_requests_1 ON app.upload_requests (organization_id,batch_id);

CREATE INDEX fk_upload_requests_2 ON app.upload_requests (organization_id,client_id);

CREATE INDEX fk_upload_challenges_3 ON app.upload_challenges (organization_id,request_id);

CREATE INDEX fk_upload_sessions_4 ON app.upload_sessions (organization_id,request_id);

CREATE INDEX fk_mail_throttle_events_5 ON app.mail_throttle_events (organization_id,request_id);

CREATE INDEX fk_ingestion_occurrences_6 ON app.ingestion_occurrences (organization_id,batch_id);

CREATE INDEX fk_ingestion_occurrences_7 ON app.ingestion_occurrences (organization_id,batch_id,request_id);

CREATE INDEX fk_documents_8 ON app.documents (organization_id,occurrence_id);

CREATE INDEX fk_client_submissions_9 ON app.client_submissions (organization_id,request_id);

CREATE INDEX fk_client_submissions_10 ON app.client_submissions (organization_id,request_id,session_id);

CREATE INDEX fk_submission_files_11 ON app.submission_files (organization_id,request_id);

CREATE INDEX fk_submission_files_12 ON app.submission_files (organization_id,document_id);

CREATE INDEX fk_submission_files_13 ON app.submission_files (organization_id,request_id,submission_id);

CREATE INDEX fk_source_records_14 ON app.source_records (organization_id,document_id);

CREATE INDEX fk_source_rows_15 ON app.source_rows (organization_id,source_record_id);

CREATE INDEX fk_source_findings_16 ON app.source_findings (organization_id,source_row_id);

CREATE INDEX fk_supplier_versions_17 ON app.supplier_versions (organization_id,source_record_id);

CREATE INDEX fk_purchase_order_versions_18 ON app.purchase_order_versions (organization_id,source_record_id);

CREATE INDEX fk_purchase_order_line_versions_19 ON app.purchase_order_line_versions (organization_id,po_version_id);

CREATE INDEX fk_purchase_order_line_versions_20 ON app.purchase_order_line_versions (organization_id,source_row_id);

CREATE INDEX fk_receipt_line_versions_21 ON app.receipt_line_versions (organization_id,source_row_id);

CREATE INDEX fk_email_versions_22 ON app.email_versions (organization_id,source_record_id);

CREATE INDEX fk_cases_23 ON app.cases (organization_id,batch_id);

CREATE INDEX fk_cases_24 ON app.cases (organization_id,source_record_id);

CREATE INDEX fk_cases_25 ON app.cases (organization_id,confirmed_supplier_version_id);

CREATE INDEX fk_case_revisions_26 ON app.case_revisions (organization_id,case_id);

CREATE INDEX fk_case_lines_27 ON app.case_lines (organization_id,case_id);

CREATE INDEX fk_case_lines_28 ON app.case_lines (organization_id,source_row_id);

CREATE INDEX fk_case_line_revisions_29 ON app.case_line_revisions (organization_id,case_id,case_revision_id);

CREATE INDEX fk_case_line_revisions_30 ON app.case_line_revisions (organization_id,case_id,line_id);

CREATE INDEX fk_evidence_links_31 ON app.evidence_links (organization_id,case_id);

CREATE INDEX fk_evidence_links_32 ON app.evidence_links (organization_id,supplier_version_id);

CREATE INDEX fk_evidence_links_33 ON app.evidence_links (organization_id,po_version_id);

CREATE INDEX fk_evidence_links_34 ON app.evidence_links (organization_id,po_line_version_id);

CREATE INDEX fk_evidence_links_35 ON app.evidence_links (organization_id,receipt_version_id);

CREATE INDEX fk_evidence_links_36 ON app.evidence_links (organization_id,email_version_id);

CREATE INDEX fk_evidence_links_37 ON app.evidence_links (organization_id,case_id,line_id);

CREATE INDEX fk_batch_snapshots_38 ON app.batch_snapshots (organization_id,batch_id);

CREATE INDEX fk_snapshot_analyses_39 ON app.snapshot_analyses (organization_id,rule_set_id);

CREATE INDEX fk_snapshot_analyses_40 ON app.snapshot_analyses (organization_id,batch_id,snapshot_id);

CREATE INDEX fk_analysis_requests_41 ON app.analysis_requests (organization_id,batch_id,case_id);

CREATE INDEX fk_analysis_requests_42 ON app.analysis_requests (organization_id,case_id,case_revision_id);

CREATE INDEX fk_analysis_requests_43 ON app.analysis_requests (organization_id,batch_id,snapshot_analysis_id);

CREATE INDEX fk_analysis_deliveries_44 ON app.analysis_deliveries (organization_id,request_id);

CREATE INDEX fk_analysis_results_45 ON app.analysis_results (organization_id,case_id,request_id);

CREATE INDEX fk_check_results_46 ON app.check_results (organization_id,case_id,result_id);

CREATE INDEX fk_check_results_47 ON app.check_results (organization_id,case_id,line_id);

CREATE INDEX fk_po_line_check_results_48 ON app.po_line_check_results (organization_id,snapshot_analysis_id);

CREATE INDEX fk_check_participations_49 ON app.check_participations (organization_id,shared_check_id);

CREATE INDEX fk_check_participations_50 ON app.check_participations (organization_id,case_id);

CREATE INDEX fk_check_participations_51 ON app.check_participations (organization_id,case_id,line_id);

CREATE INDEX fk_issues_52 ON app.issues (organization_id,case_id);

CREATE INDEX fk_issues_53 ON app.issues (organization_id,case_id,line_id);

CREATE INDEX fk_issue_observations_54 ON app.issue_observations (organization_id,case_id,issue_id);

CREATE INDEX fk_issue_observations_55 ON app.issue_observations (organization_id,case_id,check_result_id);

CREATE INDEX fk_case_decisions_56 ON app.case_decisions (organization_id,case_id);

CREATE INDEX fk_decision_scopes_57 ON app.decision_scopes (organization_id,case_id,decision_id);

CREATE INDEX fk_decision_scopes_58 ON app.decision_scopes (organization_id,case_id,issue_id,observation_id);

CREATE INDEX fk_field_provenance_59 ON app.field_provenance (organization_id,document_id);

CREATE INDEX fk_field_provenance_60 ON app.field_provenance (organization_id,source_row_id);

CREATE INDEX fk_field_provenance_61 ON app.field_provenance (organization_id,case_revision_id);

CREATE INDEX fk_field_provenance_62 ON app.field_provenance (organization_id,line_revision_id);

CREATE INDEX fk_field_provenance_63 ON app.field_provenance (organization_id,evidence_link_id);

CREATE INDEX fk_field_provenance_64 ON app.field_provenance (organization_id,check_result_id);

CREATE INDEX fk_field_provenance_65 ON app.field_provenance (organization_id,shared_check_id);

CREATE INDEX fk_field_provenance_66 ON app.field_provenance (organization_id,snapshot_id);

CREATE INDEX fk_field_provenance_67 ON app.field_provenance (organization_id,rule_set_id);

CREATE INDEX fk_provenance_inputs_68 ON app.provenance_inputs (organization_id,derived_id);

CREATE INDEX fk_provenance_inputs_69 ON app.provenance_inputs (organization_id,input_id);

CREATE INDEX fk_decision_evidence_70 ON app.decision_evidence (organization_id,provenance_id);

CREATE INDEX fk_decision_evidence_71 ON app.decision_evidence (organization_id,case_id,decision_id);

CREATE INDEX fk_case_events_72 ON app.case_events (organization_id,case_id);

CREATE INDEX fk_case_events_73 ON app.case_events (organization_id,case_id,request_id);

CREATE INDEX fk_case_events_74 ON app.case_events (organization_id,case_id,decision_id);

CREATE INDEX fk_audit_events_75 ON app.audit_events (organization_id,upload_session_id);

CREATE FUNCTION app.deny_rewrite() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$ BEGIN RAISE EXCEPTION 'immutable record' USING ERRCODE='55000'; END $$;

CREATE TRIGGER immutable_mail_throttle_events BEFORE UPDATE OR DELETE ON app.mail_throttle_events FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_ingestion_occurrences BEFORE UPDATE OR DELETE ON app.ingestion_occurrences FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_client_submissions BEFORE UPDATE OR DELETE ON app.client_submissions FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_submission_files BEFORE UPDATE OR DELETE ON app.submission_files FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_source_records BEFORE UPDATE OR DELETE ON app.source_records FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_source_rows BEFORE UPDATE OR DELETE ON app.source_rows FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_source_findings BEFORE UPDATE OR DELETE ON app.source_findings FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_supplier_versions BEFORE UPDATE OR DELETE ON app.supplier_versions FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_purchase_order_versions BEFORE UPDATE OR DELETE ON app.purchase_order_versions FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_purchase_order_line_versions BEFORE UPDATE OR DELETE ON app.purchase_order_line_versions FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_receipt_line_versions BEFORE UPDATE OR DELETE ON app.receipt_line_versions FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_email_versions BEFORE UPDATE OR DELETE ON app.email_versions FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_case_revisions BEFORE UPDATE OR DELETE ON app.case_revisions FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_case_lines BEFORE UPDATE OR DELETE ON app.case_lines FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_case_line_revisions BEFORE UPDATE OR DELETE ON app.case_line_revisions FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_evidence_links BEFORE UPDATE OR DELETE ON app.evidence_links FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_rule_sets BEFORE UPDATE OR DELETE ON app.rule_sets FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_batch_snapshots BEFORE UPDATE OR DELETE ON app.batch_snapshots FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_snapshot_analyses BEFORE UPDATE OR DELETE ON app.snapshot_analyses FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_analysis_requests BEFORE UPDATE OR DELETE ON app.analysis_requests FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_analysis_results BEFORE UPDATE OR DELETE ON app.analysis_results FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_check_results BEFORE UPDATE OR DELETE ON app.check_results FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_po_line_check_results BEFORE UPDATE OR DELETE ON app.po_line_check_results FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_check_participations BEFORE UPDATE OR DELETE ON app.check_participations FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_issues BEFORE UPDATE OR DELETE ON app.issues FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_issue_observations BEFORE UPDATE OR DELETE ON app.issue_observations FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_case_decisions BEFORE UPDATE OR DELETE ON app.case_decisions FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_decision_scopes BEFORE UPDATE OR DELETE ON app.decision_scopes FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_field_provenance BEFORE UPDATE OR DELETE ON app.field_provenance FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_provenance_inputs BEFORE UPDATE OR DELETE ON app.provenance_inputs FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_decision_evidence BEFORE UPDATE OR DELETE ON app.decision_evidence FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_case_events BEFORE UPDATE OR DELETE ON app.case_events FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

CREATE TRIGGER immutable_audit_events BEFORE UPDATE OR DELETE ON app.audit_events FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite();

RESET ROLE;

-- Snapshot payload shape: full frozen values, not live mutable references.
ALTER TABLE app.batch_snapshots ADD CONSTRAINT snapshot_composition_shape CHECK (
 composition ?& ARRAY['registry','reference_records','receipts','links','findings','completeness']
 AND jsonb_typeof(composition->'registry')='array'
 AND jsonb_typeof(composition->'reference_records')='array'
 AND jsonb_typeof(composition->'receipts')='array'
 AND jsonb_typeof(composition->'links')='array'
 AND jsonb_typeof(composition->'findings')='array'
 AND jsonb_typeof(composition->'completeness')='object');
CREATE FUNCTION app.protect_document_identity() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF OLD.state IN ('validated','finalized') AND ROW(NEW.organization_id,NEW.occurrence_id,NEW.storage_key,NEW.content_hash,NEW.byte_count)
 IS DISTINCT FROM ROW(OLD.organization_id,OLD.occurrence_id,OLD.storage_key,OLD.content_hash,OLD.byte_count)
 THEN RAISE EXCEPTION 'published document identity is immutable' USING ERRCODE='55000'; END IF;
 RETURN NEW;
END $$;
ALTER FUNCTION app.protect_document_identity() OWNER TO xs_app_owner;
CREATE TRIGGER protect_document_identity BEFORE UPDATE ON app.documents FOR EACH ROW EXECUTE FUNCTION app.protect_document_identity();
