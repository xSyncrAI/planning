GRANT INSERT ON app.source_records,app.source_rows,app.source_findings,app.supplier_versions,app.purchase_order_versions,app.purchase_order_line_versions,app.receipt_line_versions,app.email_versions TO xs_gate;
-- PostgreSQL requires an UPDATE privilege for a row-locking SELECT. Grant one
-- identity column to the non-login helper owner, never general runtime UPDATE.
GRANT UPDATE(id) ON app.intake_operations TO xs_gate;
CREATE POLICY gate_normalization_lock ON app.intake_operations FOR UPDATE TO xs_gate
USING (true) WITH CHECK (false);

-- The caller streams a schema-checked spool into its transaction-local plain
-- temporary table. Never execute caller-supplied views, RLS or data types as gate.
CREATE FUNCTION app.publish_normalization(p_org uuid,p_document uuid,p_token bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE n app.document_normalizations; d app.documents; p jsonb; v jsonb; f jsonb; r jsonb;
 source uuid; row_id uuid; orphan uuid; parent_id uuid; typed_id uuid;
kind text; profile text; cited text; source_key text; rec integer; rows_seen integer:=0; findings_seen integer:=0;
 bytes_seen bigint:=0; items_seen integer:=0; table_id oid;
BEGIN
 IF app.normalization_descriptor(p_org,p_document,p_token) IS NULL THEN RETURN false; END IF;
 profile:=app.normalization_descriptor(p_org,p_document,p_token)->>'profile';
 SELECT * INTO n FROM app.document_normalizations WHERE organization_id=p_org AND document_id=p_document FOR UPDATE;
 IF n.state<>'running' OR n.claim_token<>p_token OR n.lease_until<=clock_timestamp() THEN RETURN false; END IF;
 SELECT * INTO d FROM app.documents WHERE organization_id=p_org AND id=p_document FOR SHARE;
 PERFORM document_id FROM app.document_validations WHERE organization_id=p_org AND document_id=p_document
 AND state='succeeded' AND validated_hash=n.validated_hash AND policy_version=n.policy_version FOR SHARE;
 IF NOT FOUND THEN RETURN false; END IF;
 PERFORM id FROM app.intake_operations WHERE organization_id=p_org AND occurrence_id=d.occurrence_id AND state='admitted' FOR SHARE;
 IF NOT FOUND THEN RETURN false; END IF;
 table_id:=to_regclass('pg_temp.normalization_output');
 IF table_id IS NULL OR NOT EXISTS(SELECT 1 FROM pg_class WHERE oid=table_id AND relnamespace=pg_my_temp_schema() AND relkind='r' AND relpersistence='t' AND NOT relrowsecurity AND NOT relispartition AND relowner=(SELECT oid FROM pg_roles WHERE rolname='xs_app'))
 OR EXISTS(SELECT 1 FROM pg_inherits WHERE inhrelid=table_id OR inhparent=table_id)
 OR EXISTS(SELECT 1 FROM pg_index WHERE indrelid=table_id)
 OR (SELECT count(*) FROM pg_attribute WHERE attrelid=table_id AND attnum>0 AND NOT attisdropped)<>2
 OR NOT EXISTS(SELECT 1 FROM pg_attribute WHERE attrelid=table_id AND attname='ordinal' AND atttypid='integer'::regtype AND attnum>0)
 OR NOT EXISTS(SELECT 1 FROM pg_attribute WHERE attrelid=table_id AND attname='payload' AND atttypid='jsonb'::regtype AND attnum>0)
 THEN RAISE EXCEPTION 'invalid normalization staging relation' USING ERRCODE='22023'; END IF;
 FOR p IN SELECT payload FROM ONLY pg_temp.normalization_output ORDER BY ordinal LOOP
  bytes_seen:=bytes_seen+octet_length(p::text); items_seen:=items_seen+1;
  IF jsonb_typeof(p)<>'object' OR octet_length(p::text)>16777216 OR bytes_seen>134217728 OR items_seen>200001
  OR p->>'type' NOT IN ('group','row','email') OR p->>'type' IS NULL
  OR p->>'kind' NOT IN ('invoice','supplier','po','receipt','email') OR p->>'kind' IS NULL
  THEN RAISE EXCEPTION 'invalid normalization output' USING ERRCODE='22023'; END IF;
  kind:=p->>'kind'; source_key:=p->>'group'; v:=p->'values';
  IF NOT ((profile='csv' AND kind IN ('invoice','supplier','po','receipt')) OR (profile='eml' AND kind='email')) THEN
   RAISE EXCEPTION 'normalization profile mismatch' USING ERRCODE='22023';
  END IF;
  IF jsonb_typeof(v)<>'object' OR jsonb_typeof(p->'classifications')<>'object' OR jsonb_typeof(p->'findings')<>'array' OR jsonb_typeof(p->'references')<>'array'
  THEN RAISE EXCEPTION 'invalid normalization fields' USING ERRCODE='22023'; END IF;
  IF EXISTS(SELECT 1 FROM jsonb_object_keys(v) k WHERE k NOT IN ('source_invoice_record_id','invoice_number','supplier_id','supplier_name','remit_to_address','po_number','invoice_date','currency','tax','shipping','discount','invoice_total','line_number','po_line_number','item_code','quantity','unit','unit_price','line_amount','email_domain','po_date','description','ordered_quantity','receipt_id','receipt_line_id','receipt_date','received_quantity','sender_raw','date_raw','message_id_raw','recipient_raw','subject_raw','body_canonical','normalization_version'))
  THEN RAISE EXCEPTION 'unknown normalization field' USING ERRCODE='22023'; END IF;
  row_id:=NULL; orphan:=NULL; source:=NULL;
  IF source_key IS NOT NULL THEN
   IF length(source_key) NOT BETWEEN 1 AND 256 THEN RAISE EXCEPTION 'invalid source key' USING ERRCODE='22023'; END IF;
   SELECT id INTO source FROM app.source_records WHERE organization_id=p_org AND document_id=p_document AND source_record_id=source_key AND record_kind=kind;
   IF source IS NULL THEN
    source:=gen_random_uuid();
    INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version)
    VALUES(source,p_org,p_document,kind,source_key,n.schema_version);
    INSERT INTO app.normalization_sources VALUES(p_org,n.id,source);
   ELSIF NOT EXISTS(SELECT 1 FROM app.normalization_sources WHERE organization_id=p_org AND normalization_id=n.id AND source_record_id=source) THEN
    RAISE EXCEPTION 'source belongs to another result' USING ERRCODE='22023';
   END IF;
  END IF;
  IF p->>'type'='group' THEN
   IF source IS NULL OR kind NOT IN ('invoice','po') THEN RAISE EXCEPTION 'invalid source group' USING ERRCODE='22023'; END IF;
   typed_id:=gen_random_uuid();
   v:=v||jsonb_build_object('id',typed_id,'organization_id',p_org,'normalization_id',n.id,'source_record_id',source,'schema_version',n.schema_version,'created_at',clock_timestamp(),'classifications',p->'classifications');
   IF kind='invoice' THEN
    INSERT INTO app.normalized_invoice_headers SELECT (jsonb_populate_record(NULL::app.normalized_invoice_headers,v)).*;
   ELSE
    IF EXISTS(SELECT 1 FROM app.purchase_order_versions WHERE organization_id=p_org AND source_record_id=source) THEN RAISE EXCEPTION 'duplicate PO group' USING ERRCODE='22023'; END IF;
    INSERT INTO app.purchase_order_versions SELECT (jsonb_populate_record(NULL::app.purchase_order_versions,v)).*;
   END IF;
  ELSE
   rows_seen:=rows_seen+1;
   rec:=(p->>'record')::integer;
   IF rec NOT BETWEEN 2 AND 100000 OR rows_seen>100000 OR jsonb_typeof(p->'fields')<>'object' OR jsonb_typeof(p->'raw')<>'string' THEN
    RAISE EXCEPTION 'invalid source row' USING ERRCODE='22023';
   END IF;
   IF source IS NULL THEN
    orphan:=gen_random_uuid();
    INSERT INTO app.normalization_unmapped_rows(id,organization_id,normalization_id,record_number,payload_raw,fields_raw,findings)
    VALUES(orphan,p_org,n.id,rec,p->>'raw',p->'fields',p->'findings');
   ELSE
    row_id:=gen_random_uuid();
    INSERT INTO app.source_rows(id,organization_id,source_record_id,record_number,claimed_line_number,payload_raw,fields_raw)
    VALUES(row_id,p_org,source,rec,p->'fields'->>'line_number',p->>'raw',p->'fields');
    typed_id:=gen_random_uuid();
    v:=v||jsonb_build_object('id',typed_id,'organization_id',p_org,'source_record_id',source,'source_row_id',row_id,'schema_version',n.schema_version,'created_at',clock_timestamp(),'classifications',p->'classifications');
    IF kind='invoice' THEN
     SELECT id INTO parent_id FROM app.normalized_invoice_headers WHERE organization_id=p_org AND normalization_id=n.id AND source_record_id=source;
     IF parent_id IS NULL THEN RAISE EXCEPTION 'missing invoice group' USING ERRCODE='22023'; END IF;
     INSERT INTO app.normalized_invoice_lines SELECT (jsonb_populate_record(NULL::app.normalized_invoice_lines,v||jsonb_build_object('invoice_header_id',parent_id))).*;
    ELSIF kind='supplier' THEN
     INSERT INTO app.supplier_versions SELECT (jsonb_populate_record(NULL::app.supplier_versions,v)).*;
    ELSIF kind='po' THEN
     SELECT id INTO parent_id FROM app.purchase_order_versions WHERE organization_id=p_org AND source_record_id=source;
     IF parent_id IS NULL THEN RAISE EXCEPTION 'missing PO group' USING ERRCODE='22023'; END IF;
     INSERT INTO app.purchase_order_line_versions SELECT (jsonb_populate_record(NULL::app.purchase_order_line_versions,v||jsonb_build_object('po_version_id',parent_id))).*;
    ELSIF kind='receipt' THEN
     INSERT INTO app.receipt_line_versions SELECT (jsonb_populate_record(NULL::app.receipt_line_versions,v)).*;
    ELSE
     IF p->>'type'<>'email' OR jsonb_typeof(p->'headers_raw')<>'array' THEN RAISE EXCEPTION 'invalid email output' USING ERRCODE='22023'; END IF;
     INSERT INTO app.email_versions SELECT (jsonb_populate_record(NULL::app.email_versions,v)).*;
     INSERT INTO app.normalization_email_metadata VALUES(p_org,n.id,typed_id,p->'headers_raw',p->>'sender_address',(p->>'sent_at')::timestamptz,p->'findings');
    END IF;
   END IF;
   FOR f IN SELECT value FROM jsonb_array_elements(p->'findings') LOOP
    findings_seen:=findings_seen+1;
    IF row_id IS NOT NULL THEN
     INSERT INTO app.source_findings(id,organization_id,source_row_id,field_path,category,code,raw_value)
     VALUES(gen_random_uuid(),p_org,row_id,f->>'field_path',f->>'category',f->>'code',f->>'raw_value');
    END IF;
   END LOOP;
  END IF;
  FOR r IN SELECT value FROM jsonb_array_elements(p->'references') LOOP
   IF jsonb_typeof(r->'text_raw')<>'string' OR jsonb_typeof(r->'location')<>'object' THEN RAISE EXCEPTION 'invalid citation' USING ERRCODE='22023'; END IF;
   IF r->'location'->>'kind'='csv' THEN
    IF (r->'location'->>'record')::integer IS DISTINCT FROM rec OR r->>'text_raw' IS DISTINCT FROM p->'fields'->>(r->'location'->>'column') THEN
     RAISE EXCEPTION 'invalid CSV citation' USING ERRCODE='22023';
    END IF;
   ELSIF r->'location'->>'kind'='eml' THEN
    IF kind<>'email' OR (r->'location'->>'start')::integer<0 OR (r->'location'->>'end')::integer<(r->'location'->>'start')::integer THEN RAISE EXCEPTION 'invalid EML citation' USING ERRCODE='22023'; END IF;
    cited:=NULL;
    IF r->'location'->>'part'='body' AND r->'location'->>'header_name' IS NULL THEN
     cited:=p->'values'->>'body_canonical';
    ELSIF r->'location'->>'part'='header' THEN
     IF (SELECT count(*) FROM jsonb_array_elements(p->'headers_raw') h WHERE lower(h->>'name')=lower(r->'location'->>'header_name'))=1 THEN
      SELECT h->>'value' INTO cited FROM jsonb_array_elements(p->'headers_raw') h WHERE lower(h->>'name')=lower(r->'location'->>'header_name');
     END IF;
    END IF;
    IF cited IS NULL OR (r->'location'->>'end')::integer>length(cited)
    OR r->>'text_raw' IS DISTINCT FROM substring(cited FROM (r->'location'->>'start')::integer+1 FOR (r->'location'->>'end')::integer-(r->'location'->>'start')::integer) THEN
     RAISE EXCEPTION 'invalid EML cited text' USING ERRCODE='22023';
    END IF;
   ELSE RAISE EXCEPTION 'invalid citation kind' USING ERRCODE='22023'; END IF;
   INSERT INTO app.normalization_references(id,organization_id,normalization_id,occurrence_id,document_id,source_row_id,unmapped_row_id,field_path,location,text_raw)
   VALUES(gen_random_uuid(),p_org,n.id,d.occurrence_id,d.id,row_id,orphan,r->>'field_path',r->'location',r->>'text_raw');
  END LOOP;
 END LOOP;
 IF rows_seen=0 OR findings_seen>10000000 OR app.normalization_descriptor(p_org,p_document,p_token) IS NULL THEN
  RAISE EXCEPTION 'invalid normalization completion' USING ERRCODE='22023';
 END IF;
 UPDATE app.document_normalizations SET state='succeeded',lease_until=NULL,record_count=rows_seen,finding_count=findings_seen,reason=NULL,updated_at=clock_timestamp() WHERE id=n.id;
 INSERT INTO app.audit_events(id,organization_id,actor_kind,service_name,event_type,correlation_id,metadata)
 VALUES(gen_random_uuid(),p_org,'service','evidence-normalizer','normalization_succeeded',gen_random_uuid(),jsonb_build_object('document_id',p_document,'records',rows_seen,'findings',findings_seen));
 RETURN true;
END $$;
ALTER FUNCTION app.publish_normalization(uuid,uuid,bigint) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.publish_normalization(uuid,uuid,bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.publish_normalization(uuid,uuid,bigint) TO xs_app;
