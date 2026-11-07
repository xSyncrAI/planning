DROP FUNCTION app.authorize_business(bytea,uuid,text,bytea);
REVOKE UPDATE(role) ON app.memberships FROM xs_gate;
