DROP POLICY owner_intake_audit ON app.audit_events;
REVOKE INSERT ON app.audit_events FROM xs_app;
DROP TABLE app.intake_attempts;
DROP TABLE app.intake_operations;
ALTER TABLE app.documents DROP CONSTRAINT documents_submitted_order;
ALTER TABLE app.documents DROP COLUMN submitted_ordinal;
