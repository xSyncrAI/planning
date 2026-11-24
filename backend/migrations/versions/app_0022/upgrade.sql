CREATE TABLE app.pdf_preparation_work (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 organization_id uuid NOT NULL,
 document_id uuid NOT NULL,
 validated_hash app.fingerprint NOT NULL,
 policy_version text NOT NULL CHECK(policy_version='evidence-v1'),
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','running','retry_wait','succeeded','failed')),
 claim_token bigint NOT NULL DEFAULT 0 CHECK(claim_token>=0),
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts>=0),
 lease_until timestamptz,
 next_attempt_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 reason text CHECK(reason IN ('unsupported_layout','pdf_preparation_resource_limit','pdf_preparation_failed','pdf_preparation_unavailable','storage_integrity','dependency_unavailable')),
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(organization_id,id), UNIQUE(organization_id,document_id),
 FOREIGN KEY(organization_id,document_id) REFERENCES app.documents(organization_id,id),
 CHECK((state='running')=(lease_until IS NOT NULL)),
 CHECK((state IN ('failed','retry_wait'))=(reason IS NOT NULL))
);
CREATE INDEX pdf_preparation_due ON app.pdf_preparation_work(next_attempt_at,document_id) WHERE state IN ('pending','retry_wait','running');
CREATE TABLE app.pdf_preparations (
 id uuid PRIMARY KEY,
 organization_id uuid NOT NULL,
 document_id uuid NOT NULL,
 source_record_id uuid NOT NULL,
 content_hash app.fingerprint NOT NULL,
 preparation_fingerprint app.fingerprint NOT NULL,
 parser_version text NOT NULL,
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object' AND octet_length(payload::text)<=524288),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(organization_id,id), UNIQUE(organization_id,document_id),
 FOREIGN KEY(organization_id,id) REFERENCES app.pdf_preparation_work(organization_id,id),
 FOREIGN KEY(organization_id,document_id) REFERENCES app.documents(organization_id,id),
 FOREIGN KEY(organization_id,source_record_id) REFERENCES app.source_records(organization_id,id)
);
CREATE TABLE app.pdf_preparation_lines (
 organization_id uuid NOT NULL,
 preparation_id uuid NOT NULL,
 source_row_id uuid NOT NULL,
 technical_ordinal integer NOT NULL CHECK(technical_ordinal BETWEEN 1 AND 5),
 PRIMARY KEY(organization_id,preparation_id,technical_ordinal),
 UNIQUE(organization_id,source_row_id),
 FOREIGN KEY(organization_id,preparation_id) REFERENCES app.pdf_preparations(organization_id,id),
 FOREIGN KEY(organization_id,source_row_id) REFERENCES app.source_rows(organization_id,id)
);
CREATE TABLE app.pdf_interpretations (
 id uuid PRIMARY KEY,
 organization_id uuid NOT NULL,
 document_id uuid NOT NULL,
 preparation_id uuid NOT NULL,
 content_fingerprint app.fingerprint NOT NULL,
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object' AND octet_length(payload::text)<=2097152),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(organization_id,id),
 FOREIGN KEY(organization_id,document_id) REFERENCES app.documents(organization_id,id),
 FOREIGN KEY(organization_id,preparation_id) REFERENCES app.pdf_preparations(organization_id,id)
);
CREATE TABLE app.analysis_pdf_interpretations (
 organization_id uuid NOT NULL,
 result_id uuid NOT NULL,
 interpretation_id uuid NOT NULL,
 PRIMARY KEY(organization_id,result_id,interpretation_id),
 FOREIGN KEY(organization_id,result_id) REFERENCES app.analysis_results(organization_id,id),
 FOREIGN KEY(organization_id,interpretation_id) REFERENCES app.pdf_interpretations(organization_id,id)
);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['pdf_preparation_work','pdf_preparations','pdf_preparation_lines','pdf_interpretations','analysis_pdf_interpretations'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING (true) WITH CHECK (true)',t);
  EXECUTE format('CREATE POLICY member_read ON app.%I FOR SELECT TO xs_app USING (app.member_access(organization_id))',t);
  EXECUTE format('GRANT SELECT ON app.%I TO xs_app',t);
  EXECUTE format('GRANT SELECT,INSERT ON app.%I TO xs_gate',t);
  IF t<>'pdf_preparation_work' THEN
   EXECUTE format('CREATE TRIGGER immutable_pdf_output BEFORE UPDATE OR DELETE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite()',t);
  END IF;
 END LOOP;
END $$;
GRANT UPDATE ON app.pdf_preparation_work TO xs_gate;

CREATE FUNCTION app.claim_pdf_preparation() RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE n app.pdf_preparation_work;
BEGIN
 INSERT INTO app.pdf_preparation_work(organization_id,document_id,validated_hash,policy_version)
 SELECT d.organization_id,d.id,v.validated_hash,v.policy_version FROM app.documents d
 JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 JOIN app.organizations o ON o.id=d.organization_id AND o.validation_enabled
 JOIN app.intake_operations i ON i.organization_id=d.organization_id AND i.occurrence_id=d.occurrence_id AND i.state='admitted'
 WHERE d.state IN ('validated','finalized') AND v.state='succeeded' AND v.detected_profile='pdf'
 AND v.policy_version='evidence-v1' AND v.validated_hash=d.content_hash
 AND NOT EXISTS(SELECT 1 FROM app.pdf_preparation_work x WHERE x.organization_id=d.organization_id AND x.document_id=d.id)
 ORDER BY d.created_at,d.id LIMIT 100 ON CONFLICT DO NOTHING;
 SELECT x.* INTO n FROM app.pdf_preparation_work x
 JOIN app.documents d ON d.organization_id=x.organization_id AND d.id=x.document_id
 JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 JOIN app.organizations o ON o.id=d.organization_id AND o.validation_enabled
 JOIN app.intake_operations i ON i.organization_id=d.organization_id AND i.occurrence_id=d.occurrence_id AND i.state='admitted'
 WHERE d.state IN ('validated','finalized') AND v.state='succeeded' AND v.detected_profile='pdf'
 AND v.policy_version=x.policy_version AND v.validated_hash=x.validated_hash AND d.content_hash=x.validated_hash
 AND ((x.state IN ('pending','retry_wait') AND x.next_attempt_at<=clock_timestamp()) OR (x.state='running' AND x.lease_until<=clock_timestamp()))
 ORDER BY x.next_attempt_at,x.document_id LIMIT 1 FOR UPDATE OF x SKIP LOCKED;
 IF NOT FOUND THEN RETURN NULL; END IF;
 PERFORM id FROM app.organizations WHERE id=n.organization_id AND validation_enabled FOR SHARE;
 IF NOT FOUND THEN RETURN NULL; END IF;
 UPDATE app.pdf_preparation_work SET state='running',claim_token=claim_token+1,attempts=attempts+1,
 lease_until=clock_timestamp()+interval '90 seconds',reason=NULL,updated_at=clock_timestamp() WHERE id=n.id RETURNING * INTO n;
 RETURN jsonb_build_object('organization_id',n.organization_id,'document_id',n.document_id,'preparation_id',n.id,'claim_token',n.claim_token);
END $$;

CREATE FUNCTION app.pdf_preparation_descriptor(p_org uuid,p_document uuid,p_token bigint) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE result jsonb;
BEGIN
 PERFORM id FROM app.organizations WHERE id=p_org AND validation_enabled FOR SHARE;
 IF NOT FOUND THEN RETURN NULL; END IF;
 SELECT jsonb_build_object('organization_id',d.organization_id,'document_id',d.id,'occurrence_id',d.occurrence_id,
 'preparation_id',n.id,'claim_token',n.claim_token,'storage_key',d.storage_key,'byte_count',d.byte_count,'content_hash',d.content_hash,'profile','pdf') INTO result
 FROM app.pdf_preparation_work n JOIN app.documents d ON d.organization_id=n.organization_id AND d.id=n.document_id
 JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
 JOIN app.intake_operations i ON i.organization_id=d.organization_id AND i.occurrence_id=d.occurrence_id AND i.state='admitted'
 WHERE n.organization_id=p_org AND n.document_id=p_document AND n.claim_token=p_token AND n.state='running' AND n.lease_until>clock_timestamp()
 AND d.state IN ('validated','finalized') AND v.state='succeeded' AND v.detected_profile='pdf'
 AND v.policy_version=n.policy_version AND v.validated_hash=n.validated_hash AND d.content_hash=n.validated_hash;
 RETURN result;
END $$;

CREATE FUNCTION app.renew_pdf_preparation(p_org uuid,p_document uuid,p_token bigint) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF app.pdf_preparation_descriptor(p_org,p_document,p_token) IS NULL THEN RETURN false; END IF;
 UPDATE app.pdf_preparation_work SET lease_until=clock_timestamp()+interval '90 seconds' WHERE organization_id=p_org AND document_id=p_document AND claim_token=p_token AND state='running' AND lease_until>clock_timestamp();
 RETURN FOUND;
END $$;

CREATE FUNCTION app.fail_pdf_preparation(p_org uuid,p_document uuid,p_token bigint,p_reason text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF app.pdf_preparation_descriptor(p_org,p_document,p_token) IS NULL THEN RETURN false; END IF;
 IF p_reason IS NULL OR p_reason NOT IN ('unsupported_layout','pdf_preparation_resource_limit','pdf_preparation_failed','pdf_preparation_unavailable','storage_integrity','dependency_unavailable') THEN RAISE EXCEPTION 'invalid PDF preparation failure' USING ERRCODE='22023'; END IF;
 UPDATE app.pdf_preparation_work SET state=CASE WHEN p_reason IN ('dependency_unavailable','pdf_preparation_unavailable') THEN 'retry_wait' ELSE 'failed' END,reason=p_reason,lease_until=NULL,next_attempt_at=clock_timestamp()+interval '10 seconds',updated_at=clock_timestamp()
 WHERE organization_id=p_org AND document_id=p_document AND claim_token=p_token AND state='running' AND lease_until>clock_timestamp();
 RETURN FOUND;
END $$;

CREATE FUNCTION app.publish_pdf_preparation(p_org uuid,p_document uuid,p_token bigint,p_payload jsonb,p_fingerprint text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE n app.pdf_preparation_work; d app.documents; source uuid; row_id uuid; ordinal integer; line_count integer; region jsonb; paths jsonb;
BEGIN
 IF app.pdf_preparation_descriptor(p_org,p_document,p_token) IS NULL THEN RETURN false; END IF;
 SELECT * INTO n FROM app.pdf_preparation_work WHERE organization_id=p_org AND document_id=p_document FOR UPDATE;
 IF n.state<>'running' OR n.claim_token<>p_token OR n.lease_until<=clock_timestamp() THEN RETURN false; END IF;
 SELECT * INTO d FROM app.documents WHERE organization_id=p_org AND id=p_document FOR SHARE;
 PERFORM document_id FROM app.document_validations WHERE organization_id=p_org AND document_id=p_document AND state='succeeded' AND detected_profile='pdf' AND validated_hash=n.validated_hash AND policy_version=n.policy_version FOR SHARE;
 IF NOT FOUND OR d.content_hash<>n.validated_hash OR d.state NOT IN ('validated','finalized') THEN RETURN false; END IF;
 PERFORM id FROM app.intake_operations WHERE organization_id=p_org AND occurrence_id=d.occurrence_id AND state='admitted' FOR SHARE;
 IF NOT FOUND THEN RETURN false; END IF;
 IF jsonb_typeof(p_payload) IS DISTINCT FROM 'object' OR octet_length(p_payload::text)>524288
 OR p_fingerprint IS DISTINCT FROM app.analysis_fingerprint(p_payload)
 OR p_payload->>'parser_version' IS DISTINCT FROM 'pdf-regions-v1/pdfplumber-0.11.10'
 OR NOT coalesce(p_payload->>'layout' IN ('P1','P2'),false)
 OR (SELECT array_agg(k ORDER BY k) FROM jsonb_object_keys(p_payload) k)<>ARRAY['field_paths','layout','line_count','parser_version','regions']::text[]
 OR jsonb_typeof(p_payload->'regions') IS DISTINCT FROM 'array' OR jsonb_typeof(p_payload->'field_paths') IS DISTINCT FROM 'array'
 OR jsonb_typeof(p_payload->'line_count') IS DISTINCT FROM 'number' OR (p_payload->>'line_count')!~'^[1-5]$'
 THEN RAISE EXCEPTION 'invalid PDF preparation' USING ERRCODE='22023'; END IF;
 line_count:=(p_payload->>'line_count')::integer; paths:=p_payload->'field_paths';
 IF jsonb_array_length(p_payload->'regions') NOT BETWEEN 1 AND 2048 OR jsonb_array_length(paths) NOT BETWEEN 1 AND 100
 OR (SELECT count(*)<>count(DISTINCT x->>'region') FROM jsonb_array_elements(p_payload->'regions') x)
 OR (SELECT count(*)<>count(DISTINCT x) FROM jsonb_array_elements(paths) x)
 OR EXISTS(SELECT 1 FROM jsonb_array_elements(paths) x WHERE jsonb_typeof(x)<>'string' OR (x#>>'{}')!~'^(header\.[a-z_]+|lines\.[1-5]\.[a-z_]+)$')
 THEN RAISE EXCEPTION 'invalid PDF anchors' USING ERRCODE='22023'; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements_text(paths) x WHERE CASE WHEN x LIKE 'lines.%' THEN split_part(x,'.',2)::integer>line_count ELSE false END) THEN RAISE EXCEPTION 'unexpected PDF line anchor' USING ERRCODE='22023'; END IF;
 FOR ordinal IN 1..line_count LOOP
  IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements_text(paths) x WHERE x LIKE 'lines.'||ordinal||'.%') THEN RAISE EXCEPTION 'missing PDF line anchor' USING ERRCODE='22023'; END IF;
 END LOOP;
 FOR region IN SELECT value FROM jsonb_array_elements(p_payload->'regions') LOOP
  IF jsonb_typeof(region)<>'object' OR (SELECT array_agg(k ORDER BY k) FROM jsonb_object_keys(region) k)<>ARRAY['bbox','field_path','page','region','text']::text[]
  OR region->'page' IS DISTINCT FROM '1'::jsonb OR NOT coalesce(region->>'region'~'^r[1-9][0-9]{0,5}$',false)
  OR NOT (paths ? (region->>'field_path')) OR jsonb_typeof(region->'text') IS DISTINCT FROM 'string'
  OR length(region->>'text') NOT BETWEEN 1 AND 100000 OR jsonb_typeof(region->'bbox') IS DISTINCT FROM 'array'
  OR jsonb_array_length(region->'bbox')<>4 OR EXISTS(SELECT 1 FROM jsonb_array_elements(region->'bbox') x WHERE jsonb_typeof(x)<>'number' OR (x#>>'{}')::numeric NOT BETWEEN 0 AND 100000)
  OR (region->'bbox'->>0)::numeric>(region->'bbox'->>2)::numeric OR (region->'bbox'->>1)::numeric>(region->'bbox'->>3)::numeric
  THEN RAISE EXCEPTION 'invalid PDF region' USING ERRCODE='22023'; END IF;
 END LOOP;
 IF n.lease_until<=clock_timestamp() THEN RETURN false; END IF;
 source:=gen_random_uuid();
 INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version) VALUES(source,p_org,p_document,'invoice','technical:pdf-invoice','fixture-v0.1');
 INSERT INTO app.pdf_preparations(id,organization_id,document_id,source_record_id,content_hash,preparation_fingerprint,parser_version,payload) VALUES(n.id,p_org,p_document,source,n.validated_hash,p_fingerprint,p_payload->>'parser_version',p_payload);
 FOR ordinal IN 1..line_count LOOP
  row_id:=gen_random_uuid();
  INSERT INTO app.source_rows(id,organization_id,source_record_id,record_number,claimed_line_number,payload_raw,fields_raw) VALUES(row_id,p_org,source,ordinal,NULL,'{}','{}');
  INSERT INTO app.pdf_preparation_lines VALUES(p_org,n.id,row_id,ordinal);
 END LOOP;
 UPDATE app.pdf_preparation_work SET state='succeeded',lease_until=NULL,reason=NULL,updated_at=clock_timestamp() WHERE id=n.id AND state='running' AND claim_token=p_token AND lease_until>clock_timestamp();
 IF NOT FOUND THEN RAISE EXCEPTION 'PDF preparation lease expired' USING ERRCODE='40001'; END IF;
 INSERT INTO app.audit_events(id,organization_id,actor_kind,service_name,event_type,correlation_id,metadata) VALUES(gen_random_uuid(),p_org,'service','pdf-preparer','pdf_structure_prepared',gen_random_uuid(),jsonb_build_object('document_id',p_document,'preparation_id',n.id,'line_count',line_count));
 RETURN true;
END $$;
ALTER FUNCTION app.claim_pdf_preparation() OWNER TO xs_gate;
ALTER FUNCTION app.pdf_preparation_descriptor(uuid,uuid,bigint) OWNER TO xs_gate;
ALTER FUNCTION app.renew_pdf_preparation(uuid,uuid,bigint) OWNER TO xs_gate;
ALTER FUNCTION app.fail_pdf_preparation(uuid,uuid,bigint,text) OWNER TO xs_gate;
ALTER FUNCTION app.publish_pdf_preparation(uuid,uuid,bigint,jsonb,text) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.claim_pdf_preparation(),app.pdf_preparation_descriptor(uuid,uuid,bigint),app.renew_pdf_preparation(uuid,uuid,bigint),app.fail_pdf_preparation(uuid,uuid,bigint,text),app.publish_pdf_preparation(uuid,uuid,bigint,jsonb,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.claim_pdf_preparation(),app.pdf_preparation_descriptor(uuid,uuid,bigint),app.renew_pdf_preparation(uuid,uuid,bigint),app.fail_pdf_preparation(uuid,uuid,bigint,text),app.publish_pdf_preparation(uuid,uuid,bigint,jsonb,text) TO xs_app;
