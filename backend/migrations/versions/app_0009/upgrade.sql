-- Explicit organization validation fence, controlled only by administration.
ALTER TABLE app.organizations ADD COLUMN validation_enabled boolean NOT NULL DEFAULT true;
GRANT UPDATE(validation_enabled) ON app.organizations TO xs_gate;
CREATE TABLE app.document_validations (
 document_id uuid PRIMARY KEY,
 organization_id uuid NOT NULL,
 state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','running','retry_wait','succeeded','failed')),
 claim_token bigint NOT NULL DEFAULT 0 CHECK (claim_token>=0),
 lease_until timestamptz,
 attempts integer NOT NULL DEFAULT 0 CHECK (attempts>=0),
 next_attempt_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 policy_version text NOT NULL DEFAULT 'evidence-v1' CHECK (policy_version='evidence-v1'),
 detected_profile text CHECK (detected_profile IN ('pdf','csv','txt','eml')),
 reason text CHECK (reason IN ('empty_file','type_mismatch','malformed_content','unsupported_content','unsafe_content','malware_detected','validation_resource_limit','storage_integrity','scanner_unavailable','scanner_error')),
 validated_hash app.fingerprint,
 scanner_version text CHECK (length(scanner_version)<=200),
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY (organization_id,document_id) REFERENCES app.documents(organization_id,id),
 CHECK ((state='running')=(lease_until IS NOT NULL)),
 CHECK (state<>'succeeded' OR (validated_hash IS NOT NULL AND detected_profile IS NOT NULL AND reason IS NULL)),
 CHECK (state NOT IN ('failed','retry_wait') OR reason IS NOT NULL),
 CHECK (state<>'retry_wait' OR reason IN ('scanner_unavailable','scanner_error'))
);
CREATE INDEX validation_due ON app.document_validations(next_attempt_at,document_id) WHERE state IN ('pending','running','retry_wait');
ALTER TABLE app.document_validations ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.document_validations FORCE ROW LEVEL SECURITY;
CREATE POLICY gate_access ON app.document_validations TO xs_gate USING (true) WITH CHECK (true);
CREATE POLICY owner_read ON app.document_validations FOR SELECT TO xs_app USING (app.member_access(organization_id));
GRANT SELECT ON app.document_validations TO xs_app;
GRANT SELECT,INSERT,UPDATE ON app.document_validations TO xs_gate;
GRANT SELECT ON app.intake_operations,app.intake_attempts TO xs_gate;
CREATE POLICY gate_lookup ON app.intake_operations FOR SELECT TO xs_gate USING (true);
CREATE POLICY gate_lookup ON app.intake_attempts FOR SELECT TO xs_gate USING (true);

CREATE FUNCTION app.claim_validation() RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE d app.documents; v app.document_validations;
BEGIN
 -- A bounded durable discovery pass includes pre-023 staged owner admissions.
 INSERT INTO app.document_validations(document_id,organization_id)
 SELECT doc.id,doc.organization_id FROM app.documents doc
 JOIN app.intake_operations op ON op.organization_id=doc.organization_id AND op.occurrence_id=doc.occurrence_id AND op.state='admitted'
 JOIN app.organizations org ON org.id=doc.organization_id AND org.validation_enabled
 WHERE doc.state='staged' AND NOT EXISTS (SELECT 1 FROM app.document_validations x WHERE x.document_id=doc.id)
 ORDER BY doc.created_at,doc.id LIMIT 100 ON CONFLICT DO NOTHING;
 SELECT doc.* INTO d FROM app.document_validations x
 JOIN app.documents doc ON doc.id=x.document_id AND doc.organization_id=x.organization_id
 JOIN app.organizations org ON org.id=x.organization_id AND org.validation_enabled
 JOIN app.intake_operations op ON op.organization_id=doc.organization_id AND op.occurrence_id=doc.occurrence_id AND op.state='admitted'
 WHERE doc.state IN ('staged','quarantined') AND ((x.state IN ('pending','retry_wait') AND x.next_attempt_at<=clock_timestamp()) OR (x.state='running' AND x.lease_until<=clock_timestamp()))
 ORDER BY x.next_attempt_at,x.document_id LIMIT 1 FOR UPDATE OF x SKIP LOCKED;
 IF NOT FOUND THEN RETURN NULL; END IF;
 -- Organization row lock serializes the explicit administrative fence with claims.
 PERFORM id FROM app.organizations WHERE id=d.organization_id AND validation_enabled FOR SHARE;
 IF NOT FOUND THEN RETURN NULL; END IF;
 UPDATE app.document_validations SET state='running',claim_token=claim_token+1,
 lease_until=clock_timestamp()+interval '120 seconds',attempts=attempts+1,reason=NULL,updated_at=clock_timestamp()
 WHERE document_id=d.id RETURNING * INTO v;
 UPDATE app.documents SET state='quarantined',failure_code=NULL WHERE id=d.id;
 INSERT INTO app.audit_events(id,organization_id,actor_kind,service_name,event_type,correlation_id,metadata)
 VALUES(gen_random_uuid(),d.organization_id,'service','evidence-validator','validation_claimed',gen_random_uuid(),jsonb_build_object('document_id',d.id,'claim_token',v.claim_token));
 RETURN jsonb_build_object('document_id',d.id,'organization_id',d.organization_id,'storage_key',d.storage_key,'filename',d.filename,'content_hash',d.content_hash,'byte_count',d.byte_count,'claim_token',v.claim_token,'attempts',v.attempts,
 'file_count',(SELECT count(*) FROM app.documents WHERE organization_id=d.organization_id AND occurrence_id=d.occurrence_id),
 'aggregate_bytes',(SELECT sum(byte_count) FROM app.documents WHERE organization_id=d.organization_id AND occurrence_id=d.occurrence_id));
END $$;
CREATE FUNCTION app.renew_validation(p_org uuid,p_document uuid,p_token bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 PERFORM id FROM app.organizations WHERE id=p_org AND validation_enabled FOR SHARE;
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE app.document_validations SET lease_until=clock_timestamp()+interval '120 seconds'
 WHERE organization_id=p_org AND document_id=p_document AND state='running' AND claim_token=p_token AND lease_until>clock_timestamp();
 RETURN FOUND;
END $$;
CREATE FUNCTION app.finish_validation(p_org uuid,p_document uuid,p_token bigint,p_reason text,p_profile text,p_hash text,p_scanner text DEFAULT NULL) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE v app.document_validations; d app.documents; result_state text;
BEGIN
 PERFORM id FROM app.organizations WHERE id=p_org AND validation_enabled FOR SHARE;
 IF NOT FOUND THEN RETURN false; END IF;
 SELECT * INTO v FROM app.document_validations WHERE organization_id=p_org AND document_id=p_document FOR UPDATE;
 IF NOT FOUND OR v.state<>'running' OR v.claim_token<>p_token OR v.lease_until<=clock_timestamp() THEN RETURN false; END IF;
 SELECT * INTO d FROM app.documents WHERE organization_id=p_org AND id=p_document FOR UPDATE;
 IF d.state<>'quarantined' OR NOT EXISTS (SELECT 1 FROM app.intake_operations WHERE organization_id=p_org AND occurrence_id=d.occurrence_id AND state='admitted') THEN RETURN false; END IF;
 IF p_reason IS NULL AND (p_profile IS NULL OR p_hash IS NULL OR p_hash IS DISTINCT FROM d.content_hash) THEN RAISE EXCEPTION 'invalid validation attestation' USING ERRCODE='22023'; END IF;
 result_state:=CASE WHEN p_reason IS NULL THEN 'succeeded' WHEN p_reason IN ('scanner_unavailable','scanner_error') THEN 'retry_wait' ELSE 'failed' END;
 UPDATE app.document_validations SET state=result_state,lease_until=NULL,reason=p_reason,detected_profile=p_profile,scanner_version=p_scanner,
 validated_hash=CASE WHEN result_state='succeeded' THEN p_hash ELSE NULL END,
 next_attempt_at=clock_timestamp()+make_interval(secs=>least(300.0,5.0*power(2.0,least(attempts-1,6))) * (0.8+random()*0.4)),updated_at=clock_timestamp()
 WHERE document_id=p_document;
 UPDATE app.documents SET state=CASE result_state WHEN 'succeeded' THEN 'validated' WHEN 'failed' THEN 'failed' ELSE 'quarantined' END,
 failure_code=CASE WHEN result_state='failed' THEN p_reason ELSE NULL END WHERE id=p_document;
 INSERT INTO app.audit_events(id,organization_id,actor_kind,service_name,event_type,correlation_id,metadata)
 VALUES(gen_random_uuid(),p_org,'service','evidence-validator','validation_'||result_state,gen_random_uuid(),jsonb_build_object('document_id',p_document,'claim_token',p_token,'reason',p_reason));
 RETURN true;
END $$;
ALTER FUNCTION app.claim_validation() OWNER TO xs_gate;
ALTER FUNCTION app.renew_validation(uuid,uuid,bigint) OWNER TO xs_gate;
ALTER FUNCTION app.finish_validation(uuid,uuid,bigint,text,text,text,text) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.claim_validation(),app.renew_validation(uuid,uuid,bigint),app.finish_validation(uuid,uuid,bigint,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.claim_validation(),app.renew_validation(uuid,uuid,bigint),app.finish_validation(uuid,uuid,bigint,text,text,text,text) TO xs_app;
