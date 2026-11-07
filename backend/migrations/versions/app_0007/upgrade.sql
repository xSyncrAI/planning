-- Row locks require UPDATE privilege; this role is never granted to runtime logins.
GRANT UPDATE(role) ON app.memberships TO xs_gate;
CREATE FUNCTION app.authorize_business(p_session bytea,p_org uuid,p_permission text,p_proof bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE s app.owner_sessions; u app.users; c app.user_credentials; m app.memberships;
BEGIN
 PERFORM set_config('xsyncrai.user_id','',true);
 PERFORM set_config('xsyncrai.organization_id','',true);
 PERFORM set_config('xsyncrai.upload_session_id','',true);
 SELECT * INTO s FROM app.owner_sessions WHERE secret_digest=p_session;
 IF NOT FOUND THEN RETURN jsonb_build_object('status','unauthenticated'); END IF;
 -- User -> credential -> session -> membership. Reset already locks user first;
 -- logout/proof rotation lock only the session and do not wait on user row locks.
 SELECT * INTO u FROM app.users WHERE id=s.user_id FOR SHARE;
 SELECT * INTO c FROM app.user_credentials WHERE user_id=s.user_id AND kind='password' FOR SHARE;
 SELECT * INTO s FROM app.owner_sessions WHERE secret_digest=p_session FOR SHARE;
 IF s.id IS NULL OR s.revoked_at IS NOT NULL OR s.expires_at<=clock_timestamp()
 OR u.id IS NULL OR u.disabled_at IS NOT NULL OR u.verified_at IS NULL
 OR c.id IS NULL OR c.version<>u.credential_version OR s.credential_version<>u.credential_version
 THEN RETURN jsonb_build_object('status','unauthenticated'); END IF;
 SELECT * INTO m FROM app.memberships WHERE user_id=u.id AND organization_id=p_org FOR SHARE;
 IF m.id IS NULL OR m.revoked_at IS NOT NULL OR m.role NOT IN ('owner','reviewer','viewer')
 OR p_permission IS NULL OR p_permission NOT IN ('read','write')
 OR (p_permission='write' AND m.role NOT IN ('owner','reviewer'))
 THEN RETURN jsonb_build_object('status','forbidden'); END IF;
 IF p_permission='write' AND (p_proof IS NULL OR s.proof_digest IS NULL OR p_proof<>s.proof_digest)
 THEN RETURN jsonb_build_object('status','forbidden'); END IF;
 -- Expiry can pass while waiting for membership locks; recheck against wall time.
 IF s.expires_at<=clock_timestamp() THEN RETURN jsonb_build_object('status','unauthenticated'); END IF;
 PERFORM set_config('xsyncrai.user_id',u.id::text,true);
 PERFORM set_config('xsyncrai.organization_id',p_org::text,true);
 RETURN jsonb_build_object('status','authorized','user_id',u.id,'organization_id',p_org,'role',m.role);
END $$;
ALTER FUNCTION app.authorize_business(bytea,uuid,text,bytea) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.authorize_business(bytea,uuid,text,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.authorize_business(bytea,uuid,text,bytea) TO xs_app;
