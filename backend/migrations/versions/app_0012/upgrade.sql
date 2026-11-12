CREATE TABLE app.batch_finalizations (
 id uuid PRIMARY KEY,
 organization_id uuid NOT NULL,
 batch_id uuid NOT NULL,
 idempotency_key text NOT NULL CHECK(length(idempotency_key) BETWEEN 1 AND 256),
 fingerprint_version integer NOT NULL DEFAULT 1 CHECK(fingerprint_version=1),
 payload jsonb NOT NULL,
 payload_fingerprint app.fingerprint NOT NULL,
 user_id uuid NOT NULL REFERENCES app.users(id),
 correlation_id uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(organization_id,batch_id),
 UNIQUE(organization_id,batch_id,idempotency_key),
 UNIQUE(organization_id,batch_id,id),
 FOREIGN KEY(organization_id,batch_id) REFERENCES app.batches(organization_id,id)
);
CREATE TABLE app.batch_finalization_documents (
 organization_id uuid NOT NULL,
 batch_id uuid NOT NULL,
 finalization_id uuid NOT NULL,
 document_id uuid NOT NULL,
 disposition text NOT NULL CHECK(disposition IN ('included','excluded')),
 PRIMARY KEY(organization_id,document_id),
 FOREIGN KEY(organization_id,batch_id,finalization_id) REFERENCES app.batch_finalizations(organization_id,batch_id,id),
 FOREIGN KEY(organization_id,document_id) REFERENCES app.documents(organization_id,id)
);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['batch_finalizations','batch_finalization_documents'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY owner_read ON app.%I FOR SELECT TO xs_app USING(app.member_access(organization_id))',t);
  EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING(true) WITH CHECK(true)',t);
  EXECUTE format('GRANT SELECT ON app.%I TO xs_app',t);
  EXECUTE format('GRANT SELECT,INSERT ON app.%I TO xs_gate',t);
  EXECUTE format('CREATE TRIGGER immutable_finalization BEFORE UPDATE OR DELETE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite()',t);
 END LOOP;
END $$;

CREATE FUNCTION app.finalize_owner_batch(p_org uuid,p_batch uuid,p_key text,p_included uuid[],p_excluded uuid[],p_correlation uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE b app.batches; f app.batch_finalizations; payload jsonb; inc uuid[]; exc uuid[]; result jsonb; d record; valid boolean;
BEGIN
 IF NOT app.member_access(p_org,true) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 SELECT * INTO b FROM app.batches WHERE organization_id=p_org AND id=p_batch FOR UPDATE;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 IF p_key IS NULL OR length(p_key) NOT BETWEEN 1 AND 256 OR p_included IS NULL OR p_excluded IS NULL
 OR cardinality(p_included)=0 OR array_position(p_included,NULL) IS NOT NULL OR array_position(p_excluded,NULL) IS NOT NULL
 OR cardinality(p_included)<>(SELECT count(DISTINCT x) FROM unnest(p_included) x)
 OR cardinality(p_excluded)<>(SELECT count(DISTINCT x) FROM unnest(p_excluded) x)
 OR p_included && p_excluded THEN RETURN jsonb_build_object('error','invalid_intake'); END IF;
 SELECT array_agg(x ORDER BY x) INTO inc FROM unnest(p_included) x;
 SELECT coalesce(array_agg(x ORDER BY x),'{}'::uuid[]) INTO exc FROM unnest(p_excluded) x;
 payload:=jsonb_build_object('included_document_ids',inc,'excluded_document_ids',exc);
 SELECT * INTO f FROM app.batch_finalizations WHERE organization_id=p_org AND batch_id=p_batch;
 IF FOUND THEN
  IF f.idempotency_key<>p_key THEN RETURN jsonb_build_object('error','batch_closed'); END IF;
  IF f.payload<>payload THEN RETURN jsonb_build_object('error','idempotency_conflict'); END IF;
  RETURN jsonb_build_object('receipt',jsonb_build_object('id',f.id,'batch_id',p_batch,'state','ready','user_id',f.user_id,'created_at',f.created_at)||f.payload,'replay',true);
 END IF;
 IF b.state<>'staging' THEN RETURN jsonb_build_object('error','batch_closed'); END IF;
 -- Lock the administrative fence before validation rows, as finish_validation does.
 PERFORM id FROM app.organizations WHERE id=p_org AND validation_enabled FOR SHARE;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','batch_not_ready'); END IF;
 IF EXISTS(SELECT 1 FROM app.intake_operations o JOIN app.intake_attempts a ON a.organization_id=o.organization_id AND a.operation_id=o.id
 WHERE o.organization_id=p_org AND o.batch_id=p_batch AND a.kind='initial' AND a.state='receiving' AND a.deadline>clock_timestamp()) THEN
  RETURN jsonb_build_object('error','batch_not_ready'); END IF;
 IF (SELECT count(*) FROM app.documents doc JOIN app.ingestion_occurrences o ON o.organization_id=doc.organization_id AND o.id=doc.occurrence_id
 WHERE o.organization_id=p_org AND o.batch_id=p_batch)<>cardinality(inc)+cardinality(exc) THEN RETURN jsonb_build_object('error','batch_not_ready'); END IF;
 -- Validation -> document lock order matches validation publication. Initial upload admission holds the batch lock.
 FOR d IN SELECT doc.id,doc.occurrence_id FROM app.documents doc JOIN app.ingestion_occurrences o ON o.organization_id=doc.organization_id AND o.id=doc.occurrence_id
 WHERE o.organization_id=p_org AND o.batch_id=p_batch ORDER BY doc.id LOOP
  IF NOT (d.id=ANY(inc) OR d.id=ANY(exc)) THEN RETURN jsonb_build_object('error','batch_not_ready'); END IF;
  PERFORM document_id FROM app.document_validations WHERE organization_id=p_org AND document_id=d.id FOR SHARE;
  PERFORM id FROM app.documents WHERE organization_id=p_org AND id=d.id FOR UPDATE;
  IF NOT EXISTS(SELECT 1 FROM app.intake_operations WHERE organization_id=p_org AND occurrence_id=d.occurrence_id AND state='admitted') THEN RETURN jsonb_build_object('error','batch_not_ready'); END IF;
  SELECT EXISTS(SELECT 1 FROM app.documents doc JOIN app.document_validations v ON v.organization_id=doc.organization_id AND v.document_id=doc.id
   WHERE doc.organization_id=p_org AND doc.id=d.id AND
   ((d.id=ANY(inc) AND doc.state='validated' AND v.state='succeeded' AND v.validated_hash=doc.content_hash AND v.policy_version='evidence-v1' AND doc.byte_count BETWEEN 1 AND 10000000)
   OR (d.id=ANY(exc) AND doc.state='failed' AND v.state='failed'))) INTO valid;
  IF NOT valid THEN RETURN jsonb_build_object('error','batch_not_ready'); END IF;
 END LOOP;
 INSERT INTO app.batch_finalizations(id,organization_id,batch_id,idempotency_key,payload,payload_fingerprint,user_id,correlation_id)
 VALUES(gen_random_uuid(),p_org,p_batch,p_key,payload,encode(sha256(convert_to(payload::text,'UTF8')),'hex'),app.context_uuid('xsyncrai.user_id'),p_correlation) RETURNING * INTO f;
 INSERT INTO app.batch_finalization_documents SELECT p_org,p_batch,f.id,x,'included' FROM unnest(inc) x;
 INSERT INTO app.batch_finalization_documents SELECT p_org,p_batch,f.id,x,'excluded' FROM unnest(exc) x;
 UPDATE app.documents SET state='finalized',finalized_at=f.created_at WHERE organization_id=p_org AND id=ANY(inc);
 UPDATE app.batches SET state='ready' WHERE organization_id=p_org AND id=p_batch;
 INSERT INTO app.audit_events(id,organization_id,actor_kind,user_id,event_type,correlation_id,metadata)
 VALUES(gen_random_uuid(),p_org,'owner',f.user_id,'batch_finalized',p_correlation,jsonb_build_object('batch_id',p_batch,'receipt_id',f.id,'included_count',cardinality(inc),'excluded_count',cardinality(exc),'version',1));
 RETURN jsonb_build_object('receipt',jsonb_build_object('id',f.id,'batch_id',p_batch,'state','ready','user_id',f.user_id,'created_at',f.created_at)||payload,'replay',false);
END $$;
ALTER FUNCTION app.finalize_owner_batch(uuid,uuid,text,uuid[],uuid[],uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.finalize_owner_batch(uuid,uuid,text,uuid[],uuid[],uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.finalize_owner_batch(uuid,uuid,text,uuid[],uuid[],uuid) TO xs_app;

CREATE FUNCTION app.finalization_audit_insert() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF NEW.event_type='batch_finalized' THEN
  IF jsonb_typeof(NEW.metadata)<>'object' OR (SELECT count(*) FROM jsonb_object_keys(NEW.metadata))<>5
  OR NOT NEW.metadata ?& ARRAY['batch_id','receipt_id','included_count','excluded_count','version']
  OR NOT EXISTS(SELECT 1 FROM app.batch_finalizations f WHERE f.organization_id=NEW.organization_id AND f.id=(NEW.metadata->>'receipt_id')::uuid AND f.batch_id=(NEW.metadata->>'batch_id')::uuid AND f.user_id=NEW.user_id AND f.correlation_id=NEW.correlation_id)
  OR NEW.metadata->>'version'<>'1' OR (NEW.metadata->>'included_count') !~ '^[0-9]{1,12}$' OR (NEW.metadata->>'excluded_count') !~ '^[0-9]{1,12}$' THEN RAISE EXCEPTION 'invalid finalization audit' USING ERRCODE='22023'; END IF;
  INSERT INTO app.intake_event_context(event_id,organization_id,batch_id,context_quality,created_at)
  VALUES(NEW.id,NEW.organization_id,(NEW.metadata->>'batch_id')::uuid,'current',NEW.created_at);
 END IF;
 RETURN NEW;
END $$;
ALTER FUNCTION app.finalization_audit_insert() OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.finalization_audit_insert() FROM PUBLIC;
CREATE TRIGGER finalization_audit_publish AFTER INSERT ON app.audit_events FOR EACH ROW EXECUTE FUNCTION app.finalization_audit_insert();
