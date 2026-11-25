CREATE OR REPLACE FUNCTION app.validate_resolution_scope() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,app AS $$
BEGIN
 IF NOT EXISTS (SELECT 1 FROM app.issues i JOIN app.case_decisions d ON d.case_id=i.case_id AND d.organization_id=i.organization_id
 WHERE i.id=NEW.issue_id AND d.id=NEW.decision_id AND i.organization_id=NEW.organization_id AND i.category='business' AND d.kind='resolve')
 THEN RAISE EXCEPTION 'only business exception resolutions have issue scopes' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;


CREATE OR REPLACE FUNCTION app.business_promote(p_request uuid,p_token uuid,p_generation bigint,p_fingerprint text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE r app.analysis_requests; c app.cases; b app.batches; p app.business_promotions; output jsonb; envelope jsonb;
 fingerprint text; chosen_disposition text; outcome text; rid uuid; rule uuid; doc uuid; effective jsonb; interpretation jsonb; preparation uuid; prior_interpretation jsonb;
BEGIN
 SELECT * INTO r FROM app.analysis_requests WHERE id=p_request;
 PERFORM id FROM app.organizations WHERE id=r.organization_id FOR SHARE;
 PERFORM organization_id FROM app.analysis_selections WHERE organization_id=r.organization_id FOR SHARE;
 SELECT * INTO b FROM app.batches WHERE organization_id=r.organization_id AND id=r.batch_id FOR UPDATE;
 PERFORM id FROM app.cases WHERE organization_id=r.organization_id AND batch_id=r.batch_id ORDER BY id FOR UPDATE;
 SELECT * INTO c FROM app.cases WHERE organization_id=r.organization_id AND id=r.case_id;
 SELECT * INTO p FROM app.business_promotions WHERE request_id=p_request FOR UPDATE;
 IF p.state IN ('accepted','historical') THEN
  IF NOT EXISTS(SELECT 1 FROM app.sync_results WHERE request_id=p_request AND app.sync_results.fingerprint::text=p_fingerprint) THEN RAISE EXCEPTION 'result_fingerprint_mismatch' USING ERRCODE='22023'; END IF;
  RETURN jsonb_build_object('result_id',p.result_id,'disposition',p.state,'outcome',(SELECT metadata->>'outcome' FROM app.case_events WHERE organization_id=r.organization_id AND case_id=r.case_id AND request_id=p_request AND event_type='analysis_accepted' ORDER BY created_at,id LIMIT 1));
 END IF;
 IF p.state<>'running' OR p.lease_token IS DISTINCT FROM p_token OR p.generation<>p_generation OR p.lease_expires_at<=clock_timestamp() THEN RETURN NULL; END IF;
 SELECT payload,sr.fingerprint INTO output,fingerprint FROM app.sync_results sr WHERE request_id=p_request;
 SELECT payload INTO envelope FROM app.sync_envelopes WHERE request_id=p_request;
 IF fingerprint IS DISTINCT FROM p_fingerprint OR NOT app.business_complete(output,envelope) THEN RAISE EXCEPTION 'invalid_business_result' USING ERRCODE='22023'; END IF;
 rule:=(r.input_payload->'configuration'->>'rule_set_id')::uuid;
 -- Serialize security/normalization authority with revocation before accepting.
 FOR doc IN SELECT (value->>'document_id')::uuid FROM jsonb_array_elements(envelope->'documents') ORDER BY value->>'document_id' LOOP
  PERFORM document_id FROM app.document_validations WHERE organization_id=r.organization_id AND document_id=doc FOR SHARE;
  PERFORM id FROM app.document_normalizations WHERE organization_id=r.organization_id AND document_id=doc FOR SHARE;
  PERFORM id FROM app.documents WHERE organization_id=r.organization_id AND id=doc FOR SHARE;
 END LOOP;
 chosen_disposition:='historical';
 IF c.active_request_id=r.id AND c.version=r.expected_case_version AND c.input_revision=(r.input_payload->>'input_revision')::bigint AND c.rejected_at IS NULL AND b.context_generation=(r.input_payload->>'context_generation')::bigint
 AND app.sync_authorized(p_request) AND EXISTS(SELECT 1 FROM app.analysis_selections WHERE organization_id=r.organization_id AND rule_set_id=rule)
 AND NOT EXISTS(SELECT 1 FROM app.case_decisions WHERE organization_id=r.organization_id AND case_id=r.case_id AND created_at>r.created_at)
 THEN chosen_disposition:='accepted'; END IF;
 IF p.lease_expires_at<=clock_timestamp() THEN RETURN NULL; END IF;
 effective:=CASE WHEN output->>'transport_version'='durable-business-v4' THEN app.pdf_effective_input(output,envelope,r.case_id::text) ELSE r.input_payload->'case_input' END;
 rid:=app.business_uuid(r.id,CASE WHEN output->>'transport_version'='durable-business-v4' THEN 'accepted-analysis-v4' ELSE 'accepted-analysis-v2' END);
 INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition,model_version,prompt_version,graph_version)
 VALUES(rid,r.organization_id,r.case_id,r.id,output,fingerprint,chosen_disposition,CASE WHEN output->>'transport_version'='durable-business-v4' THEN output->>'model_version' END,CASE WHEN output->>'transport_version'='durable-business-v4' THEN output->>'prompt_version' END,output->>'graph_version');
 IF output->>'transport_version'='durable-business-v4' THEN
  FOR interpretation IN SELECT value FROM jsonb_array_elements(output->'extractions') LOOP
   SELECT id INTO preparation FROM app.pdf_preparations WHERE organization_id=r.organization_id AND document_id=(interpretation->>'document_id')::uuid;
   SELECT payload INTO prior_interpretation FROM app.pdf_interpretations WHERE id=(interpretation->>'id')::uuid;
   IF prior_interpretation IS NOT NULL AND prior_interpretation<>interpretation THEN RAISE EXCEPTION 'interpretation_conflict' USING ERRCODE='23505'; END IF;
   INSERT INTO app.pdf_interpretations(id,organization_id,document_id,preparation_id,content_fingerprint,payload) VALUES((interpretation->>'id')::uuid,r.organization_id,(interpretation->>'document_id')::uuid,preparation,app.analysis_fingerprint(interpretation),interpretation) ON CONFLICT DO NOTHING;
   INSERT INTO app.analysis_pdf_interpretations VALUES(r.organization_id,rid,(interpretation->>'id')::uuid);
  END LOOP;
 END IF;
 IF chosen_disposition='accepted' THEN
  outcome:='awaiting_review';
  IF jsonb_array_length(output->'blockers'->r.case_id::text)=0 AND NOT EXISTS(
   SELECT 1 FROM jsonb_array_elements(output->'checks') item,jsonb_array_elements(item->'participants') pt
   WHERE pt->>'case_id'=r.case_id::text AND (item->>'execution_state'<>'completed' OR item->>'result'<>'pass'))
   AND NOT EXISTS(SELECT 1 FROM unnest(ARRAY['invoice_number','invoice_date','currency','tax','shipping','discount','invoice_total']) name WHERE effective->'header'->>name IS NULL)
   AND effective->'header'->>'currency'='USD'
   AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(effective->'lines') ln,unnest(ARRAY['line_number','po_line_number','item_code','quantity','unit','unit_price','line_amount']) name WHERE ln->>name IS NULL)
   AND (SELECT count(*)=count(DISTINCT ln->>'line_number') FROM jsonb_array_elements(effective->'lines') ln)
   AND EXISTS(SELECT 1 FROM jsonb_array_elements(envelope->'context'->'reference_records') ref WHERE ref ? 'supplier_name' AND ref->>'supplier_id'=effective->'header'->>'supplier_id')
   AND EXISTS(SELECT 1 FROM jsonb_array_elements(envelope->'context'->'reference_records') ref WHERE ref ? 'po_date' AND ref->>'po_number'=effective->'header'->>'po_number' AND ref->>'supplier_id'=effective->'header'->>'supplier_id')
   AND (output->>'transport_version'<>'durable-business-v4' OR app.pdf_clearance_guard(output,envelope,r.case_id::text))
  THEN outcome:='auto_cleared'; END IF;
  PERFORM app.business_observations(p_request,rid,output);
  INSERT INTO app.business_explanations VALUES(r.organization_id,rid,r.case_id,jsonb_build_object('renderer_version',output->'versions'->>'renderer','findings',output->'explanations','notices',output->'notices','case_findings',output->'case_findings'->r.case_id::text));
  IF output->>'transport_version'='durable-business-v3' THEN
   INSERT INTO app.matching_recommendations(organization_id,result_id,case_id,investigation_id,payload)
   SELECT r.organization_id,rid,r.case_id,(v->>'investigation_id')::uuid,
     (v-'tools'-'calls')||jsonb_build_object(
      'requested_model',output->'configuration'->'matching'->'model',
      'returned_model',v->'calls'->-1->'returned_model',
      'prompt_version',output->'configuration'->'matching'->'prompt_version',
      'tool_version',output->'configuration'->'matching'->'tool_version',
      'call_count',jsonb_array_length(v->'calls'))
   FROM jsonb_array_elements(output->'investigations') v WHERE v->>'case_id'=r.case_id::text;
  END IF;

  UPDATE app.cases SET accepted_result_id=rid,last_accepted_outcome=outcome,accepted_is_stale=false,processing='completed',version=version+1 WHERE id=r.case_id;
  INSERT INTO app.case_events(id,organization_id,case_id,event_type,request_id,metadata) VALUES(gen_random_uuid(),r.organization_id,r.case_id,'analysis_accepted',r.id,jsonb_build_object('outcome',outcome,'evaluator','application-clearance-v1'));
 END IF;
 IF output->>'transport_version'='durable-business-v4' AND p.lease_expires_at<=clock_timestamp() THEN RAISE EXCEPTION 'pdf_promotion_lost_lease' USING ERRCODE='22023'; END IF;
 UPDATE app.business_promotions SET state=chosen_disposition,result_id=rid,evaluator_version='application-clearance-v1',lease_token=NULL,lease_expires_at=NULL WHERE request_id=p_request;
 UPDATE app.sync_jobs SET disposition=chosen_disposition WHERE request_id=p_request;
 RETURN jsonb_build_object('result_id',rid,'disposition',chosen_disposition,'outcome',outcome);
END $$;

DROP FUNCTION app.publish_owner_decision(uuid,uuid,jsonb,text);
DROP FUNCTION app.owner_decision_context(uuid,uuid);
DROP FUNCTION app.decision_evaluation(uuid,uuid,uuid);
DROP FUNCTION app.decision_basis(jsonb,jsonb,jsonb);
DROP FUNCTION app.decision_lineage(jsonb,text,text[]);
DROP TABLE app.decision_resolution_bases;
DROP TABLE app.decision_request_targets;
DROP TABLE app.decision_receipts;
REVOKE INSERT ON app.case_decisions,app.decision_scopes,app.decision_evidence FROM xs_gate;
