CREATE TABLE app.recovery_send_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 email_key text NOT NULL CHECK(email_key=lower(btrim(email_key)) AND length(email_key) BETWEEN 3 AND 320),
 source_ip inet NOT NULL,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX recovery_send_email_time ON app.recovery_send_events(email_key,created_at);
CREATE INDEX recovery_send_ip_time ON app.recovery_send_events(source_ip,created_at);
CREATE INDEX recovery_send_time ON app.recovery_send_events(created_at);
CREATE TABLE app.recovery_attempts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 token_digest bytea NOT NULL CHECK(octet_length(token_digest)=32),
 source_ip inet NOT NULL,
 admitted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 failed boolean NOT NULL DEFAULT false
);
CREATE INDEX recovery_attempt_token_time ON app.recovery_attempts(token_digest,admitted_at);
CREATE INDEX recovery_attempt_ip_time ON app.recovery_attempts(source_ip,admitted_at);
CREATE INDEX recovery_attempt_time ON app.recovery_attempts(admitted_at);
ALTER TABLE app.recovery_send_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.recovery_send_events FORCE ROW LEVEL SECURITY;
ALTER TABLE app.recovery_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.recovery_attempts FORCE ROW LEVEL SECURITY;
CREATE POLICY gate_access ON app.recovery_send_events TO xs_gate USING(true) WITH CHECK(true);
CREATE POLICY gate_access ON app.recovery_attempts TO xs_gate USING(true) WITH CHECK(true);
GRANT SELECT,INSERT,UPDATE,DELETE ON app.recovery_send_events,app.recovery_attempts TO xs_gate;
GRANT UPDATE(credential_version) ON app.users TO xs_gate;
GRANT UPDATE(password_hash,version) ON app.user_credentials TO xs_gate;

CREATE FUNCTION app.recovery_browser(p_owner boolean,p_context bytea,p_proof bytea) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT coalesce(CASE WHEN p_owner THEN app.owner_proof(p_context)=p_proof AND EXISTS(SELECT 1 FROM app.owner_sessions WHERE secret_digest=p_context AND expires_at>clock_timestamp()) ELSE EXISTS(SELECT 1 FROM app.prelogin_csrf_contexts WHERE cookie_digest=p_context AND proof_digest=p_proof AND expires_at>clock_timestamp()) END,false)
$$;

CREATE FUNCTION app.request_recovery(p_key text,p_ip inet,p_digest bytea,p_owner boolean,p_context bytea,p_proof bytea) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE u app.users; t timestamptz;
BEGIN
 IF p_key IS NULL OR length(p_key) NOT BETWEEN 3 AND 320 OR p_key<>lower(btrim(p_key)) OR p_ip IS NULL OR masklen(p_ip) NOT IN (32,128) OR p_digest IS NULL OR octet_length(p_digest)<>32 THEN RAISE EXCEPTION 'invalid recovery fields' USING ERRCODE='23514'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('recovery-email:'||p_key,0));
 PERFORM pg_advisory_xact_lock(hashtextextended('recovery-ip:'||host(p_ip),1));
 IF NOT app.recovery_browser(p_owner,p_context,p_proof) THEN RAISE EXCEPTION 'invalid browser context' USING ERRCODE='42501'; END IF;
 t:=clock_timestamp();
 IF EXISTS(SELECT 1 FROM app.recovery_send_events WHERE email_key=p_key AND created_at>t-interval '60 seconds') OR (SELECT count(*) FROM app.recovery_send_events WHERE email_key=p_key AND created_at>t-interval '1 hour')>=5 OR (SELECT count(*) FROM app.recovery_send_events WHERE source_ip=p_ip AND created_at>t-interval '1 hour')>=5 THEN RETURN NULL; END IF;
 INSERT INTO app.recovery_send_events(email_key,source_ip,created_at) VALUES(p_key,p_ip,t);
 SELECT * INTO u FROM app.users WHERE email_key=p_key FOR UPDATE;
 IF NOT FOUND OR u.disabled_at IS NOT NULL OR NOT EXISTS(SELECT 1 FROM app.user_credentials WHERE user_id=u.id AND kind='password') THEN RETURN NULL; END IF;
 UPDATE app.account_tokens SET consumed_at=clock_timestamp() WHERE user_id=u.id AND purpose='reset_password' AND consumed_at IS NULL;
 INSERT INTO app.account_tokens(id,user_id,purpose,secret_digest,expires_at) VALUES(gen_random_uuid(),u.id,'reset_password',p_digest,clock_timestamp()+interval '30 minutes');
 RETURN u.email_display;
END $$;

CREATE FUNCTION app.begin_recovery(p_digest bytea,p_ip inet,p_owner boolean,p_context bytea,p_proof bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE t timestamptz; e timestamptz; i timestamptz; a uuid:=gen_random_uuid();
BEGIN
 IF p_digest IS NULL OR octet_length(p_digest)<>32 OR p_ip IS NULL OR masklen(p_ip) NOT IN (32,128) THEN RAISE EXCEPTION 'invalid recovery attempt' USING ERRCODE='23514'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('reset-token:'||encode(p_digest,'hex'),0));
 PERFORM pg_advisory_xact_lock(hashtextextended('reset-ip:'||host(p_ip),1));
 IF NOT app.recovery_browser(p_owner,p_context,p_proof) THEN RAISE EXCEPTION 'invalid browser context' USING ERRCODE='42501'; END IF;
 t:=clock_timestamp();
 SELECT min(admitted_at) INTO e FROM app.recovery_attempts WHERE token_digest=p_digest AND admitted_at>t-interval '15 minutes' HAVING count(*)>=10;
 SELECT min(admitted_at) INTO i FROM app.recovery_attempts WHERE source_ip=p_ip AND admitted_at>t-interval '15 minutes' HAVING count(*)>=10;
 IF e IS NOT NULL OR i IS NOT NULL THEN RETURN jsonb_build_object('retry_after',greatest(1,least(900,ceil(extract(epoch FROM greatest(e,i)+interval '15 minutes'-t))::integer))); END IF;
 INSERT INTO app.recovery_attempts(id,token_digest,source_ip,admitted_at) VALUES(a,p_digest,p_ip,t);
 RETURN jsonb_build_object('attempt_id',a);
END $$;

CREATE FUNCTION app.finish_recovery(p_attempt uuid,p_hash text,p_owner boolean,p_context bytea,p_proof bytea) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE a app.recovery_attempts; v app.account_tokens; u app.users; n bigint;
BEGIN
 IF p_hash IS NULL OR p_hash NOT LIKE '$argon2id$%' THEN RAISE EXCEPTION 'invalid credential' USING ERRCODE='23514'; END IF;
 SELECT * INTO a FROM app.recovery_attempts WHERE id=p_attempt;
 IF NOT FOUND THEN RETURN 'invalid_reset_token'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('reset-token:'||encode(a.token_digest,'hex'),0));
 PERFORM pg_advisory_xact_lock(hashtextextended('reset-ip:'||host(a.source_ip),1));
 IF NOT app.recovery_browser(p_owner,p_context,p_proof) THEN RETURN 'forbidden'; END IF;
 SELECT * INTO a FROM app.recovery_attempts WHERE id=p_attempt FOR UPDATE;
 IF NOT FOUND OR a.failed OR a.admitted_at<=clock_timestamp()-interval '15 minutes' THEN RETURN 'invalid_reset_token'; END IF;
 UPDATE app.recovery_attempts SET failed=true WHERE id=p_attempt;
 SELECT * INTO v FROM app.account_tokens WHERE secret_digest=a.token_digest AND purpose='reset_password';
 IF NOT FOUND THEN RETURN 'invalid_reset_token'; END IF;
 SELECT * INTO u FROM app.users WHERE id=v.user_id FOR UPDATE;
 IF NOT FOUND OR u.disabled_at IS NOT NULL OR NOT EXISTS(SELECT 1 FROM app.user_credentials WHERE user_id=u.id AND kind='password' AND version=u.credential_version) THEN RETURN 'invalid_reset_token'; END IF;
 SELECT * INTO v FROM app.account_tokens WHERE id=v.id FOR UPDATE;
 IF NOT FOUND OR v.consumed_at IS NOT NULL OR v.expires_at<=clock_timestamp() THEN RETURN 'invalid_reset_token'; END IF;
 -- Recheck after waiting for the user/token locks. No context row locks are held
 -- across the all-session update: a signed-in browser can reset another account.
 IF NOT app.recovery_browser(p_owner,p_context,p_proof) THEN RETURN 'forbidden'; END IF;
 n:=u.credential_version+1;
 UPDATE app.user_credentials SET password_hash=p_hash,version=n WHERE user_id=u.id AND kind='password';
 UPDATE app.users SET credential_version=n WHERE id=u.id;
 UPDATE app.account_tokens SET consumed_at=clock_timestamp() WHERE user_id=u.id AND purpose='reset_password' AND consumed_at IS NULL;
 UPDATE app.owner_sessions SET revoked_at=coalesce(revoked_at,clock_timestamp()) WHERE user_id=u.id;
 DELETE FROM app.recovery_attempts WHERE id=p_attempt;
 RETURN 'password_reset';
END $$;

CREATE FUNCTION app.cleanup_recovery() RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE n integer; m integer; k integer;
BEGIN
 DELETE FROM app.recovery_send_events WHERE id IN (SELECT id FROM app.recovery_send_events WHERE created_at<=clock_timestamp()-interval '1 hour' ORDER BY created_at LIMIT 1000 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS n=ROW_COUNT;
 DELETE FROM app.recovery_attempts WHERE id IN (SELECT id FROM app.recovery_attempts WHERE admitted_at<=clock_timestamp()-interval '15 minutes' ORDER BY admitted_at LIMIT 1000 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS m=ROW_COUNT;
 DELETE FROM app.account_tokens WHERE id IN (SELECT id FROM app.account_tokens WHERE purpose='reset_password' AND (consumed_at IS NOT NULL OR expires_at<=clock_timestamp()) ORDER BY expires_at LIMIT 1000 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS k=ROW_COUNT; RETURN n+m+k;
END $$;
ALTER FUNCTION app.recovery_browser(boolean,bytea,bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.recovery_browser(boolean,bytea,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.recovery_browser(boolean,bytea,bytea) TO xs_auth;
ALTER FUNCTION app.request_recovery(text,inet,bytea,boolean,bytea,bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.request_recovery(text,inet,bytea,boolean,bytea,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.request_recovery(text,inet,bytea,boolean,bytea,bytea) TO xs_auth;
ALTER FUNCTION app.begin_recovery(bytea,inet,boolean,bytea,bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.begin_recovery(bytea,inet,boolean,bytea,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.begin_recovery(bytea,inet,boolean,bytea,bytea) TO xs_auth;
ALTER FUNCTION app.finish_recovery(uuid,text,boolean,bytea,bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.finish_recovery(uuid,text,boolean,bytea,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.finish_recovery(uuid,text,boolean,bytea,bytea) TO xs_auth;
ALTER FUNCTION app.cleanup_recovery() OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.cleanup_recovery() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.cleanup_recovery() TO xs_auth;
