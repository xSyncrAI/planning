\set ON_ERROR_STOP on

BEGIN;

CREATE FUNCTION pg_temp.ok(p boolean,label text) RETURNS void LANGUAGE plpgsql AS $$ BEGIN IF p IS DISTINCT FROM true THEN RAISE EXCEPTION 'FAIL: %',label; END IF; RAISE NOTICE 'PASS: %',label; END $$;
CREATE FUNCTION pg_temp.denied(command text,wanted text,label text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
 BEGIN EXECUTE command; EXCEPTION WHEN OTHERS THEN
 IF SQLSTATE=wanted THEN RAISE NOTICE 'PASS: %',label; RETURN; END IF;
 RAISE EXCEPTION 'FAIL: %, expected %, got %: %',label,wanted,SQLSTATE,SQLERRM;
 END;
 RAISE EXCEPTION 'FAIL: %, operation unexpectedly succeeded',label;
END $$;

INSERT INTO app.users (id,email_display,email_key,display_name,verified_at) VALUES ('00000000-0000-0000-0000-000000000001','Owner@demo.test','owner@demo.test','Owner',now());

INSERT INTO app.users (id,email_display,email_key,display_name,verified_at) VALUES ('00000000-0000-0000-0000-000000000002','Other@demo.test','other@demo.test','Other',now());

INSERT INTO app.organizations (id,name) VALUES ('00000000-0000-0000-0000-00000000000a','Synthetic org');

INSERT INTO app.organizations (id,name) VALUES ('00000000-0000-0000-0000-00000000000b','Synthetic org');

INSERT INTO app.memberships (id,organization_id,user_id,role) VALUES ('00000000-0000-0000-0000-000000000014','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000001','owner');

INSERT INTO app.memberships (id,organization_id,user_id,role) VALUES ('00000000-0000-0000-0000-000000000015','00000000-0000-0000-0000-00000000000b','00000000-0000-0000-0000-000000000001','owner');

INSERT INTO app.memberships (id,organization_id,user_id,role) VALUES ('00000000-0000-0000-0000-000000000016','00000000-0000-0000-0000-00000000000b','00000000-0000-0000-0000-000000000002','owner');

INSERT INTO app.user_credentials (id,user_id,kind,password_hash,version) VALUES ('00000000-0000-0000-0000-000000000017','00000000-0000-0000-0000-000000000001','password','synthetic-hash-not-a-password',1);

INSERT INTO app.batches (id,organization_id,name,created_by) VALUES ('00000000-0000-0000-0000-00000000001e','00000000-0000-0000-0000-00000000000a','Batch','00000000-0000-0000-0000-000000000001');

INSERT INTO app.batches (id,organization_id,name,created_by) VALUES ('00000000-0000-0000-0000-00000000001f','00000000-0000-0000-0000-00000000000b','Batch','00000000-0000-0000-0000-000000000002');

SELECT pg_temp.ok((SELECT count(*)=2 FROM app.memberships WHERE user_id='00000000-0000-0000-0000-000000000001'),'one global user holds two independent memberships');

SELECT pg_temp.denied($cmd$INSERT INTO app.users(id,email_display,email_key,display_name) VALUES ('00000000-0000-0000-0000-000000000003','Owner@demo.test','owner@demo.test','Duplicate')$cmd$,'23505','global email key unique');

SELECT set_config('xsyncrai.user_id','00000000-0000-0000-0000-000000000001',true),set_config('xsyncrai.organization_id','00000000-0000-0000-0000-00000000000a',true);

SET LOCAL ROLE xs_app;

SELECT pg_temp.ok((SELECT count(*)=1 FROM app.batches),'owner sees selected organization only');

SELECT pg_temp.denied($cmd$SELECT * FROM app.user_credentials$cmd$,'42501','owner role cannot read credential hashes');

RESET ROLE;

SELECT set_config('xsyncrai.user_id','00000000-0000-0000-0000-000000000002',true),set_config('xsyncrai.organization_id','00000000-0000-0000-0000-00000000000a',true);

SET LOCAL ROLE xs_app;

SELECT pg_temp.ok((SELECT count(*)=0 FROM app.batches),'user cannot select another organization without membership');

RESET ROLE;

SELECT set_config('xsyncrai.user_id','00000000-0000-0000-0000-000000000001',true),set_config('xsyncrai.organization_id','00000000-0000-0000-0000-00000000000a',true);

UPDATE app.memberships SET revoked_at=now() WHERE id='00000000-0000-0000-0000-000000000014';

SET LOCAL ROLE xs_app;

SELECT pg_temp.ok((SELECT count(*)=0 FROM app.batches),'revoked membership denies existing login');

RESET ROLE;

UPDATE app.memberships SET revoked_at=NULL WHERE id='00000000-0000-0000-0000-000000000014';

SELECT set_config('xsyncrai.user_id','',true),set_config('xsyncrai.organization_id','',true);

SET LOCAL ROLE xs_app;

SELECT pg_temp.ok((SELECT count(*)=0 FROM app.batches),'missing transaction context fails closed with existing rows');

RESET ROLE;

SELECT set_config('xsyncrai.user_id','00000000-0000-0000-0000-000000000001',true),set_config('xsyncrai.organization_id','00000000-0000-0000-0000-00000000000a',true);

SET LOCAL ROLE xs_app;

SELECT pg_temp.ok((SELECT app.bootstrap_org('00000000-0000-0000-0000-00000000000c','Another workspace')='00000000-0000-0000-0000-00000000000c'),'verified global user can bootstrap organization atomically');

RESET ROLE;

INSERT INTO app.clients (id,organization_id,name,email) VALUES ('00000000-0000-0000-0000-000000000028','00000000-0000-0000-0000-00000000000a','Client','client@demo.test');

INSERT INTO app.upload_requests (id,organization_id,batch_id,client_id,created_by,destination_email,secret_digest,expires_at) VALUES ('00000000-0000-0000-0000-000000000032','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e','00000000-0000-0000-0000-000000000028','00000000-0000-0000-0000-000000000001','client@demo.test',decode(repeat('0',64),'hex'),now()+interval '1 hour');

INSERT INTO app.upload_requests (id,organization_id,batch_id,client_id,created_by,destination_email,secret_digest,expires_at) VALUES ('00000000-0000-0000-0000-000000000033','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e','00000000-0000-0000-0000-000000000028','00000000-0000-0000-0000-000000000001','client@demo.test',decode(repeat('1',64),'hex'),now()+interval '1 hour');

SELECT pg_temp.denied($cmd$INSERT INTO app.ingestion_occurrences(id,organization_id,batch_id,intake_scope,idempotency_key,payload_fingerprint) VALUES ('00000000-0000-0000-0000-00000000003c','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001f','batch','one',repeat('a',64))$cmd$,'23503','tenant composite foreign key rejects cross-org batch');

INSERT INTO app.ingestion_occurrences (id,organization_id,batch_id,intake_scope,idempotency_key,payload_fingerprint,request_id) VALUES ('00000000-0000-0000-0000-00000000003c','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e','batch','one',repeat('a',64),'00000000-0000-0000-0000-000000000032');

INSERT INTO app.ingestion_occurrences (id,organization_id,batch_id,intake_scope,idempotency_key,payload_fingerprint,request_id) VALUES ('00000000-0000-0000-0000-00000000003d','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e','batch','two',repeat('a',64),'00000000-0000-0000-0000-000000000033');

SELECT pg_temp.denied($cmd$INSERT INTO app.ingestion_occurrences(id,organization_id,batch_id,intake_scope,idempotency_key,payload_fingerprint) VALUES ('00000000-0000-0000-0000-00000000003e','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e','batch','one',repeat('b',64))$cmd$,'23505','intake scoped idempotency identity unique');

INSERT INTO app.documents (id,organization_id,occurrence_id,storage_key,filename,content_hash,byte_count,state) VALUES ('00000000-0000-0000-0000-000000000046','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000003c','opaque/70','invoice.pdf',repeat('c',64),100,'validated');

INSERT INTO app.documents (id,organization_id,occurrence_id,storage_key,filename,content_hash,byte_count,state) VALUES ('00000000-0000-0000-0000-000000000047','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000003d','opaque/71','invoice.pdf',repeat('c',64),100,'validated');

SELECT pg_temp.ok((SELECT count(*)=2 FROM app.documents WHERE content_hash=repeat('c',64)),'identical bytes preserve separate documents');

INSERT INTO app.source_records (id,organization_id,document_id,record_kind,source_record_id,schema_version) VALUES ('00000000-0000-0000-0000-000000000050','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000046','invoice','SIR-1','v1');

INSERT INTO app.source_records (id,organization_id,document_id,record_kind,source_record_id,schema_version) VALUES ('00000000-0000-0000-0000-000000000051','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000047','invoice','SIR-1','v1');

INSERT INTO app.source_rows (id,organization_id,source_record_id,record_number,claimed_line_number,payload_raw,fields_raw) VALUES ('00000000-0000-0000-0000-00000000005a','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000050',90,'1','raw original text','{"quantity":"40.0001"}');

INSERT INTO app.source_rows (id,organization_id,source_record_id,record_number,claimed_line_number,payload_raw,fields_raw) VALUES ('00000000-0000-0000-0000-00000000005b','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000050',91,'1','raw original text','{"quantity":"40.0001"}');

INSERT INTO app.source_rows (id,organization_id,source_record_id,record_number,claimed_line_number,payload_raw,fields_raw) VALUES ('00000000-0000-0000-0000-00000000005c','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000051',92,'1','raw original text','{"quantity":"40.0001"}');

SELECT pg_temp.ok((SELECT count(*)=2 FROM app.source_rows WHERE source_record_id='00000000-0000-0000-0000-000000000050' AND claimed_line_number='1'),'repeated line numbers remain separate raw rows');

INSERT INTO app.cases (id,organization_id,batch_id,source_record_id,business_pack_id,pack_version) VALUES ('00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e','00000000-0000-0000-0000-000000000050','procure_to_pay','v1');

INSERT INTO app.cases (id,organization_id,batch_id,source_record_id,business_pack_id,pack_version) VALUES ('00000000-0000-0000-0000-000000000065','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e','00000000-0000-0000-0000-000000000051','procure_to_pay','v1');

INSERT INTO app.case_revisions (id,organization_id,case_id,revision,invoice_number,supplier_id,invoice_total,tax) VALUES ('00000000-0000-0000-0000-00000000006e','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064',1,'INV-1','SUP-1',80.00,NULL);

INSERT INTO app.case_revisions (id,organization_id,case_id,revision,invoice_number,supplier_id,invoice_total,tax) VALUES ('00000000-0000-0000-0000-00000000006f','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000065',1,'INV-1','SUP-1',80.00,NULL);

SELECT pg_temp.ok((SELECT count(*)=2 FROM app.case_revisions WHERE invoice_number='INV-1'),'duplicate business invoices are not rejected by uniqueness');

SELECT pg_temp.ok((SELECT tax IS NULL FROM app.case_revisions WHERE id='00000000-0000-0000-0000-00000000006e'),'missing tax remains unknown');

SELECT pg_temp.ok((40.0000::app.qty=40),'redundant decimal zeros accepted');

SELECT pg_temp.denied($cmd$SELECT 40.0001::app.qty$cmd$,'23514','reject numeric 40.0001::app.qty');

SELECT pg_temp.denied($cmd$SELECT 33.33335::app.price$cmd$,'23514','reject numeric 33.33335::app.price');

SELECT pg_temp.denied($cmd$SELECT 'NaN'::app.amount$cmd$,'23514','reject numeric NaN::app.amount');

SELECT pg_temp.denied($cmd$SELECT 'Infinity'::app.qty$cmd$,'23514','reject numeric Infinity::app.qty');

SELECT pg_temp.denied($cmd$SELECT 1e12::app.qty$cmd$,'23514','reject numeric 1e12::app.qty');

SELECT pg_temp.denied($cmd$SELECT 1e16::app.amount$cmd$,'23514','reject numeric 1e16::app.amount');

SELECT pg_temp.ok((-50.00::app.amount=-50),'unsupported negative amount retained exactly');

INSERT INTO app.case_lines (id,organization_id,case_id,source_row_id) VALUES ('00000000-0000-0000-0000-000000000078','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-00000000005a');

INSERT INTO app.case_lines (id,organization_id,case_id,source_row_id) VALUES ('00000000-0000-0000-0000-000000000079','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000065','00000000-0000-0000-0000-00000000005c');

INSERT INTO app.case_line_revisions (id,organization_id,case_id,case_revision_id,line_id,line_number,item_code,quantity,classifications) VALUES ('00000000-0000-0000-0000-00000000007a','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-00000000006e','00000000-0000-0000-0000-000000000078',1,'ITEM-1',NULL,'{"quantity":"excess_precision"}');

SELECT pg_temp.denied($cmd$UPDATE app.case_revisions SET invoice_total=0 WHERE id='00000000-0000-0000-0000-00000000006e'$cmd$,'55000','published invoice revisions immutable');

INSERT INTO app.receipt_line_versions (id,organization_id,source_row_id,receipt_id,receipt_line_id,received_quantity) VALUES ('00000000-0000-0000-0000-000000000082','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000005a','RCPT-1',1,30);

INSERT INTO app.receipt_line_versions (id,organization_id,source_row_id,receipt_id,receipt_line_id,received_quantity) VALUES ('00000000-0000-0000-0000-000000000083','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000005b','RCPT-1',1,35);

SELECT pg_temp.ok((SELECT count(*)=2 FROM app.receipt_line_versions WHERE receipt_id='RCPT-1'),'conflicting receipt key values preserved');

INSERT INTO app.field_provenance (id,organization_id,document_id,source_row_id,field_path,location_kind,text_raw,method,record_number,column_name) VALUES ('00000000-0000-0000-0000-00000000008c','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000046','00000000-0000-0000-0000-00000000005a','quantity','csv','40.0001','parser',90,'quantity');

INSERT INTO app.field_provenance (id,organization_id,document_id,source_row_id,field_path,location_kind,text_raw,method,page) VALUES ('00000000-0000-0000-0000-00000000008d','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000046','00000000-0000-0000-0000-00000000005a','quantity','pdf','40.0001','parser',1);

INSERT INTO app.field_provenance (id,organization_id,document_id,source_row_id,field_path,location_kind,text_raw,method,char_start,char_end) VALUES ('00000000-0000-0000-0000-00000000008e','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000046','00000000-0000-0000-0000-00000000005a','quantity','eml_body','40.0001','parser',0,5);

SELECT pg_temp.denied($cmd$INSERT INTO app.field_provenance(id,organization_id,source_row_id,document_id,field_path,location_kind,text_raw,method) VALUES ('00000000-0000-0000-0000-00000000008f','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000005a','00000000-0000-0000-0000-000000000046','q','pdf','40','parser')$cmd$,'23514','PDF provenance requires actual page');

SELECT pg_temp.ok((SELECT bboxes IS NULL FROM app.field_provenance WHERE id='00000000-0000-0000-0000-00000000008d'),'PDF citation valid without bounding boxes');

INSERT INTO app.rule_sets (id,organization_id,business_pack_id,pack_version,rule_version,definition) VALUES ('00000000-0000-0000-0000-000000000096','00000000-0000-0000-0000-00000000000a','procure_to_pay','v1','r1','{}');

INSERT INTO app.batch_snapshots (id,organization_id,batch_id,context_version,schema_version,composition,content_fingerprint) VALUES ('00000000-0000-0000-0000-000000000097','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e',1,'v1','{"registry":[],"reference_records":[],"receipts":[],"links":[],"findings":[],"completeness":{}}',repeat('d',64));

INSERT INTO app.snapshot_analyses (id,organization_id,batch_id,snapshot_id,rule_set_id,execution_key,evaluator_version) VALUES ('00000000-0000-0000-0000-000000000098','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e','00000000-0000-0000-0000-000000000097','00000000-0000-0000-0000-000000000096','first','v1');

INSERT INTO app.analysis_requests (id,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,idempotency_key,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version) VALUES ('00000000-0000-0000-0000-0000000000a0','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-00000000001e','00000000-0000-0000-0000-00000000006e','00000000-0000-0000-0000-000000000098','run-1','{}',repeat('a',64),'v1','procure_to_pay','v1',1);

INSERT INTO app.analysis_deliveries (id,organization_id,request_id) VALUES ('00000000-0000-0000-0000-0000000000aa','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000a0');

UPDATE app.cases SET active_request_id='00000000-0000-0000-0000-0000000000a0' WHERE id='00000000-0000-0000-0000-000000000064';

INSERT INTO app.analysis_requests (id,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,idempotency_key,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version) VALUES ('00000000-0000-0000-0000-0000000000a1','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000065','00000000-0000-0000-0000-00000000001e','00000000-0000-0000-0000-00000000006f','00000000-0000-0000-0000-000000000098','run-1','{}',repeat('a',64),'v1','procure_to_pay','v1',1);

INSERT INTO app.analysis_deliveries (id,organization_id,request_id) VALUES ('00000000-0000-0000-0000-0000000000ab','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000a1');

UPDATE app.cases SET active_request_id='00000000-0000-0000-0000-0000000000a1' WHERE id='00000000-0000-0000-0000-000000000065';

SELECT pg_temp.denied($cmd$UPDATE app.batch_snapshots SET composition='{}' WHERE id='00000000-0000-0000-0000-000000000097'$cmd$,'55000','snapshots immutable');

SET LOCAL ROLE xs_sync;

SELECT pg_temp.ok((SELECT count(*)=2 FROM app.dispatch_candidates()),'sync discovers cross-org work metadata through narrow capability');

SELECT pg_temp.denied($cmd$SELECT * FROM app.user_credentials$cmd$,'42501','sync cannot read credentials');

SELECT pg_temp.ok((SELECT app.import_result('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000a0','00000000-0000-0000-0000-0000000000b4',repeat('b',64),'{}','awaiting_review')='00000000-0000-0000-0000-0000000000b4'),'current result imported atomically');

SELECT pg_temp.ok((SELECT app.import_result('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000a0','00000000-0000-0000-0000-0000000000b5',repeat('b',64),'{}','awaiting_review')='00000000-0000-0000-0000-0000000000b4'),'same result retry returns existing identity');

RESET ROLE;

SELECT pg_temp.ok((SELECT count(*)=1 FROM app.case_events WHERE case_id='00000000-0000-0000-0000-000000000064'),'idempotent import appends one event');

INSERT INTO app.analysis_requests(id,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,idempotency_key,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version)
VALUES('00000000-0000-0000-0000-0000000000a2','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-00000000001e','00000000-0000-0000-0000-00000000006e','00000000-0000-0000-0000-000000000098','unchanged-rerun','{}',repeat('a',64),'v1','procure_to_pay','v1',2);
UPDATE app.cases SET active_request_id='00000000-0000-0000-0000-0000000000a2',processing='failed' WHERE id='00000000-0000-0000-0000-000000000064';
SELECT pg_temp.ok((SELECT accepted_result_id='00000000-0000-0000-0000-0000000000b4' AND NOT accepted_is_stale AND input_revision=1 AND last_accepted_outcome='awaiting_review' FROM app.cases WHERE id='00000000-0000-0000-0000-000000000064'),'unchanged failed rerun retains accepted analysis and input revision');
UPDATE app.batches SET context_version=2 WHERE id='00000000-0000-0000-0000-00000000001e';
UPDATE app.cases SET accepted_is_stale=true WHERE id='00000000-0000-0000-0000-000000000064';
SET LOCAL ROLE xs_sync;
SELECT app.import_result('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000a2','00000000-0000-0000-0000-0000000000b7',repeat('a',64),'{}','auto_cleared');
RESET ROLE;
SELECT pg_temp.ok((SELECT disposition='historical' FROM app.analysis_results WHERE id='00000000-0000-0000-0000-0000000000b7'),'changed batch context rejects stale auto-clear import');


UPDATE app.cases SET rejected_at=now(),version=version+1 WHERE id='00000000-0000-0000-0000-000000000065';

SET LOCAL ROLE xs_sync;

SELECT pg_temp.ok((SELECT app.import_result('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000a1','00000000-0000-0000-0000-0000000000b6',repeat('e',64),'{}','auto_cleared')='00000000-0000-0000-0000-0000000000b6'),'late rejected-case result stored as history');

RESET ROLE;

SELECT pg_temp.ok((SELECT disposition='historical' FROM app.analysis_results WHERE id='00000000-0000-0000-0000-0000000000b6'),'late result cannot reopen rejected case');

INSERT INTO app.po_line_check_results (id,organization_id,snapshot_analysis_id,po_line_key,check_type,execution_state,result,compared_values) VALUES ('00000000-0000-0000-0000-0000000000be','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000098','SUP-1/PO-1/1','receipt_coverage','completed','fail','{"demand":"80","received":"50","shortfall":"30"}');

INSERT INTO app.check_participations (id,organization_id,shared_check_id,case_id,line_id,demand_class,quantity) VALUES ('00000000-0000-0000-0000-0000000000bf','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000be','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-000000000078','confirmed',40);

INSERT INTO app.check_participations (id,organization_id,shared_check_id,case_id,line_id,demand_class,quantity) VALUES ('00000000-0000-0000-0000-0000000000c0','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000be','00000000-0000-0000-0000-000000000065','00000000-0000-0000-0000-000000000079','confirmed',40);

SELECT pg_temp.ok((SELECT count(*)=2 FROM app.check_participations WHERE shared_check_id='00000000-0000-0000-0000-0000000000be'),'two cases participate in one shared shortfall');

SELECT pg_temp.ok((SELECT sum((compared_values->>'shortfall')::numeric)=30 FROM app.po_line_check_results),'shared shortfall counted once');

SELECT pg_temp.denied($cmd$INSERT INTO app.check_results(id,organization_id,case_id,result_id,check_type,execution_state,result) VALUES ('00000000-0000-0000-0000-0000000000c1','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-0000000000b4','price','pending','pass')$cmd$,'23514','incomplete check cannot claim pass');

INSERT INTO app.check_results (id,organization_id,case_id,result_id,line_id,check_type,execution_state,result) VALUES ('00000000-0000-0000-0000-0000000000c2','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-0000000000b4','00000000-0000-0000-0000-000000000078','price','completed','fail');

INSERT INTO app.issues (id,organization_id,case_id,line_id,check_type,subject_key,category) VALUES ('00000000-0000-0000-0000-0000000000c8','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-000000000078','price','line-1','business');

INSERT INTO app.issue_observations (id,organization_id,case_id,issue_id,check_result_id,scope_fingerprint,scope_version,scope_content,uncertain) VALUES ('00000000-0000-0000-0000-0000000000c9','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-0000000000c8','00000000-0000-0000-0000-0000000000c2',repeat('f',64),'v1','{"candidates":["same"]}',false);

INSERT INTO app.issue_observations (id,organization_id,case_id,issue_id,check_result_id,scope_fingerprint,scope_version,scope_content,uncertain) VALUES ('00000000-0000-0000-0000-0000000000ca','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-0000000000c8','00000000-0000-0000-0000-0000000000c2',repeat('f',64),'v1','{"candidates":["same"]}',true);

INSERT INTO app.issue_observations (id,organization_id,case_id,issue_id,check_result_id,scope_fingerprint,scope_version,scope_content,uncertain) VALUES ('00000000-0000-0000-0000-0000000000cb','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-0000000000c8','00000000-0000-0000-0000-0000000000c2',repeat('f',64),'v1','{"candidates":["same"]}',false);

INSERT INTO app.case_decisions (id,organization_id,case_id,actor_id,kind,authority_basis,rationale,expected_version,idempotency_key,payload_fingerprint) VALUES ('00000000-0000-0000-0000-0000000000d2','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-000000000001','resolve','synthetic price authority','Evidence reviewed',2,'decision-1',repeat('a',64));

INSERT INTO app.decision_scopes (id,organization_id,case_id,decision_id,issue_id,observation_id) VALUES ('00000000-0000-0000-0000-0000000000d3','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','00000000-0000-0000-0000-0000000000d2','00000000-0000-0000-0000-0000000000c8','00000000-0000-0000-0000-0000000000c9');

SELECT pg_temp.ok((SELECT count(DISTINCT scope_fingerprint)=1 AND bool_or(uncertain) FROM app.issue_observations WHERE issue_id='00000000-0000-0000-0000-0000000000c8'),'temporary uncertainty preserves same stable issue scope for reactivation');

SELECT pg_temp.denied($cmd$DELETE FROM app.case_decisions WHERE id='00000000-0000-0000-0000-0000000000d2'$cmd$,'55000','decision history cannot be deleted');

SET LOCAL ROLE xs_auth;

SELECT pg_temp.ok((SELECT user_id='00000000-0000-0000-0000-000000000001' FROM app.credential_lookup('owner@demo.test')),'pre-auth lookup returns one matching verifier only');

SELECT pg_temp.ok((SELECT app.resend_code('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000032',decode(repeat('a',64),'hex'),'key-v1')=1),'code generation advances');

SELECT pg_temp.ok((SELECT NOT app.consume_code('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000032',1,decode(repeat('b',64),'hex'),'00000000-0000-0000-0000-0000000000dc',decode(repeat('c',64),'hex'))),'wrong code denied');

SELECT pg_temp.ok((SELECT app.consume_code('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000032',1,decode(repeat('a',64),'hex'),'00000000-0000-0000-0000-0000000000dc',decode(repeat('c',64),'hex'))),'valid code creates bounded upload session');

SELECT pg_temp.ok((SELECT NOT app.consume_code('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000032',1,decode(repeat('a',64),'hex'),'00000000-0000-0000-0000-0000000000dd',decode(repeat('d',64),'hex'))),'code replay denied');

RESET ROLE;

SELECT pg_temp.ok((SELECT failed_attempts=2 FROM app.upload_requests WHERE id='00000000-0000-0000-0000-000000000032'),'failed attempts persist after replay');

SELECT set_config('xsyncrai.upload_session_id','00000000-0000-0000-0000-0000000000dc',true);

SET LOCAL ROLE xs_client;

SELECT pg_temp.ok((SELECT count(*)=1 FROM app.documents),'client sees own request documents only');

SELECT pg_temp.denied($cmd$SELECT app.finalize_submission('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000032','00000000-0000-0000-0000-0000000000dc',gen_random_uuid(),'wrong-file',repeat('a',64),ARRAY['00000000-0000-0000-0000-000000000047'::uuid])$cmd$,'42501','client cannot finalize another requests document');


SELECT pg_temp.denied($cmd$SELECT * FROM app.cases$cmd$,'42501','client cannot access owner cases');

SELECT pg_temp.denied($cmd$SELECT * FROM app.upload_challenges$cmd$,'42501','client cannot read code verifiers');

SELECT pg_temp.ok((SELECT app.finalize_submission('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000032','00000000-0000-0000-0000-0000000000dc','00000000-0000-0000-0000-0000000000e6','submit-1',repeat('a',64),ARRAY['00000000-0000-0000-0000-000000000046'::uuid])='00000000-0000-0000-0000-0000000000e6'),'valid client finalizes one submission');

SELECT pg_temp.ok((SELECT app.finalize_submission('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000032','00000000-0000-0000-0000-0000000000dc','00000000-0000-0000-0000-0000000000e6','submit-1',repeat('a',64),ARRAY['00000000-0000-0000-0000-000000000046'::uuid])='00000000-0000-0000-0000-0000000000e6'),'finalization retry returns same receipt');

SELECT pg_temp.ok((SELECT count(*)=0 FROM app.documents),'submitted request closes upload access');

RESET ROLE;

SELECT pg_temp.ok((SELECT count(*)=1 FROM app.audit_events WHERE event_type='submission_finalized'),'finalization audit committed once');

SET LOCAL ROLE xs_app;

SELECT pg_temp.denied($cmd$SELECT * FROM evaluation.labels$cmd$,'42501','xs_app cannot read labels');

RESET ROLE;

SET LOCAL ROLE xs_sync;

SELECT pg_temp.denied($cmd$SELECT * FROM evaluation.labels$cmd$,'42501','xs_sync cannot read labels');

RESET ROLE;

SET LOCAL ROLE xs_client;

SELECT pg_temp.denied($cmd$SELECT * FROM evaluation.labels$cmd$,'42501','xs_client cannot read labels');

RESET ROLE;

SET LOCAL ROLE xs_workflow;

SELECT pg_temp.denied($cmd$SELECT * FROM evaluation.labels$cmd$,'42501','xs_workflow cannot read labels');

RESET ROLE;

SET LOCAL ROLE xs_workflow;

SELECT pg_temp.denied($cmd$SELECT * FROM app.cases$cmd$,'42501','workflow cannot read app business data');

SELECT pg_temp.ok((SELECT workflow.enqueue('00000000-0000-0000-0000-0000000000f0','00000000-0000-0000-0000-0000000000f1','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','{}',repeat('a',64),'v1','procure_to_pay','v1')='00000000-0000-0000-0000-0000000000f0'),'workflow enqueue');

SELECT pg_temp.ok((SELECT workflow.enqueue('00000000-0000-0000-0000-0000000000f0','00000000-0000-0000-0000-0000000000f1','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','{}',repeat('a',64),'v1','procure_to_pay','v1')='00000000-0000-0000-0000-0000000000f0'),'workflow submission idempotent');

SELECT pg_temp.denied($cmd$SELECT workflow.enqueue('00000000-0000-0000-0000-0000000000f0','00000000-0000-0000-0000-0000000000f1','00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-000000000064','{"changed":true}',repeat('a',64),'v1','procure_to_pay','v1')$cmd$,'23505','workflow reused request with changed payload conflicts');

SELECT * FROM workflow.claim('00000000-0000-0000-0000-0000000000f2');

SELECT pg_temp.ok((SELECT NOT workflow.finish('00000000-0000-0000-0000-0000000000f0','00000000-0000-0000-0000-0000000000f3',1,'{}')),'wrong lease token rejected');

SELECT pg_temp.ok((SELECT workflow.renew('00000000-0000-0000-0000-0000000000f0','00000000-0000-0000-0000-0000000000f2',1,'{"stage":"check"}')),'current lease updates progress');

RESET ROLE;

UPDATE workflow.jobs SET lease_expires_at=now()-interval '1 second' WHERE id='00000000-0000-0000-0000-0000000000f0';

SET LOCAL ROLE xs_workflow;

SELECT pg_temp.ok((SELECT NOT workflow.finish('00000000-0000-0000-0000-0000000000f0','00000000-0000-0000-0000-0000000000f2',1,'{}')),'expired lease cannot finish');

SELECT * FROM workflow.claim('00000000-0000-0000-0000-0000000000f3');

SELECT pg_temp.ok((SELECT NOT workflow.renew('00000000-0000-0000-0000-0000000000f0','00000000-0000-0000-0000-0000000000f2',1,'{}')),'replacement lease fences prior worker');

SELECT pg_temp.ok((SELECT workflow.finish('00000000-0000-0000-0000-0000000000f0','00000000-0000-0000-0000-0000000000f3',2,'{}')),'replacement worker completes');

SELECT pg_temp.denied($cmd$UPDATE workflow.jobs SET result='{}'$cmd$,'42501','runtime has no unguarded workflow update');

RESET ROLE;

SELECT pg_temp.ok((SELECT NOT EXISTS (SELECT 1 FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace JOIN pg_class target ON target.oid=c.confrelid JOIN pg_namespace tn ON tn.oid=target.relnamespace WHERE c.contype='f' AND n.nspname IN ('app','workflow') AND n.nspname<>tn.nspname)),'no cross-service foreign keys');

SELECT pg_temp.ok((SELECT bool_and(relrowsecurity AND relforcerowsecurity) FROM pg_class t JOIN pg_namespace n ON n.oid=t.relnamespace WHERE n.nspname IN ('app','workflow') AND t.relkind='r'),'all operational tables force row security');

SET CONSTRAINTS ALL IMMEDIATE;
SELECT pg_temp.denied($cmd$UPDATE app.cases SET active_request_id='00000000-0000-0000-0000-0000000000a1' WHERE id='00000000-0000-0000-0000-000000000064'$cmd$,'23503','active request pointer cannot reference another case');
SELECT pg_temp.denied($cmd$UPDATE app.documents SET storage_key='rewritten' WHERE id='00000000-0000-0000-0000-000000000046'$cmd$,'55000','published document storage identity cannot change');
SELECT pg_temp.denied($cmd$INSERT INTO app.batch_snapshots(id,organization_id,batch_id,context_version,schema_version,composition,content_fingerprint) VALUES(gen_random_uuid(),'00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-00000000001e',2,'v1','{}',repeat('a',64))$cmd$,'23514','snapshot requires frozen registry and reference payload shape');


ROLLBACK;

-- Real transaction boundary check: transaction-local identity must disappear.

BEGIN;

SELECT set_config('xsyncrai.user_id','00000000-0000-0000-0000-000000000001',true);

COMMIT;

BEGIN;

DO $$ BEGIN IF nullif(current_setting('xsyncrai.user_id',true),'') IS NOT NULL THEN RAISE EXCEPTION 'transaction context leaked'; END IF; RAISE NOTICE 'PASS: real commit clears transaction-local identity'; END $$;

ROLLBACK;
