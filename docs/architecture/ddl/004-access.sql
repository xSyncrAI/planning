-- Reference access boundaries. Backend is trusted to assert transaction-local context.

GRANT USAGE ON SCHEMA app TO xs_app,xs_auth,xs_client,xs_sync,xs_gate;

GRANT SELECT ON ALL TABLES IN SCHEMA app TO xs_gate;

CREATE FUNCTION app.context_uuid(p_name text) RETURNS uuid LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN RETURN nullif(current_setting(p_name,true),'')::uuid; EXCEPTION WHEN invalid_text_representation THEN RETURN NULL; END $$;
CREATE FUNCTION app.member_access(p_org uuid,p_write boolean DEFAULT false) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT p_org=app.context_uuid('xsyncrai.organization_id') AND EXISTS (
 SELECT 1 FROM app.memberships m JOIN app.users u ON u.id=m.user_id
 WHERE m.organization_id=p_org AND m.user_id=app.context_uuid('xsyncrai.user_id') AND m.revoked_at IS NULL AND u.disabled_at IS NULL
 AND (NOT p_write OR m.role IN ('owner','reviewer'))) $$;
CREATE FUNCTION app.client_request_ok(p_org uuid,p_request uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT EXISTS (SELECT 1 FROM app.upload_sessions s JOIN app.upload_requests r ON r.id=s.request_id AND r.organization_id=s.organization_id
 WHERE s.id=app.context_uuid('xsyncrai.upload_session_id') AND s.organization_id=p_org AND s.request_id=p_request
 AND s.revoked_at IS NULL AND s.expires_at>statement_timestamp() AND r.revoked_at IS NULL AND r.submitted_at IS NULL AND r.expires_at>statement_timestamp()) $$;
CREATE FUNCTION app.client_occurrence_ok(p_org uuid,p_occurrence uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT EXISTS (SELECT 1 FROM app.ingestion_occurrences o WHERE o.id=p_occurrence AND o.organization_id=p_org AND app.client_request_ok(p_org,o.request_id)) $$;


ALTER TABLE app.memberships ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.memberships FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.memberships TO xs_gate USING (true) WITH CHECK (true);

ALTER TABLE app.batches ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.batches FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.batches TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.batches FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.batches TO xs_app;

CREATE POLICY owner_insert ON app.batches FOR INSERT TO xs_app WITH CHECK (app.member_access(organization_id,true));

CREATE POLICY owner_update ON app.batches FOR UPDATE TO xs_app USING (app.member_access(organization_id,true)) WITH CHECK (app.member_access(organization_id,true));

GRANT INSERT,UPDATE ON app.batches TO xs_app;

ALTER TABLE app.clients ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.clients FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.clients TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.clients FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.clients TO xs_app;

CREATE POLICY owner_insert ON app.clients FOR INSERT TO xs_app WITH CHECK (app.member_access(organization_id,true));

CREATE POLICY owner_update ON app.clients FOR UPDATE TO xs_app USING (app.member_access(organization_id,true)) WITH CHECK (app.member_access(organization_id,true));

GRANT INSERT,UPDATE ON app.clients TO xs_app;

ALTER TABLE app.upload_requests ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.upload_requests FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.upload_requests TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.upload_requests FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.upload_requests TO xs_app;

ALTER TABLE app.upload_challenges ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.upload_challenges FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.upload_challenges TO xs_gate USING (true) WITH CHECK (true);

ALTER TABLE app.upload_sessions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.upload_sessions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.upload_sessions TO xs_gate USING (true) WITH CHECK (true);

ALTER TABLE app.mail_throttle_events ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.mail_throttle_events FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.mail_throttle_events TO xs_gate USING (true) WITH CHECK (true);

ALTER TABLE app.ingestion_occurrences ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.ingestion_occurrences FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.ingestion_occurrences TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.ingestion_occurrences FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.ingestion_occurrences TO xs_app;

CREATE POLICY owner_insert ON app.ingestion_occurrences FOR INSERT TO xs_app WITH CHECK (app.member_access(organization_id,true));

CREATE POLICY owner_update ON app.ingestion_occurrences FOR UPDATE TO xs_app USING (app.member_access(organization_id,true)) WITH CHECK (app.member_access(organization_id,true));

GRANT INSERT,UPDATE ON app.ingestion_occurrences TO xs_app;

ALTER TABLE app.documents ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.documents FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.documents TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.documents FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.documents TO xs_app;

CREATE POLICY owner_insert ON app.documents FOR INSERT TO xs_app WITH CHECK (app.member_access(organization_id,true));

CREATE POLICY owner_update ON app.documents FOR UPDATE TO xs_app USING (app.member_access(organization_id,true)) WITH CHECK (app.member_access(organization_id,true));

GRANT INSERT,UPDATE ON app.documents TO xs_app;

ALTER TABLE app.client_submissions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.client_submissions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.client_submissions TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.client_submissions FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.client_submissions TO xs_app;

ALTER TABLE app.submission_files ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.submission_files FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.submission_files TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.submission_files FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.submission_files TO xs_app;

ALTER TABLE app.source_records ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.source_records FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.source_records TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.source_records FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.source_records TO xs_app;

ALTER TABLE app.source_rows ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.source_rows FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.source_rows TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.source_rows FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.source_rows TO xs_app;

ALTER TABLE app.source_findings ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.source_findings FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.source_findings TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.source_findings FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.source_findings TO xs_app;

ALTER TABLE app.supplier_versions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.supplier_versions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.supplier_versions TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.supplier_versions FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.supplier_versions TO xs_app;

ALTER TABLE app.purchase_order_versions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.purchase_order_versions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.purchase_order_versions TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.purchase_order_versions FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.purchase_order_versions TO xs_app;

ALTER TABLE app.purchase_order_line_versions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.purchase_order_line_versions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.purchase_order_line_versions TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.purchase_order_line_versions FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.purchase_order_line_versions TO xs_app;

ALTER TABLE app.receipt_line_versions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.receipt_line_versions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.receipt_line_versions TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.receipt_line_versions FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.receipt_line_versions TO xs_app;

ALTER TABLE app.email_versions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.email_versions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.email_versions TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.email_versions FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.email_versions TO xs_app;

ALTER TABLE app.cases ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.cases FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.cases TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.cases FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.cases TO xs_app;

ALTER TABLE app.case_revisions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.case_revisions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.case_revisions TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.case_revisions FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.case_revisions TO xs_app;

ALTER TABLE app.case_lines ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.case_lines FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.case_lines TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.case_lines FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.case_lines TO xs_app;

ALTER TABLE app.case_line_revisions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.case_line_revisions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.case_line_revisions TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.case_line_revisions FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.case_line_revisions TO xs_app;

ALTER TABLE app.evidence_links ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.evidence_links FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.evidence_links TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.evidence_links FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.evidence_links TO xs_app;

ALTER TABLE app.rule_sets ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.rule_sets FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.rule_sets TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.rule_sets FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.rule_sets TO xs_app;

ALTER TABLE app.batch_snapshots ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.batch_snapshots FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.batch_snapshots TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.batch_snapshots FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.batch_snapshots TO xs_app;

ALTER TABLE app.snapshot_analyses ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.snapshot_analyses FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.snapshot_analyses TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.snapshot_analyses FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.snapshot_analyses TO xs_app;

ALTER TABLE app.analysis_requests ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.analysis_requests FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.analysis_requests TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.analysis_requests FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.analysis_requests TO xs_app;

ALTER TABLE app.analysis_deliveries ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.analysis_deliveries FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.analysis_deliveries TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.analysis_deliveries FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.analysis_deliveries TO xs_app;

ALTER TABLE app.analysis_results ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.analysis_results FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.analysis_results TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.analysis_results FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.analysis_results TO xs_app;

ALTER TABLE app.check_results ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.check_results FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.check_results TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.check_results FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.check_results TO xs_app;

ALTER TABLE app.po_line_check_results ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.po_line_check_results FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.po_line_check_results TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.po_line_check_results FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.po_line_check_results TO xs_app;

ALTER TABLE app.check_participations ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.check_participations FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.check_participations TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.check_participations FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.check_participations TO xs_app;

ALTER TABLE app.issues ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.issues FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.issues TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.issues FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.issues TO xs_app;

ALTER TABLE app.issue_observations ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.issue_observations FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.issue_observations TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.issue_observations FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.issue_observations TO xs_app;

ALTER TABLE app.case_decisions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.case_decisions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.case_decisions TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.case_decisions FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.case_decisions TO xs_app;

ALTER TABLE app.decision_scopes ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.decision_scopes FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.decision_scopes TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.decision_scopes FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.decision_scopes TO xs_app;

ALTER TABLE app.field_provenance ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.field_provenance FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.field_provenance TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.field_provenance FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.field_provenance TO xs_app;

ALTER TABLE app.provenance_inputs ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.provenance_inputs FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.provenance_inputs TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.provenance_inputs FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.provenance_inputs TO xs_app;

ALTER TABLE app.decision_evidence ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.decision_evidence FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.decision_evidence TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.decision_evidence FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.decision_evidence TO xs_app;

ALTER TABLE app.case_events ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.case_events FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_lookup ON app.case_events TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY owner_read ON app.case_events FOR SELECT TO xs_app USING (app.member_access(organization_id));

GRANT SELECT ON app.case_events TO xs_app;

ALTER TABLE app.users ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.users FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_access ON app.users TO xs_gate USING (true) WITH CHECK (true);

ALTER TABLE app.organizations ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.organizations FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_access ON app.organizations TO xs_gate USING (true) WITH CHECK (true);

ALTER TABLE app.user_credentials ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.user_credentials FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_access ON app.user_credentials TO xs_gate USING (true) WITH CHECK (true);

ALTER TABLE app.owner_sessions ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.owner_sessions FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_access ON app.owner_sessions TO xs_gate USING (true) WITH CHECK (true);

ALTER TABLE app.account_tokens ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.account_tokens FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_access ON app.account_tokens TO xs_gate USING (true) WITH CHECK (true);

ALTER TABLE app.audit_events ENABLE ROW LEVEL SECURITY;

ALTER TABLE app.audit_events FORCE ROW LEVEL SECURITY;

CREATE POLICY gate_access ON app.audit_events TO xs_gate USING (true) WITH CHECK (true);

CREATE POLICY self_read ON app.users FOR SELECT TO xs_app USING (id=app.context_uuid('xsyncrai.user_id'));

GRANT SELECT (id,email_display,display_name,verified_at,disabled_at) ON app.users TO xs_app;

CREATE POLICY org_read ON app.organizations FOR SELECT TO xs_app USING (app.member_access(id));

GRANT SELECT ON app.organizations TO xs_app;

CREATE POLICY own_membership ON app.memberships FOR SELECT TO xs_app USING (user_id=app.context_uuid('xsyncrai.user_id'));

GRANT SELECT ON app.memberships TO xs_app;

CREATE POLICY client_stage ON app.ingestion_occurrences FOR INSERT TO xs_client WITH CHECK (app.client_request_ok(organization_id,request_id));

CREATE POLICY client_read ON app.ingestion_occurrences FOR SELECT TO xs_client USING (app.client_request_ok(organization_id,request_id));

GRANT SELECT,INSERT ON app.ingestion_occurrences TO xs_client;

CREATE POLICY client_stage ON app.documents FOR INSERT TO xs_client WITH CHECK (app.client_occurrence_ok(organization_id,occurrence_id));

CREATE POLICY client_read ON app.documents FOR SELECT TO xs_client USING (app.client_occurrence_ok(organization_id,occurrence_id));

GRANT SELECT,INSERT ON app.documents TO xs_client;

ALTER TABLE app.documents ADD CONSTRAINT client_stage_state CHECK (state='staged' OR current_user<>'xs_client');

CREATE POLICY sync_read ON app.analysis_requests FOR SELECT TO xs_sync USING (organization_id=app.context_uuid('xsyncrai.organization_id'));

GRANT SELECT ON app.analysis_requests TO xs_sync;

CREATE POLICY sync_read ON app.analysis_deliveries FOR SELECT TO xs_sync USING (organization_id=app.context_uuid('xsyncrai.organization_id'));

GRANT SELECT ON app.analysis_deliveries TO xs_sync;

CREATE POLICY sync_read ON app.analysis_results FOR SELECT TO xs_sync USING (organization_id=app.context_uuid('xsyncrai.organization_id'));

GRANT SELECT ON app.analysis_results TO xs_sync;

CREATE POLICY sync_read ON app.cases FOR SELECT TO xs_sync USING (organization_id=app.context_uuid('xsyncrai.organization_id'));

GRANT SELECT ON app.cases TO xs_sync;

CREATE POLICY sync_read ON app.batch_snapshots FOR SELECT TO xs_sync USING (organization_id=app.context_uuid('xsyncrai.organization_id'));

GRANT SELECT ON app.batch_snapshots TO xs_sync;

CREATE POLICY sync_read ON app.snapshot_analyses FOR SELECT TO xs_sync USING (organization_id=app.context_uuid('xsyncrai.organization_id'));

GRANT SELECT ON app.snapshot_analyses TO xs_sync;

CREATE POLICY sync_read ON app.rule_sets FOR SELECT TO xs_sync USING (organization_id=app.context_uuid('xsyncrai.organization_id'));

GRANT SELECT ON app.rule_sets TO xs_sync;

CREATE FUNCTION app.dispatch_candidates(p_limit integer DEFAULT 20) RETURNS TABLE(request_id uuid,organization_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT d.request_id,d.organization_id FROM app.analysis_deliveries d WHERE d.state IN ('pending','submitted') AND d.next_attempt_at<=statement_timestamp()
 ORDER BY d.next_attempt_at,d.id LIMIT least(greatest(p_limit,0),100) $$;
CREATE FUNCTION app.credential_lookup(p_email text) RETURNS TABLE(user_id uuid,password_hash text,credential_version bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT u.id,c.password_hash,u.credential_version FROM app.users u JOIN app.user_credentials c ON c.user_id=u.id
 WHERE u.email_key=p_email AND u.disabled_at IS NULL AND c.kind='password' $$;
CREATE FUNCTION app.exchange_invitation(p_digest bytea) RETURNS TABLE(request_id uuid,organization_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT r.id,r.organization_id FROM app.upload_requests r WHERE r.secret_digest=p_digest AND r.revoked_at IS NULL AND r.submitted_at IS NULL AND r.expires_at>statement_timestamp() $$;
CREATE FUNCTION app.bootstrap_org(p_id uuid,p_name text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE u uuid:=app.context_uuid('xsyncrai.user_id');
BEGIN
 IF NOT EXISTS (SELECT 1 FROM app.users WHERE id=u AND disabled_at IS NULL AND verified_at IS NOT NULL) THEN RAISE EXCEPTION 'verified identity required' USING ERRCODE='42501'; END IF;
 INSERT INTO app.organizations(id,name) VALUES(p_id,p_name);
 INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(gen_random_uuid(),p_id,u,'owner');
 RETURN p_id;
END $$;
CREATE FUNCTION app.resend_code(p_org uuid,p_request uuid,p_verifier bytea,p_key text) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.upload_requests; n integer;
BEGIN
 SELECT * INTO r FROM app.upload_requests WHERE id=p_request AND organization_id=p_org FOR UPDATE;
 IF NOT FOUND OR r.revoked_at IS NOT NULL OR r.submitted_at IS NOT NULL OR r.expires_at<=clock_timestamp() OR r.failed_attempts>=5
 OR (r.last_sent_at IS NOT NULL AND r.last_sent_at>clock_timestamp()-interval '60 seconds') THEN RAISE EXCEPTION 'code send unavailable' USING ERRCODE='42501'; END IF;
 -- Recipient/IP rate limits are checked by the service in the same transaction using throttle events.
 n:=r.code_generation+1;
 UPDATE app.upload_requests SET code_generation=n,last_sent_at=clock_timestamp() WHERE id=r.id;
 INSERT INTO app.upload_challenges(id,organization_id,request_id,generation,code_verifier,key_version,expires_at)
 VALUES(gen_random_uuid(),p_org,p_request,n,p_verifier,p_key,least(r.expires_at,clock_timestamp()+interval '10 minutes'));
 RETURN n;
END $$;
CREATE FUNCTION app.consume_code(p_org uuid,p_request uuid,p_generation integer,p_verifier bytea,p_session uuid,p_digest bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.upload_requests; c app.upload_challenges;
BEGIN
 SELECT * INTO r FROM app.upload_requests WHERE id=p_request AND organization_id=p_org FOR UPDATE;
 IF NOT FOUND OR r.revoked_at IS NOT NULL OR r.submitted_at IS NOT NULL OR r.expires_at<=clock_timestamp() OR r.failed_attempts>=5 THEN RETURN false; END IF;
 SELECT * INTO c FROM app.upload_challenges WHERE organization_id=p_org AND request_id=r.id AND generation=r.code_generation FOR UPDATE;
 IF NOT FOUND OR c.consumed_at IS NOT NULL OR c.expires_at<=clock_timestamp() OR r.code_generation<>p_generation OR c.code_verifier<>p_verifier THEN
 UPDATE app.upload_requests SET failed_attempts=failed_attempts+1 WHERE id=r.id; RETURN false;
 END IF;
 UPDATE app.upload_challenges SET consumed_at=clock_timestamp() WHERE id=c.id;
 INSERT INTO app.upload_sessions(id,organization_id,request_id,secret_digest,expires_at)
 VALUES(p_session,p_org,r.id,p_digest,least(r.expires_at,clock_timestamp()+interval '30 minutes'));
 RETURN true;
END $$;
CREATE FUNCTION app.finalize_submission(p_org uuid,p_request uuid,p_session uuid,p_id uuid,p_key text,p_fingerprint app.fingerprint,p_documents uuid[]) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.upload_requests; prior app.client_submissions; n integer;
BEGIN
 IF p_session IS DISTINCT FROM app.context_uuid('xsyncrai.upload_session_id') THEN RAISE EXCEPTION 'session scope mismatch' USING ERRCODE='42501'; END IF;
 SELECT * INTO r FROM app.upload_requests WHERE id=p_request AND organization_id=p_org FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'request unavailable' USING ERRCODE='42501'; END IF;
 -- Authenticate same-session retries even after consumption; revoked/expired sessions cannot disclose receipts.
 IF NOT EXISTS (SELECT 1 FROM app.upload_sessions WHERE id=p_session AND request_id=r.id AND organization_id=p_org AND expires_at>clock_timestamp() AND revoked_at IS NULL)
 THEN RAISE EXCEPTION 'session unavailable' USING ERRCODE='42501'; END IF;
 SELECT * INTO prior FROM app.client_submissions WHERE organization_id=p_org AND request_id=r.id;
 IF FOUND THEN
 IF prior.session_id=p_session AND prior.idempotency_key=p_key AND prior.payload_fingerprint=p_fingerprint THEN RETURN prior.id; END IF;
 RAISE EXCEPTION 'submission conflict' USING ERRCODE='23505'; END IF;
 IF r.revoked_at IS NOT NULL OR r.submitted_at IS NOT NULL OR r.expires_at<=clock_timestamp() THEN RAISE EXCEPTION 'request closed' USING ERRCODE='42501'; END IF;
 n:=cardinality(p_documents);
 IF n IS NULL OR n<1 OR n>10 OR (SELECT count(DISTINCT x) FROM unnest(p_documents) x)<>n THEN RAISE EXCEPTION 'invalid file count'; END IF;
 PERFORM id FROM app.documents WHERE organization_id=p_org AND id=ANY(p_documents) ORDER BY id FOR UPDATE;
 IF (SELECT count(*) FROM app.documents d JOIN app.ingestion_occurrences o ON o.id=d.occurrence_id AND o.organization_id=d.organization_id
 WHERE d.id=ANY(p_documents) AND d.organization_id=p_org AND o.request_id=r.id AND d.state='validated' AND d.byte_count<=10000000)<>n
 OR (SELECT sum(byte_count) FROM app.documents WHERE id=ANY(p_documents) AND organization_id=p_org)>50000000
 THEN RAISE EXCEPTION 'files unavailable' USING ERRCODE='42501'; END IF;
 INSERT INTO app.client_submissions(id,organization_id,request_id,session_id,idempotency_key,payload_fingerprint,file_count)
 VALUES(p_id,p_org,r.id,p_session,p_key,p_fingerprint,n);
 INSERT INTO app.submission_files(id,organization_id,request_id,submission_id,document_id) SELECT gen_random_uuid(),p_org,r.id,p_id,x FROM unnest(p_documents) x;
 UPDATE app.documents SET state='finalized',finalized_at=clock_timestamp() WHERE id=ANY(p_documents) AND organization_id=p_org;
 UPDATE app.upload_requests SET submitted_at=clock_timestamp() WHERE id=r.id;
 INSERT INTO app.audit_events(id,organization_id,actor_kind,upload_session_id,event_type,correlation_id,metadata)
 VALUES(gen_random_uuid(),p_org,'client',p_session,'submission_finalized',p_id,jsonb_build_object('submission_id',p_id,'file_count',n));
 -- submitted_at closes every session through the request check; preserve the submitting session for receipt-only retry.
 RETURN p_id;
END $$;


GRANT INSERT ON app.organizations,app.memberships,app.upload_challenges,app.upload_sessions,app.client_submissions,app.submission_files,app.audit_events TO xs_gate;

GRANT UPDATE ON app.upload_requests,app.upload_challenges,app.documents TO xs_gate;

REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA app FROM PUBLIC;

GRANT EXECUTE ON FUNCTION app.context_uuid(text),app.member_access(uuid,boolean) TO xs_app;

GRANT EXECUTE ON FUNCTION app.client_request_ok(uuid,uuid),app.client_occurrence_ok(uuid,uuid) TO xs_client;

GRANT EXECUTE ON FUNCTION app.context_uuid(text) TO xs_client,xs_sync,xs_gate;

GRANT EXECUTE ON FUNCTION app.dispatch_candidates(integer) TO xs_sync;

GRANT EXECUTE ON FUNCTION app.credential_lookup(text),app.exchange_invitation(bytea),app.resend_code(uuid,uuid,bytea,text),app.consume_code(uuid,uuid,integer,bytea,uuid,bytea) TO xs_auth;

GRANT EXECUTE ON FUNCTION app.bootstrap_org(uuid,text) TO xs_app;

GRANT EXECUTE ON FUNCTION app.finalize_submission(uuid,uuid,uuid,uuid,text,app.fingerprint,uuid[]) TO xs_client;

ALTER FUNCTION app.member_access(uuid,boolean) OWNER TO xs_gate;

ALTER FUNCTION app.client_request_ok(uuid,uuid) OWNER TO xs_gate;

ALTER FUNCTION app.client_occurrence_ok(uuid,uuid) OWNER TO xs_gate;

ALTER FUNCTION app.dispatch_candidates(integer) OWNER TO xs_gate;

ALTER FUNCTION app.credential_lookup(text) OWNER TO xs_gate;

ALTER FUNCTION app.exchange_invitation(bytea) OWNER TO xs_gate;

ALTER FUNCTION app.bootstrap_org(uuid,text) OWNER TO xs_gate;

ALTER FUNCTION app.resend_code(uuid,uuid,bytea,text) OWNER TO xs_gate;

ALTER FUNCTION app.consume_code(uuid,uuid,integer,bytea,uuid,bytea) OWNER TO xs_gate;

ALTER FUNCTION app.finalize_submission(uuid,uuid,uuid,uuid,text,app.fingerprint,uuid[]) OWNER TO xs_gate;

GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA app TO xs_gate;

SET ROLE xs_eval_owner;
CREATE TABLE evaluation.sealed_datasets(id uuid PRIMARY KEY,version text NOT NULL UNIQUE,manifest jsonb NOT NULL,seed_digest bytea NOT NULL,frozen_at timestamptz NOT NULL);
CREATE TABLE evaluation.labels(id uuid PRIMARY KEY,dataset_id uuid NOT NULL REFERENCES evaluation.sealed_datasets(id),case_ref uuid NOT NULL,expected jsonb NOT NULL);
RESET ROLE;
GRANT USAGE ON SCHEMA evaluation TO xs_evaluator;
GRANT SELECT,INSERT ON ALL TABLES IN SCHEMA evaluation TO xs_evaluator;


-- Reference application result-import transaction. Caller validates the HTTP
-- result/check contract and derives outcome before calling; this is not a rule engine.
CREATE FUNCTION app.import_result(p_org uuid,p_request uuid,p_id uuid,p_fingerprint app.fingerprint,p_payload jsonb,p_outcome text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; c app.cases; prior app.analysis_results; current_context bigint; request_context bigint;
BEGIN
 IF p_org IS DISTINCT FROM app.context_uuid('xsyncrai.organization_id') THEN RAISE EXCEPTION 'worker scope mismatch' USING ERRCODE='42501'; END IF;
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request AND organization_id=p_org;
 IF NOT FOUND THEN RAISE EXCEPTION 'request unavailable'; END IF;
 -- Match common writer order: batch, then case. No network call occurs here.
 SELECT context_version INTO current_context FROM app.batches WHERE id=r.batch_id AND organization_id=p_org FOR UPDATE;
 SELECT * INTO c FROM app.cases WHERE id=r.case_id AND organization_id=p_org FOR UPDATE;
 SELECT * INTO prior FROM app.analysis_results WHERE request_id=r.id AND organization_id=p_org;
 IF FOUND THEN
 IF prior.result_fingerprint=p_fingerprint AND prior.payload=p_payload THEN RETURN prior.id; END IF;
 RAISE EXCEPTION 'result identity conflict' USING ERRCODE='23505'; END IF;
 SELECT s.context_version INTO request_context FROM app.snapshot_analyses a JOIN app.batch_snapshots s ON s.id=a.snapshot_id AND s.organization_id=a.organization_id
 WHERE a.id=r.snapshot_analysis_id AND a.organization_id=p_org;
 IF p_outcome NOT IN ('awaiting_review','auto_cleared','human_resolved') OR p_outcome IS NULL THEN RAISE EXCEPTION 'invalid derived outcome'; END IF;
 IF c.active_request_id IS DISTINCT FROM r.id OR c.version<>r.expected_case_version OR c.rejected_at IS NOT NULL OR current_context<>request_context
 OR NOT EXISTS (SELECT 1 FROM app.case_revisions v WHERE v.id=r.case_revision_id AND v.case_id=c.id AND v.organization_id=p_org AND v.revision=c.input_revision) THEN
 INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition)
 VALUES(p_id,p_org,c.id,r.id,p_payload,p_fingerprint,'historical'); RETURN p_id;
 END IF;
 INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition)
 VALUES(p_id,p_org,c.id,r.id,p_payload,p_fingerprint,'accepted');
 UPDATE app.cases SET accepted_result_id=p_id,last_accepted_outcome=p_outcome,accepted_is_stale=false,processing='completed',version=version+1 WHERE id=c.id;
 UPDATE app.analysis_deliveries SET state='imported' WHERE request_id=r.id;
 INSERT INTO app.case_events(id,organization_id,case_id,event_type,request_id) VALUES(gen_random_uuid(),p_org,c.id,'analysis_accepted',r.id);
 RETURN p_id;
END $$;
ALTER FUNCTION app.import_result(uuid,uuid,uuid,app.fingerprint,jsonb,text) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.import_result(uuid,uuid,uuid,app.fingerprint,jsonb,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.import_result(uuid,uuid,uuid,app.fingerprint,jsonb,text) TO xs_sync;
GRANT UPDATE ON app.batches,app.cases,app.analysis_deliveries TO xs_gate;
GRANT INSERT ON app.analysis_results,app.case_events TO xs_gate;

CREATE FUNCTION app.validate_resolution_scope() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,app AS $$
BEGIN
 IF NOT EXISTS (SELECT 1 FROM app.issues i JOIN app.case_decisions d ON d.case_id=i.case_id AND d.organization_id=i.organization_id
 WHERE i.id=NEW.issue_id AND d.id=NEW.decision_id AND i.organization_id=NEW.organization_id AND i.category='business' AND d.kind='resolve')
 THEN RAISE EXCEPTION 'only business exception resolutions have issue scopes' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
ALTER FUNCTION app.validate_resolution_scope() OWNER TO xs_app_owner;
REVOKE ALL ON FUNCTION app.validate_resolution_scope() FROM PUBLIC;
CREATE TRIGGER validate_resolution_scope BEFORE INSERT ON app.decision_scopes FOR EACH ROW EXECUTE FUNCTION app.validate_resolution_scope();
