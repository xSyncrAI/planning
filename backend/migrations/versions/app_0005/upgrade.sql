ALTER TABLE app.owner_sessions ADD COLUMN proof_digest bytea;
UPDATE app.owner_sessions SET revoked_at=coalesce(revoked_at,clock_timestamp()),proof_digest=decode(repeat('00',32),'hex');
ALTER TABLE app.owner_sessions ALTER COLUMN proof_digest SET NOT NULL;
ALTER TABLE app.owner_sessions ADD CONSTRAINT owner_proof_size CHECK(octet_length(proof_digest)=32);
GRANT SELECT,INSERT,UPDATE ON app.owner_sessions TO xs_gate;
GRANT SELECT ON app.user_credentials TO xs_gate;
CREATE TABLE app.owner_login_attempts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 email_key text NOT NULL CHECK(email_key=lower(btrim(email_key)) AND length(email_key) BETWEEN 3 AND 320),
 source_ip inet NOT NULL,
 admitted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 failed boolean NOT NULL DEFAULT false,
 candidate_id uuid,
 candidate_hash text,
 candidate_version bigint
);
CREATE INDEX owner_login_email_time ON app.owner_login_attempts(email_key,admitted_at);
CREATE INDEX owner_login_ip_time ON app.owner_login_attempts(source_ip,admitted_at);
CREATE INDEX owner_login_time ON app.owner_login_attempts(admitted_at);
ALTER TABLE app.owner_login_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.owner_login_attempts FORCE ROW LEVEL SECURITY;
CREATE POLICY gate_access ON app.owner_login_attempts TO xs_gate USING(true) WITH CHECK(true);
GRANT SELECT,INSERT,UPDATE,DELETE ON app.owner_login_attempts TO xs_gate;

CREATE FUNCTION app.begin_login(p_key text,p_ip inet) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE t timestamptz; e timestamptz; i timestamptz; a uuid:=gen_random_uuid(); u uuid; h text; v bigint;
BEGIN
 IF p_key IS NULL OR p_key<>lower(btrim(p_key)) OR length(p_key) NOT BETWEEN 3 AND 320 OR p_ip IS NULL OR masklen(p_ip) NOT IN (32,128) THEN RAISE EXCEPTION 'invalid login fields' USING ERRCODE='23514'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('login-email:'||p_key,0));
 PERFORM pg_advisory_xact_lock(hashtextextended('login-ip:'||host(p_ip),1));
 t:=clock_timestamp();
 SELECT min(admitted_at) INTO e FROM app.owner_login_attempts WHERE email_key=p_key AND admitted_at>t-interval '15 minutes' HAVING count(*)>=10;
 SELECT min(admitted_at) INTO i FROM app.owner_login_attempts WHERE source_ip=p_ip AND admitted_at>t-interval '15 minutes' HAVING count(*)>=10;
 IF e IS NOT NULL OR i IS NOT NULL THEN RETURN jsonb_build_object('retry_after',greatest(1,least(900,ceil(extract(epoch FROM greatest(e,i)+interval '15 minutes'-t))::integer))); END IF;
 SELECT x.id,c.password_hash,x.credential_version INTO u,h,v FROM app.users x JOIN app.user_credentials c ON c.user_id=x.id AND c.kind='password' AND c.version=x.credential_version WHERE x.email_key=p_key;
 INSERT INTO app.owner_login_attempts(id,email_key,source_ip,candidate_id,candidate_hash,candidate_version,admitted_at) VALUES(a,p_key,p_ip,u,h,v,t);
 RETURN jsonb_build_object('attempt_id',a,'password_hash',h);
END $$;

CREATE FUNCTION app.finish_login(p_attempt uuid,p_correct boolean,p_cookie bytea,p_proof bytea,p_session bytea,p_newproof bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE a app.owner_login_attempts; u app.users; expiry timestamptz;
BEGIN
 IF p_cookie IS NULL OR octet_length(p_cookie)<>32 OR p_proof IS NULL OR octet_length(p_proof)<>32 OR p_session IS NULL OR octet_length(p_session)<>32 OR p_newproof IS NULL OR octet_length(p_newproof)<>32 THEN RETURN jsonb_build_object('status','unauthenticated'); END IF;
 SELECT * INTO a FROM app.owner_login_attempts WHERE id=p_attempt;
 IF NOT FOUND THEN RETURN jsonb_build_object('status','unauthenticated'); END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('login-email:'||a.email_key,0));
 PERFORM pg_advisory_xact_lock(hashtextextended('login-ip:'||host(a.source_ip),1));
 SELECT * INTO a FROM app.owner_login_attempts WHERE id=p_attempt FOR UPDATE;
 IF NOT FOUND OR a.failed OR a.admitted_at<=clock_timestamp()-interval '15 minutes' THEN RETURN jsonb_build_object('status','unauthenticated'); END IF;
 UPDATE app.owner_login_attempts SET failed=true WHERE id=p_attempt;
 SELECT * INTO u FROM app.users WHERE id=a.candidate_id FOR UPDATE;
 IF NOT FOUND OR NOT coalesce(p_correct,false) OR u.disabled_at IS NOT NULL OR u.credential_version<>a.candidate_version OR NOT EXISTS(SELECT 1 FROM app.user_credentials WHERE user_id=u.id AND kind='password' AND version=a.candidate_version AND password_hash=a.candidate_hash) THEN RETURN jsonb_build_object('status','unauthenticated'); END IF;
 PERFORM 1 FROM app.prelogin_csrf_contexts WHERE cookie_digest=p_cookie AND proof_digest=p_proof AND expires_at>clock_timestamp() FOR UPDATE;
 IF NOT FOUND THEN RETURN jsonb_build_object('status','forbidden'); END IF;
 IF u.verified_at IS NULL THEN RETURN jsonb_build_object('status','email_verification_required'); END IF;
 expiry:=clock_timestamp()+interval '8 hours';
 INSERT INTO app.owner_sessions(id,user_id,secret_digest,credential_version,expires_at,proof_digest) VALUES(gen_random_uuid(),u.id,p_session,u.credential_version,expiry,p_newproof);
 DELETE FROM app.prelogin_csrf_contexts WHERE cookie_digest=p_cookie;
 DELETE FROM app.owner_login_attempts WHERE id=p_attempt;
 RETURN jsonb_build_object('status','authenticated','expires_at',expiry);
END $$;

CREATE FUNCTION app.owner_context(p_session bytea) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT jsonb_build_object('user',jsonb_build_object('id',u.id,'display_name',u.display_name,'email',u.email_display),'expires_at',s.expires_at,'memberships',coalesce((SELECT jsonb_agg(jsonb_build_object('organization_id',o.id,'organization_name',o.name,'role',m.role) ORDER BY o.id) FROM app.memberships m JOIN app.organizations o ON o.id=m.organization_id WHERE m.user_id=u.id AND m.revoked_at IS NULL),'[]'::jsonb))
 FROM app.owner_sessions s JOIN app.users u ON u.id=s.user_id
 WHERE s.secret_digest=p_session AND s.revoked_at IS NULL AND s.expires_at>statement_timestamp() AND u.disabled_at IS NULL AND u.verified_at IS NOT NULL AND u.credential_version=s.credential_version
 AND EXISTS(SELECT 1 FROM app.user_credentials c WHERE c.user_id=u.id AND c.kind='password' AND c.version=u.credential_version)
$$;

CREATE FUNCTION app.rotate_owner_proof(p_session bytea,p_proof bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF p_proof IS NULL OR octet_length(p_proof)<>32 THEN RETURN false; END IF;
 PERFORM 1 FROM app.owner_sessions WHERE secret_digest=p_session FOR UPDATE;
 IF app.owner_context(p_session) IS NULL THEN RETURN false; END IF;
 UPDATE app.owner_sessions SET proof_digest=p_proof WHERE secret_digest=p_session;
 RETURN true;
END $$;

CREATE FUNCTION app.owner_proof(p_session bytea) RETURNS bytea
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT proof_digest FROM app.owner_sessions WHERE secret_digest=p_session AND app.owner_context(p_session) IS NOT NULL
$$;

CREATE FUNCTION app.logout_owner(p_session bytea,p_proof bytea) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 PERFORM 1 FROM app.owner_sessions WHERE secret_digest=p_session FOR UPDATE;
 IF app.owner_context(p_session) IS NULL THEN RETURN 'unauthenticated'; END IF;
 IF NOT EXISTS(SELECT 1 FROM app.owner_sessions WHERE secret_digest=p_session AND proof_digest=p_proof) THEN RETURN 'forbidden'; END IF;
 UPDATE app.owner_sessions SET revoked_at=clock_timestamp() WHERE secret_digest=p_session;
 RETURN 'logged_out';
END $$;

CREATE FUNCTION app.cleanup_login() RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE n integer;
BEGIN
 DELETE FROM app.owner_login_attempts WHERE id IN (SELECT id FROM app.owner_login_attempts WHERE admitted_at<=clock_timestamp()-interval '15 minutes' ORDER BY admitted_at LIMIT 1000 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS n=ROW_COUNT; RETURN n;
END $$;
ALTER FUNCTION app.begin_login(text,inet) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.begin_login(text,inet) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.begin_login(text,inet) TO xs_auth;
ALTER FUNCTION app.finish_login(uuid,boolean,bytea,bytea,bytea,bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.finish_login(uuid,boolean,bytea,bytea,bytea,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.finish_login(uuid,boolean,bytea,bytea,bytea,bytea) TO xs_auth;
ALTER FUNCTION app.owner_context(bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.owner_context(bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.owner_context(bytea) TO xs_auth;
ALTER FUNCTION app.rotate_owner_proof(bytea,bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.rotate_owner_proof(bytea,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.rotate_owner_proof(bytea,bytea) TO xs_auth;
ALTER FUNCTION app.owner_proof(bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.owner_proof(bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.owner_proof(bytea) TO xs_auth;
ALTER FUNCTION app.logout_owner(bytea,bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.logout_owner(bytea,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.logout_owner(bytea,bytea) TO xs_auth;
ALTER FUNCTION app.cleanup_login() OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.cleanup_login() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.cleanup_login() TO xs_auth;
