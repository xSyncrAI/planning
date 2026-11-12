DROP TRIGGER finalization_audit_publish ON app.audit_events;
DROP FUNCTION app.finalization_audit_insert();
DROP FUNCTION app.finalize_owner_batch(uuid,uuid,text,uuid[],uuid[],uuid);
DROP TABLE app.batch_finalization_documents;
DROP TABLE app.batch_finalizations;
