DROP FUNCTION app.submit_owner_pdf_analysis(uuid,uuid,uuid,text,jsonb,jsonb);
DROP FUNCTION app.pdf_analysis_readiness(uuid,uuid,jsonb);
DROP FUNCTION app.pdf_analysis_evidence_ready(uuid,uuid,uuid[]);
DROP FUNCTION app.pdf_capability_heartbeat(uuid,boolean);
DROP TABLE app.pdf_capability_heartbeats;
