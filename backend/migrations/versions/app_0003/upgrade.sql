GRANT INSERT ON app.users,app.user_credentials TO xs_gate;

CREATE FUNCTION app.register_owner(p_key text,p_email text,p_name text,p_org text,p_hash text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE u uuid; o uuid:=gen_random_uuid();
BEGIN
 IF p_key IS NULL OR p_email IS NULL OR p_key<>lower(btrim(p_key)) OR length(p_key)>320
 OR p_name IS NULL OR length(btrim(p_name)) NOT BETWEEN 1 AND 4096
 OR p_org IS NULL OR length(btrim(p_org)) NOT BETWEEN 1 AND 4096
 OR p_hash IS NULL OR p_hash NOT LIKE '$argon2id$%' THEN
 RAISE EXCEPTION 'invalid account fields' USING ERRCODE='23514'; END IF;
 INSERT INTO app.users(id,email_display,email_key,display_name)
 VALUES(gen_random_uuid(),p_email,p_key,p_name) ON CONFLICT(email_key) DO NOTHING RETURNING id INTO u;
 IF u IS NULL THEN RETURN; END IF;
 INSERT INTO app.user_credentials(id,user_id,kind,password_hash,version)
 VALUES(gen_random_uuid(),u,'password',p_hash,1);
 INSERT INTO app.organizations(id,name) VALUES(o,p_org);
 INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(gen_random_uuid(),o,u,'owner');
END $$;
ALTER FUNCTION app.register_owner(text,text,text,text,text) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.register_owner(text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.register_owner(text,text,text,text,text) TO xs_auth;

CREATE TABLE app.prelogin_csrf_contexts (
 cookie_digest bytea PRIMARY KEY CHECK(octet_length(cookie_digest)=32),
 proof_digest bytea NOT NULL CHECK(octet_length(proof_digest)=32),
 created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
 expires_at timestamptz NOT NULL DEFAULT statement_timestamp()+interval '15 minutes',
 CHECK(expires_at>created_at)
);
CREATE INDEX prelogin_csrf_expiry ON app.prelogin_csrf_contexts(expires_at);
ALTER TABLE app.prelogin_csrf_contexts ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.prelogin_csrf_contexts FORCE ROW LEVEL SECURITY;
CREATE POLICY gate_access ON app.prelogin_csrf_contexts TO xs_gate USING(true) WITH CHECK(true);
GRANT SELECT,INSERT,UPDATE,DELETE ON app.prelogin_csrf_contexts TO xs_gate;

CREATE FUNCTION app.cleanup_prelogin() RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE n integer;
BEGIN
 DELETE FROM app.prelogin_csrf_contexts WHERE cookie_digest IN (
 SELECT cookie_digest FROM app.prelogin_csrf_contexts WHERE expires_at<=statement_timestamp()
 ORDER BY expires_at LIMIT 1000 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS n=ROW_COUNT; RETURN n;
END $$;
CREATE FUNCTION app.create_prelogin(p_cookie bytea,p_proof bytea,p_old bytea) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 PERFORM app.cleanup_prelogin();
 DELETE FROM app.prelogin_csrf_contexts WHERE cookie_digest=p_old;
 INSERT INTO app.prelogin_csrf_contexts(cookie_digest,proof_digest) VALUES(p_cookie,p_proof);
END $$;
CREATE FUNCTION app.prelogin_proof(p_cookie bytea) RETURNS bytea
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT proof_digest FROM app.prelogin_csrf_contexts WHERE cookie_digest=p_cookie AND expires_at>statement_timestamp()
$$;
ALTER FUNCTION app.cleanup_prelogin() OWNER TO xs_gate;
ALTER FUNCTION app.create_prelogin(bytea,bytea,bytea) OWNER TO xs_gate;
ALTER FUNCTION app.prelogin_proof(bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.cleanup_prelogin(),app.create_prelogin(bytea,bytea,bytea),app.prelogin_proof(bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.cleanup_prelogin(),app.create_prelogin(bytea,bytea,bytea),app.prelogin_proof(bytea) TO xs_auth;
