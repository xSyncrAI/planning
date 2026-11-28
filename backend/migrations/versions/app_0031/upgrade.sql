CREATE TABLE app.evaluation_reports (
 organization_id uuid NOT NULL REFERENCES app.organizations(id),
 run_id uuid NOT NULL,
 dataset_version text NOT NULL CHECK(length(dataset_version) BETWEEN 1 AND 80),
 cohort text NOT NULL CHECK(cohort IN ('independent_heldout','development','compromised')),
 executed_at timestamptz NOT NULL,
 published_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 digest text NOT NULL CHECK(digest ~ '^[a-f0-9]{64}$'),
 report jsonb NOT NULL CHECK(jsonb_typeof(report)='object' AND octet_length(report::text)<=1048576),
 PRIMARY KEY(organization_id,run_id)
);
CREATE TABLE app.evaluation_batch_slices (
 organization_id uuid NOT NULL,
 run_id uuid NOT NULL,
 batch_id uuid NOT NULL,
 PRIMARY KEY(organization_id,run_id,batch_id),
 FOREIGN KEY(organization_id,run_id) REFERENCES app.evaluation_reports(organization_id,run_id),
 FOREIGN KEY(organization_id,batch_id) REFERENCES app.batches(organization_id,id)
);
ALTER TABLE app.evaluation_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.evaluation_reports FORCE ROW LEVEL SECURITY;
ALTER TABLE app.evaluation_batch_slices ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.evaluation_batch_slices FORCE ROW LEVEL SECURITY;
CREATE POLICY publication_read ON app.evaluation_reports FOR SELECT TO xs_app USING(app.member_access(organization_id,false));
CREATE POLICY publication_read ON app.evaluation_batch_slices FOR SELECT TO xs_app USING(app.member_access(organization_id,false));
CREATE POLICY publisher_read ON app.evaluation_reports FOR SELECT TO xs_eval_publisher USING(true);
CREATE POLICY publisher_insert ON app.evaluation_reports FOR INSERT TO xs_eval_publisher WITH CHECK(true);
CREATE POLICY publisher_read ON app.evaluation_batch_slices FOR SELECT TO xs_eval_publisher USING(true);
CREATE POLICY publisher_insert ON app.evaluation_batch_slices FOR INSERT TO xs_eval_publisher WITH CHECK(true);
GRANT USAGE ON SCHEMA app TO xs_eval_publisher;
GRANT SELECT ON app.evaluation_reports,app.evaluation_batch_slices TO xs_app;
GRANT SELECT,INSERT ON app.evaluation_reports,app.evaluation_batch_slices TO xs_eval_publisher;
CREATE FUNCTION app.evaluation_batch_scope(p_org uuid,p_batch uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
 SELECT EXISTS(SELECT 1 FROM app.batches WHERE organization_id=p_org AND id=p_batch)
$$;
ALTER FUNCTION app.evaluation_batch_scope(uuid,uuid) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.evaluation_batch_scope(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.evaluation_batch_scope(uuid,uuid) TO xs_eval_publisher;
CREATE FUNCTION app.evaluation_immutable() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN RAISE EXCEPTION 'evaluation_publication_is_immutable' USING ERRCODE='55000'; END
$$;
REVOKE ALL ON FUNCTION app.evaluation_immutable() FROM PUBLIC;
CREATE TRIGGER evaluation_immutable BEFORE UPDATE OR DELETE ON app.evaluation_reports FOR EACH ROW EXECUTE FUNCTION app.evaluation_immutable();
CREATE TRIGGER evaluation_immutable BEFORE UPDATE OR DELETE ON app.evaluation_batch_slices FOR EACH ROW EXECUTE FUNCTION app.evaluation_immutable();
CREATE INDEX evaluation_discovery ON app.evaluation_reports(organization_id,published_at DESC,run_id DESC);
