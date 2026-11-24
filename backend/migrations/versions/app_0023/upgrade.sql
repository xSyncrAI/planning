CREATE TABLE app.pdf_capability_heartbeats (
 worker_id uuid PRIMARY KEY,
 observed_at timestamptz NOT NULL,
 available boolean NOT NULL
);
ALTER TABLE app.pdf_capability_heartbeats ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.pdf_capability_heartbeats FORCE ROW LEVEL SECURITY;
CREATE POLICY gate_access ON app.pdf_capability_heartbeats TO xs_gate USING(true) WITH CHECK(true);
GRANT SELECT,INSERT,UPDATE ON app.pdf_capability_heartbeats TO xs_gate;
CREATE FUNCTION app.pdf_capability_heartbeat(p_worker uuid,p_available boolean) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,app AS $$
BEGIN
 IF p_available IS NULL THEN RETURN false; END IF;
 INSERT INTO app.pdf_capability_heartbeats VALUES(p_worker,clock_timestamp(),p_available) ON CONFLICT(worker_id) DO UPDATE SET observed_at=excluded.observed_at,available=excluded.available;
 RETURN true;
END $$;
ALTER FUNCTION app.pdf_capability_heartbeat(uuid,boolean) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_capability_heartbeat(uuid,boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.pdf_capability_heartbeat(uuid,boolean) TO xs_sync;
