-- No table/column changes and no broad application INSERT grant.
GRANT INSERT ON app.clients,app.upload_requests TO xs_gate;

CREATE FUNCTION app.create_owner_upload_request(
 p_request uuid,p_client uuid,p_batch uuid,p_name text,p_email text,
 p_digest bytea,p_correlation uuid
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE org uuid:=app.context_uuid('xsyncrai.organization_id');
 actor uuid:=app.context_uuid('xsyncrai.user_id'); b app.batches;
 now_at timestamptz:=clock_timestamp(); event_id uuid:=gen_random_uuid();
BEGIN
 IF NOT coalesce(app.member_access(org,true),false) OR NOT EXISTS(
  SELECT 1 FROM app.memberships m JOIN app.users u ON u.id=m.user_id
  WHERE m.organization_id=org AND m.user_id=actor AND m.role='owner'
   AND m.revoked_at IS NULL AND u.disabled_at IS NULL AND u.verified_at IS NOT NULL
 ) THEN RETURN jsonb_build_object('error','forbidden'); END IF;
 IF p_request IS NULL OR p_client IS NULL OR p_batch IS NULL OR p_correlation IS NULL
  OR p_name IS NULL OR length(btrim(p_name)) NOT BETWEEN 1 AND 200
  OR p_name ~ '[[:cntrl:]]' OR p_email IS NULL OR length(p_email) NOT BETWEEN 1 AND 254
  OR p_email !~ '^[^[:space:]@]+@[^[:space:]@]+$'
  OR p_digest IS NULL OR octet_length(p_digest)<>32
 THEN RETURN jsonb_build_object('error','invalid_intake'); END IF;
 SELECT * INTO b FROM app.batches WHERE organization_id=org AND id=p_batch FOR UPDATE;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 IF b.state<>'staging' THEN RETURN jsonb_build_object('error','batch_closed'); END IF;
 INSERT INTO app.clients(id,organization_id,name,email,created_at)
 VALUES(p_client,org,btrim(p_name),p_email,now_at);
 INSERT INTO app.upload_requests(id,organization_id,batch_id,client_id,created_by,
  destination_email,secret_digest,created_at,expires_at)
 VALUES(p_request,org,p_batch,p_client,actor,p_email,p_digest,now_at,now_at+interval '24 hours');
 INSERT INTO app.audit_events(id,organization_id,actor_kind,user_id,event_type,
  correlation_id,metadata,created_at)
 VALUES(event_id,org,'owner',actor,'upload_request_created',p_correlation,
  jsonb_build_object('request_id',p_request,'client_id',p_client,'batch_id',p_batch),now_at);
 INSERT INTO app.intake_event_context(event_id,organization_id,batch_id,request_id,
  client_id,context_quality,created_at)
 VALUES(event_id,org,p_batch,p_request,p_client,'current',now_at);
 RETURN jsonb_build_object('id',p_request);
END $$;
ALTER FUNCTION app.create_owner_upload_request(uuid,uuid,uuid,text,text,bytea,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.create_owner_upload_request(uuid,uuid,uuid,text,text,bytea,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.create_owner_upload_request(uuid,uuid,uuid,text,text,bytea,uuid) TO xs_app;
