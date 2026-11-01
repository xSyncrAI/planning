DROP FUNCTION app.confirm_verification(bytea);
DROP FUNCTION app.request_verification(text,inet,bytea);
DROP FUNCTION app.cleanup_verification();
DROP TABLE app.owner_send_events;
REVOKE UPDATE(verified_at) ON app.users FROM xs_gate;
REVOKE INSERT,UPDATE,DELETE ON app.account_tokens FROM xs_gate;
