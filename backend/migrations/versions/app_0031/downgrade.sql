DROP TABLE app.evaluation_batch_slices;
DROP TABLE app.evaluation_reports;
DROP FUNCTION app.evaluation_batch_scope(uuid,uuid);
DROP FUNCTION app.evaluation_immutable();
REVOKE USAGE ON SCHEMA app FROM xs_eval_publisher;
