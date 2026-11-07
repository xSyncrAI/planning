CREATE TABLE app.intake_operations (
 id uuid PRIMARY KEY,
 organization_id uuid NOT NULL REFERENCES app.organizations(id),
 batch_id uuid NOT NULL,
 intake_scope text NOT NULL,
 idempotency_key text NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 256),
 state text NOT NULL CHECK (state IN ('receiving','admitted','failed')),
 payload jsonb, payload_fingerprint app.fingerprint, fingerprint_version integer,
 occurrence_id uuid, failure_code text,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE (organization_id,intake_scope,idempotency_key),
 UNIQUE (organization_id,id),
 FOREIGN KEY (organization_id,batch_id) REFERENCES app.batches(organization_id,id),
 FOREIGN KEY (organization_id,batch_id,occurrence_id) REFERENCES app.ingestion_occurrences(organization_id,batch_id,id),
 CHECK (intake_scope='owner-batch:' || batch_id::text),
 CHECK ((state='admitted')=(occurrence_id IS NOT NULL)),
 CHECK (state<>'admitted' OR (payload IS NOT NULL AND payload_fingerprint IS NOT NULL AND fingerprint_version=1))
);
CREATE TABLE app.intake_attempts (
 id uuid PRIMARY KEY, organization_id uuid NOT NULL,
 operation_id uuid NOT NULL,
 kind text NOT NULL CHECK (kind IN ('initial','replay')),
 state text NOT NULL CHECK (state IN ('receiving','admitted','failed','complete')),
 cleanup_state text NOT NULL DEFAULT 'pending' CHECK (cleanup_state IN ('pending','retained','removed','failed')),
 failure_code text, deadline timestamptz NOT NULL DEFAULT clock_timestamp()+interval '5 minutes',
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE (organization_id,id),
 FOREIGN KEY (organization_id,operation_id) REFERENCES app.intake_operations(organization_id,id)
);
CREATE UNIQUE INDEX intake_one_receiver ON app.intake_attempts(operation_id) WHERE state='receiving';
CREATE INDEX intake_cleanup ON app.intake_attempts(organization_id,deadline) WHERE cleanup_state IN ('pending','failed');
ALTER TABLE app.documents ADD COLUMN submitted_ordinal integer CHECK (submitted_ordinal>=0);
ALTER TABLE app.documents ADD CONSTRAINT documents_submitted_order UNIQUE (organization_id,occurrence_id,submitted_ordinal);
-- Legacy rows retain NULL: no historical order is invented.
ALTER TABLE app.intake_operations ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.intake_operations FORCE ROW LEVEL SECURITY;
CREATE POLICY owner_read ON app.intake_operations FOR SELECT TO xs_app USING (app.member_access(organization_id));
CREATE POLICY owner_insert ON app.intake_operations FOR INSERT TO xs_app WITH CHECK (app.member_access(organization_id,true));
CREATE POLICY owner_update ON app.intake_operations FOR UPDATE TO xs_app USING (app.member_access(organization_id,true)) WITH CHECK (app.member_access(organization_id,true));
GRANT SELECT,INSERT,UPDATE ON app.intake_operations TO xs_app;
ALTER TABLE app.intake_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.intake_attempts FORCE ROW LEVEL SECURITY;
CREATE POLICY owner_read ON app.intake_attempts FOR SELECT TO xs_app USING (app.member_access(organization_id));
CREATE POLICY owner_insert ON app.intake_attempts FOR INSERT TO xs_app WITH CHECK (app.member_access(organization_id,true));
CREATE POLICY owner_update ON app.intake_attempts FOR UPDATE TO xs_app USING (app.member_access(organization_id,true)) WITH CHECK (app.member_access(organization_id,true));
GRANT SELECT,INSERT,UPDATE ON app.intake_attempts TO xs_app;
GRANT INSERT ON app.audit_events TO xs_app;
CREATE POLICY owner_intake_audit ON app.audit_events FOR INSERT TO xs_app WITH CHECK (
 app.member_access(organization_id,true) AND actor_kind='owner'
 AND user_id=app.context_uuid('xsyncrai.user_id')
 AND event_type IN ('intake_admitted','intake_cleanup')
);
