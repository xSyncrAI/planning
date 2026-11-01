CREATE TABLE app.owner_send_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 email_key text NOT NULL CHECK(length(email_key) BETWEEN 3 AND 320),
 source_ip inet NOT NULL,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX owner_send_email_time ON app.owner_send_events(email_key,created_at);
CREATE INDEX owner_send_ip_time ON app.owner_send_events(source_ip,created_at);
CREATE INDEX owner_send_time ON app.owner_send_events(created_at);
ALTER TABLE app.owner_send_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.owner_send_events FORCE ROW LEVEL SECURITY;
CREATE POLICY gate_access ON app.owner_send_events TO xs_gate USING(true) WITH CHECK(true);
GRANT SELECT,INSERT,DELETE ON app.owner_send_events TO xs_gate;
GRANT UPDATE(id) ON app.owner_send_events TO xs_gate;
GRANT UPDATE(verified_at) ON app.users TO xs_gate;
GRANT SELECT,INSERT,UPDATE,DELETE ON app.account_tokens TO xs_gate;

CREATE FUNCTION app.cleanup_verification() RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE n integer; m integer;
BEGIN
 DELETE FROM app.owner_send_events WHERE id IN (SELECT id FROM app.owner_send_events
 WHERE created_at<=clock_timestamp()-interval '1 hour' ORDER BY created_at LIMIT 1000 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS n=ROW_COUNT;
 DELETE FROM app.account_tokens WHERE id IN (SELECT id FROM app.account_tokens
 WHERE purpose='verify_email' AND (expires_at<=clock_timestamp() OR consumed_at IS NOT NULL)
 ORDER BY expires_at LIMIT 1000 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS m=ROW_COUNT;
 RETURN n+m;
END $$;

CREATE FUNCTION app.request_verification(p_key text,p_ip inet,p_digest bytea) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE u app.users; t timestamptz;
BEGIN
 IF p_key IS NULL OR length(p_key) NOT BETWEEN 3 AND 320 OR p_key<>lower(btrim(p_key))
 OR p_ip IS NULL OR masklen(p_ip) NOT IN (32,128) OR p_digest IS NULL OR octet_length(p_digest)<>32 THEN
 RAISE EXCEPTION 'invalid verification request' USING ERRCODE='23514'; END IF;
 -- Fixed lock order shared by every issuer. Namespace prefixes separate email/IP keys.
 PERFORM pg_advisory_xact_lock(hashtextextended('owner-email:'||p_key,0));
 PERFORM pg_advisory_xact_lock(hashtextextended('owner-ip:'||host(p_ip),1));
 t:=clock_timestamp();
 IF EXISTS(SELECT 1 FROM app.owner_send_events WHERE email_key=p_key AND created_at>t-interval '60 seconds')
 OR (SELECT count(*) FROM app.owner_send_events WHERE email_key=p_key AND created_at>t-interval '1 hour')>=5
 OR (SELECT count(*) FROM app.owner_send_events WHERE source_ip=p_ip AND created_at>t-interval '1 hour')>=5
 THEN RETURN NULL; END IF;
 INSERT INTO app.owner_send_events(email_key,source_ip,created_at) VALUES(p_key,p_ip,t);
 SELECT * INTO u FROM app.users WHERE email_key=p_key FOR UPDATE;
 IF NOT FOUND OR u.verified_at IS NOT NULL OR u.disabled_at IS NOT NULL THEN RETURN NULL; END IF;
 UPDATE app.account_tokens SET consumed_at=clock_timestamp() WHERE user_id=u.id AND purpose='verify_email' AND consumed_at IS NULL;
 INSERT INTO app.account_tokens(id,user_id,purpose,secret_digest,expires_at)
 VALUES(gen_random_uuid(),u.id,'verify_email',p_digest,clock_timestamp()+interval '24 hours');
 RETURN u.email_display;
END $$;

CREATE FUNCTION app.confirm_verification(p_digest bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE v app.account_tokens; u app.users;
BEGIN
 SELECT * INTO v FROM app.account_tokens WHERE secret_digest=p_digest AND purpose='verify_email';
 IF NOT FOUND THEN RETURN false; END IF;
 SELECT * INTO u FROM app.users WHERE id=v.user_id FOR UPDATE;
 IF NOT FOUND OR u.disabled_at IS NOT NULL OR u.verified_at IS NOT NULL THEN RETURN false; END IF;
 SELECT * INTO v FROM app.account_tokens WHERE id=v.id FOR UPDATE;
 IF NOT FOUND OR v.consumed_at IS NOT NULL OR v.expires_at<=clock_timestamp() THEN RETURN false; END IF;
 UPDATE app.account_tokens SET consumed_at=clock_timestamp() WHERE id=v.id;
 UPDATE app.users SET verified_at=clock_timestamp() WHERE id=u.id;
 RETURN true;
END $$;
ALTER FUNCTION app.cleanup_verification() OWNER TO xs_gate;
ALTER FUNCTION app.request_verification(text,inet,bytea) OWNER TO xs_gate;
ALTER FUNCTION app.confirm_verification(bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.cleanup_verification(),app.request_verification(text,inet,bytea),app.confirm_verification(bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.cleanup_verification(),app.request_verification(text,inet,bytea),app.confirm_verification(bytea) TO xs_auth;
