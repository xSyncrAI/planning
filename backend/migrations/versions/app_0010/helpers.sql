-- All authority derives from a current admitted, validated document, not a user.
CREATE FUNCTION app.claim_normalization() RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE n app.document_normalizations;
BEGIN
 INSERT INTO app.document_normalizations(organization_id,document_id,validated_hash,policy_version)
 SELECT d.organization_id,d.id,v.validated_hash,v.policy_version
 FROM app.documents d JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 JOIN app.organizations o ON o.id=d.organization_id AND o.validation_enabled
 JOIN app.intake_operations i ON i.organization_id=d.organization_id AND i.occurrence_id=d.occurrence_id AND i.state='admitted'
 WHERE d.state IN ('validated','finalized') AND v.state='succeeded' AND v.policy_version='evidence-v1' AND v.validated_hash=d.content_hash
 AND NOT EXISTS(SELECT 1 FROM app.document_normalizations x WHERE x.organization_id=d.organization_id AND x.document_id=d.id AND x.adapter_version='structured-v1')
 ORDER BY d.created_at,d.id LIMIT 100 ON CONFLICT DO NOTHING;
 SELECT x.* INTO n FROM app.document_normalizations x
 JOIN app.documents d ON d.organization_id=x.organization_id AND d.id=x.document_id
 JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 JOIN app.organizations o ON o.id=x.organization_id AND o.validation_enabled
 JOIN app.intake_operations i ON i.organization_id=d.organization_id AND i.occurrence_id=d.occurrence_id AND i.state='admitted'
 WHERE d.state IN ('validated','finalized') AND v.state='succeeded' AND v.policy_version=x.policy_version AND v.validated_hash=x.validated_hash AND d.content_hash=x.validated_hash
 AND ((x.state IN ('pending','retry_wait') AND x.next_attempt_at<=clock_timestamp()) OR (x.state='running' AND x.lease_until<=clock_timestamp()))
 ORDER BY x.next_attempt_at,x.document_id LIMIT 1 FOR UPDATE OF x SKIP LOCKED;
 IF NOT FOUND THEN RETURN NULL; END IF;
 PERFORM id FROM app.organizations WHERE id=n.organization_id AND validation_enabled FOR SHARE;
 IF NOT FOUND THEN RETURN NULL; END IF;
 UPDATE app.document_normalizations SET state='running',claim_token=claim_token+1,attempts=attempts+1,
 lease_until=clock_timestamp()+interval '90 seconds',reason=NULL,updated_at=clock_timestamp()
 WHERE id=n.id RETURNING * INTO n;
 INSERT INTO app.audit_events(id,organization_id,actor_kind,service_name,event_type,correlation_id,metadata)
 VALUES(gen_random_uuid(),n.organization_id,'service','evidence-normalizer','normalization_claimed',gen_random_uuid(),jsonb_build_object('document_id',n.document_id,'claim_token',n.claim_token));
 RETURN jsonb_build_object('organization_id',n.organization_id,'document_id',n.document_id,'normalization_id',n.id,'claim_token',n.claim_token);
END $$;

CREATE FUNCTION app.normalization_descriptor(p_org uuid,p_document uuid,p_token bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE result jsonb;
BEGIN
 PERFORM id FROM app.organizations WHERE id=p_org AND validation_enabled FOR SHARE;
 IF NOT FOUND THEN RETURN NULL; END IF;
 SELECT jsonb_build_object('organization_id',d.organization_id,'document_id',d.id,'occurrence_id',d.occurrence_id,
 'normalization_id',n.id,'claim_token',n.claim_token,'storage_key',d.storage_key,'byte_count',d.byte_count,'content_hash',d.content_hash,'profile',v.detected_profile)
 INTO result FROM app.document_normalizations n
 JOIN app.documents d ON d.organization_id=n.organization_id AND d.id=n.document_id
 JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 JOIN app.intake_operations i ON i.organization_id=d.organization_id AND i.occurrence_id=d.occurrence_id AND i.state='admitted'
 WHERE n.organization_id=p_org AND n.document_id=p_document AND n.claim_token=p_token AND n.state='running' AND n.lease_until>clock_timestamp()
 AND d.state IN ('validated','finalized') AND v.state='succeeded' AND v.policy_version=n.policy_version AND v.validated_hash=n.validated_hash AND d.content_hash=n.validated_hash;
 RETURN result;
END $$;

CREATE FUNCTION app.renew_normalization(p_org uuid,p_document uuid,p_token bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF app.normalization_descriptor(p_org,p_document,p_token) IS NULL THEN RETURN false; END IF;
 UPDATE app.document_normalizations SET lease_until=clock_timestamp()+interval '90 seconds'
 WHERE organization_id=p_org AND document_id=p_document AND claim_token=p_token AND state='running' AND lease_until>clock_timestamp();
 RETURN FOUND;
END $$;

CREATE FUNCTION app.fail_normalization(p_org uuid,p_document uuid,p_token bigint,p_reason text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE n app.document_normalizations; outcome text;
BEGIN
 IF app.normalization_descriptor(p_org,p_document,p_token) IS NULL THEN RETURN false; END IF;
 SELECT * INTO n FROM app.document_normalizations WHERE organization_id=p_org AND document_id=p_document FOR UPDATE;
 IF n.state<>'running' OR n.claim_token<>p_token OR n.lease_until<=clock_timestamp() THEN RETURN false; END IF;
 IF p_reason NOT IN ('invalid_mapping','unsupported_layout','extraction_deferred','normalization_resource_limit','storage_integrity','dependency_unavailable') OR p_reason IS NULL THEN
  RAISE EXCEPTION 'invalid normalization reason' USING ERRCODE='22023';
 END IF;
 outcome:=CASE p_reason WHEN 'dependency_unavailable' THEN 'retry_wait' WHEN 'extraction_deferred' THEN 'deferred' ELSE 'failed' END;
 UPDATE app.document_normalizations SET state=outcome,reason=p_reason,lease_until=NULL,
 next_attempt_at=clock_timestamp()+make_interval(secs=>least(60.0,2.0*power(2.0,least(attempts-1,5)))),updated_at=clock_timestamp()
 WHERE id=n.id;
 INSERT INTO app.audit_events(id,organization_id,actor_kind,service_name,event_type,correlation_id,metadata)
 VALUES(gen_random_uuid(),p_org,'service','evidence-normalizer','normalization_'||outcome,gen_random_uuid(),jsonb_build_object('document_id',p_document,'reason',p_reason));
 RETURN true;
END $$;

ALTER FUNCTION app.claim_normalization() OWNER TO xs_gate;
ALTER FUNCTION app.normalization_descriptor(uuid,uuid,bigint) OWNER TO xs_gate;
ALTER FUNCTION app.renew_normalization(uuid,uuid,bigint) OWNER TO xs_gate;
ALTER FUNCTION app.fail_normalization(uuid,uuid,bigint,text) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.claim_normalization(),app.normalization_descriptor(uuid,uuid,bigint),app.renew_normalization(uuid,uuid,bigint),app.fail_normalization(uuid,uuid,bigint,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.claim_normalization(),app.normalization_descriptor(uuid,uuid,bigint),app.renew_normalization(uuid,uuid,bigint),app.fail_normalization(uuid,uuid,bigint,text) TO xs_app;
