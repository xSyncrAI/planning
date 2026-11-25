DROP FUNCTION app.history_run_source(uuid,uuid,uuid);
DROP TRIGGER record_run_acceptance ON app.case_events;
DROP FUNCTION app.current_run_resolutions(uuid,uuid);
DROP FUNCTION app.record_run_acceptance();
DROP FUNCTION app.run_resolution_state(uuid,uuid,uuid);
DROP TABLE app.run_resolution_observations,app.run_acceptances;
DROP INDEX app.case_runs_discovery;
DROP INDEX app.case_revisions_discovery;
