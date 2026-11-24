ALTER FUNCTION app.pdf_field(text,text,boolean,boolean) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_field(text,text,boolean,boolean) FROM PUBLIC;
ALTER FUNCTION app.pdf_effective_input(jsonb,jsonb,text) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_effective_input(jsonb,jsonb,text) FROM PUBLIC;
ALTER FUNCTION app.pdf_records_valid(jsonb,jsonb) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_records_valid(jsonb,jsonb) FROM PUBLIC;
ALTER FUNCTION app.pdf_clearance_guard(jsonb,jsonb,text) OWNER TO xs_gate;
REVOKE ALL ON FUNCTION app.pdf_clearance_guard(jsonb,jsonb,text) FROM PUBLIC;
