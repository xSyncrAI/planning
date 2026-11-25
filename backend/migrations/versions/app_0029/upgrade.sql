CREATE TABLE app.run_acceptances (
 organization_id uuid NOT NULL, case_id uuid NOT NULL, request_id uuid NOT NULL,
 result_id uuid NOT NULL, event_id uuid NOT NULL, recorded_at timestamptz NOT NULL,
 outcome text NOT NULL CHECK(outcome IN ('awaiting_review','auto_cleared','human_resolved')),
 evaluator_version text NOT NULL, basis_version text NOT NULL,
 complete boolean NOT NULL CHECK(complete),
 PRIMARY KEY(organization_id,case_id,request_id),
 UNIQUE(organization_id,case_id,request_id,result_id),
 FOREIGN KEY(organization_id,case_id,request_id) REFERENCES app.analysis_requests(organization_id,case_id,id),
 FOREIGN KEY(organization_id,case_id,result_id) REFERENCES app.analysis_results(organization_id,case_id,id),
 FOREIGN KEY(organization_id,event_id) REFERENCES app.case_events(organization_id,id)
);
CREATE TABLE app.run_resolution_observations (
 organization_id uuid NOT NULL, case_id uuid NOT NULL, request_id uuid NOT NULL,
 decision_id uuid NOT NULL, issue_id uuid NOT NULL, observation_id uuid NOT NULL,
 applicable boolean NOT NULL, reason text NOT NULL CHECK(reason IN ('applicable','changed_scope','not_eligible','missing_observation','unprovable_scope')),
 PRIMARY KEY(organization_id,case_id,request_id,decision_id,issue_id),
 FOREIGN KEY(organization_id,case_id,request_id) REFERENCES app.run_acceptances(organization_id,case_id,request_id),
 FOREIGN KEY(organization_id,case_id,decision_id,issue_id) REFERENCES app.decision_resolution_bases(organization_id,case_id,decision_id,issue_id),
 FOREIGN KEY(organization_id,case_id,issue_id,observation_id) REFERENCES app.issue_observations(organization_id,case_id,issue_id,id)
);
CREATE INDEX case_runs_discovery ON app.analysis_requests(organization_id,case_id,created_at,id);
CREATE INDEX case_revisions_discovery ON app.case_revisions(organization_id,case_id,revision,id);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['run_acceptances','run_resolution_observations'] LOOP
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY member_read ON app.%I FOR SELECT TO xs_app USING(app.member_access(organization_id))',t);
  EXECUTE format('CREATE POLICY gate_access ON app.%I TO xs_gate USING(true) WITH CHECK(true)',t);
  EXECUTE format('GRANT SELECT ON app.%I TO xs_app',t);
  EXECUTE format('GRANT SELECT,INSERT ON app.%I TO xs_gate',t);
  EXECUTE format('CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.deny_rewrite()',t);
 END LOOP;
END $$;

-- Canonical result evaluation supplies eligibility. Compare each retained basis,
-- including partial and multiple matching resolutions, without inventing an actor.
CREATE FUNCTION app.run_resolution_state(p_org uuid,p_case uuid,p_result uuid) RETURNS TABLE(
 decision_id uuid,issue_id uuid,observation_id uuid,applicable boolean,reason text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE b record; item jsonb; e jsonb; basis jsonb; payload jsonb; env jsonb; current_check jsonb;
BEGIN
 SELECT a.payload,s.payload INTO payload,env FROM app.analysis_results a JOIN app.sync_envelopes s ON s.organization_id=a.organization_id AND s.request_id=a.request_id WHERE a.organization_id=p_org AND a.case_id=p_case AND a.id=p_result;
 e:=app.decision_evaluation(p_org,p_case,p_result);
 FOR b IN SELECT * FROM app.decision_resolution_bases r WHERE r.organization_id=p_org AND r.case_id=p_case ORDER BY r.decision_id,r.issue_id LOOP
  decision_id:=b.decision_id; issue_id:=b.issue_id; observation_id:=b.observation_id; applicable:=false;
  SELECT value INTO item FROM jsonb_array_elements(e->'items') WHERE value->>'issue_id'=b.issue_id::text;
  reason:='missing_observation';
  IF item IS NOT NULL THEN
   SELECT o.scope_content INTO current_check FROM app.issue_observations o WHERE o.organization_id=p_org AND o.case_id=p_case AND o.id=(item->>'observation_id')::uuid;
   basis:=app.decision_basis(current_check,payload,env);
   reason:=CASE WHEN basis IS NULL THEN 'unprovable_scope' WHEN basis<>b.basis THEN 'changed_scope' WHEN NOT coalesce((item->>'resolved')::boolean,false) THEN 'not_eligible' ELSE 'applicable' END;
   applicable:=reason='applicable';
  END IF;
  RETURN NEXT;
 END LOOP;
END $$;

-- This trigger is part of the existing fenced promotion transaction. Failure
-- rolls back result acceptance, case changes and the event together.
CREATE FUNCTION app.record_run_acceptance() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE a app.analysis_results;
BEGIN
 IF NEW.event_type<>'analysis_accepted' OR NEW.metadata->>'evaluator' IS DISTINCT FROM 'application-clearance-v1' THEN RETURN NEW; END IF;
 SELECT * INTO a FROM app.analysis_results WHERE organization_id=NEW.organization_id AND case_id=NEW.case_id AND request_id=NEW.request_id;
 IF NOT FOUND OR a.disposition<>'accepted' OR NOT EXISTS(SELECT 1 FROM app.cases c WHERE c.organization_id=NEW.organization_id AND c.id=NEW.case_id AND c.accepted_result_id=a.id) THEN RAISE EXCEPTION 'invalid acceptance identity' USING ERRCODE='23514'; END IF;
 -- Other legacy producers retain unknown applicability rather than false proof.
 IF NEW.metadata->>'evaluator' IS DISTINCT FROM 'application-clearance-v1' THEN RETURN NEW; END IF;
 INSERT INTO app.run_acceptances VALUES(NEW.organization_id,NEW.case_id,NEW.request_id,a.id,NEW.id,NEW.created_at,NEW.metadata->>'outcome',NEW.metadata->>'evaluator','decision-scope-v1',true);
 INSERT INTO app.run_resolution_observations SELECT NEW.organization_id,NEW.case_id,NEW.request_id,s.* FROM app.run_resolution_state(NEW.organization_id,NEW.case_id,a.id) s;
 RETURN NEW;
END $$;
CREATE TRIGGER record_run_acceptance AFTER INSERT ON app.case_events FOR EACH ROW EXECUTE FUNCTION app.record_run_acceptance();

CREATE FUNCTION app.current_run_resolutions(p_org uuid,p_case uuid) RETURNS TABLE(
 decision_id uuid,issue_id uuid,observation_id uuid,applicable boolean,reason text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE rid uuid; fresh boolean;
BEGIN
 IF NOT app.member_access(p_org) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 SELECT accepted_result_id,app.business_current(p_org,p_case) AND rejected_at IS NULL INTO rid,fresh FROM app.cases WHERE organization_id=p_org AND id=p_case;
 IF NOT FOUND THEN RETURN; END IF;
 RETURN QUERY SELECT s.decision_id,s.issue_id,s.observation_id,s.applicable AND coalesce(fresh,false),CASE WHEN NOT coalesce(fresh,false) THEN 'stale_or_absent' ELSE s.reason END FROM app.run_resolution_state(p_org,p_case,rid) s;
END $$;
DO $$ DECLARE f record; BEGIN
 FOR f IN SELECT p.oid::regprocedure AS signature FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='app' AND p.proname IN('run_resolution_state','record_run_acceptance','current_run_resolutions') LOOP
  EXECUTE format('ALTER FUNCTION %s OWNER TO xs_gate',f.signature);
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC',f.signature);
 END LOOP;
END $$;
GRANT EXECUTE ON FUNCTION app.current_run_resolutions(uuid,uuid) TO xs_app;

-- Internal transport remains inaccessible as tables to xs_app. This helper
-- checks current tenant/case authority and bounds each retained private object.
CREATE FUNCTION app.history_run_source(p_org uuid,p_case uuid,p_run uuid) RETURNS TABLE(
 envelope jsonb,envelope_fingerprint text,stored_result jsonb,stored_fingerprint text,envelope_request uuid,stored_request uuid)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF NOT app.member_access(p_org) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE='42501'; END IF;
 RETURN QUERY SELECT CASE WHEN octet_length(e.payload::text)<=33554432 THEN e.payload END,e.fingerprint::text,
 CASE WHEN octet_length(s.payload::text)<=67108864 THEN s.payload END,s.fingerprint::text,e.request_id,s.request_id
 FROM app.analysis_requests r LEFT JOIN app.sync_envelopes e ON e.organization_id=r.organization_id AND e.request_id=r.id
 LEFT JOIN app.sync_results s ON s.organization_id=r.organization_id AND s.request_id=r.id
 WHERE r.organization_id=p_org AND r.case_id=p_case AND r.id=p_run;
END $$;
ALTER FUNCTION app.history_run_source(uuid,uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.history_run_source(uuid,uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.history_run_source(uuid,uuid,uuid) TO xs_app;
