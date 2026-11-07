DROP FUNCTION app.finish_validation(uuid,uuid,bigint,text,text,text,text);
DROP FUNCTION app.renew_validation(uuid,uuid,bigint);
DROP FUNCTION app.claim_validation();
DROP POLICY gate_lookup ON app.intake_attempts;
DROP POLICY gate_lookup ON app.intake_operations;
REVOKE SELECT ON app.intake_operations,app.intake_attempts FROM xs_gate;
DROP TABLE app.document_validations;
REVOKE UPDATE(validation_enabled) ON app.organizations FROM xs_gate;
ALTER TABLE app.organizations DROP COLUMN validation_enabled;
