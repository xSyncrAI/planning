-- Historical checks retain their original empty scope. PDF recovery adds an
-- immutable complete-extraction scope without rewriting prior observations.
ALTER TABLE app.sync_shared_checks ADD COLUMN extraction_scope text NOT NULL DEFAULT '' CHECK(extraction_scope='' OR extraction_scope~'^[0-9a-f]{64}$');
DROP INDEX app.sync_shared_scope;
CREATE UNIQUE INDEX sync_shared_scope ON app.sync_shared_checks(organization_id,snapshot_id,rule_set_id,extraction_scope,(payload->>'check_type'),(payload->>'subject')) WHERE payload->>'scope'='po_line';
ALTER TABLE app.po_line_check_results ADD COLUMN extraction_scope text NOT NULL DEFAULT '' CHECK(extraction_scope='' OR extraction_scope~'^[0-9a-f]{64}$');
ALTER TABLE app.po_line_check_results DROP CONSTRAINT po_line_check_results_organization_id_snapshot_analysis_id__key;
ALTER TABLE app.po_line_check_results ADD CONSTRAINT pdf_shared_scope UNIQUE(organization_id,snapshot_analysis_id,po_line_key,check_type,extraction_scope);

-- Independent exact decimal and correction projection, never a revision rewrite.
CREATE FUNCTION app.pdf_field(p_name text,p_raw text,p_formatted boolean,p_uncertain boolean DEFAULT false) RETURNS jsonb LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog,app AS $$
DECLARE t text:=p_raw; n numeric; scale integer; capacity integer; v jsonb; state text:='present';
BEGIN
 IF t IS NULL OR t='' THEN RETURN jsonb_build_object('value',NULL,'status',CASE WHEN p_uncertain THEN 'uncertain' ELSE 'missing' END); END IF;
 IF p_name IN ('quantity','unit_price','tax','shipping','discount','invoice_total','line_amount') THEN
  IF p_formatted AND t~'^\$?-?(0|[1-9][0-9]*|[1-9][0-9]{0,2}(,[0-9]{3})+)(\.[0-9]+)?$' THEN t:=replace(replace(t,'$',''),',',''); END IF;
  IF t!~'^-?(0|[1-9][0-9]*)(\.[0-9]+)?$' THEN RETURN jsonb_build_object('value',NULL,'status','malformed'); END IF;
  scale:=CASE p_name WHEN 'quantity' THEN 3 WHEN 'unit_price' THEN 4 ELSE 2 END;
  capacity:=CASE WHEN p_name IN ('quantity','unit_price') THEN 12 ELSE 16 END;
  n:=t::numeric;
  IF length(rtrim(split_part(t,'.',2),'0'))>scale THEN RETURN jsonb_build_object('value',NULL,'status','excess_precision'); END IF;
  IF abs(n)>=power(10::numeric,capacity) THEN RETURN jsonb_build_object('value',NULL,'status','out_of_range'); END IF;
  IF n<0 OR (p_name IN ('quantity','unit_price') AND n=0) THEN state:='unsupported'; END IF;
  v:=to_jsonb(trim_scale(n)::text);
 ELSIF p_name IN ('line_number','po_line_number') THEN
  IF t!~'^[1-9][0-9]*$' THEN RETURN jsonb_build_object('value',NULL,'status','malformed'); END IF;
  IF length(t)>10 OR t::numeric>2147483647 THEN RETURN jsonb_build_object('value',NULL,'status','out_of_range'); END IF;
  v:=to_jsonb(t::integer);
 ELSIF p_name='invoice_date' THEN
  IF t!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$' OR to_char(t::date,'YYYY-MM-DD')<>t THEN RETURN jsonb_build_object('value',NULL,'status','malformed'); END IF;
  v:=to_jsonb(t);
 ELSIF p_name IN ('supplier_name','remit_to_address') THEN
  IF length(t)>4096 THEN RETURN jsonb_build_object('value',NULL,'status','out_of_range'); END IF;
  v:=to_jsonb(t);
 ELSIF p_name='currency' THEN
  v:=to_jsonb(t); IF t<>'USD' THEN state:='unsupported'; END IF;
 ELSIF p_name='unit' THEN
  v:=to_jsonb(t); IF t NOT IN ('EA','BOX') THEN state:='unsupported'; END IF;
 ELSE
  IF length(t)>256 OR t!~'^[A-Za-z0-9_./-]+$' THEN RETURN jsonb_build_object('value',NULL,'status','malformed'); END IF;
  v:=to_jsonb(t);
 END IF;
 IF p_uncertain THEN RETURN jsonb_build_object('value',NULL,'status','uncertain'); END IF;
 RETURN jsonb_build_object('value',v,'status',state);
EXCEPTION WHEN invalid_text_representation OR datetime_field_overflow OR numeric_value_out_of_range THEN RETURN jsonb_build_object('value',NULL,'status','malformed');
END $$;

CREATE FUNCTION app.pdf_effective_input(p_output jsonb,p_envelope jsonb,p_case text) RETURNS jsonb LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog,app AS $$
DECLARE member jsonb; doc jsonb; rec jsonb; field jsonb; path text; name text; ln jsonb; binding jsonb; row_data jsonb; ordinal integer; idx integer; op jsonb; cmd jsonb; replacement jsonb; projection jsonb; target text;
BEGIN
 SELECT value INTO member FROM jsonb_array_elements(p_envelope->'context'->'registry') WHERE value->>'case_id'=p_case;
 SELECT value INTO doc FROM jsonb_array_elements(p_envelope->'documents') WHERE value->>'profile'='pdf' AND value->'source_records'->0->>'id'=member->>'source_record_id';
 IF doc IS NULL THEN RETURN member; END IF;
 SELECT value INTO rec FROM jsonb_array_elements(p_output->'extractions') WHERE value->>'document_id'=doc->>'document_id';
 FOR path IN SELECT jsonb_array_elements_text(doc->'preparation'->'field_paths') LOOP
  name:=split_part(path,'.',CASE WHEN path LIKE 'header.%' THEN 2 ELSE 3 END);
  SELECT value INTO field FROM jsonb_array_elements(rec->'fields') WHERE value->>'field_path'=path;
  IF path LIKE 'header.%' THEN target:=name; idx:=NULL;
  ELSE
   ordinal:=split_part(path,'.',2)::integer;
   SELECT value INTO row_data FROM jsonb_array_elements(doc->'source_rows') WHERE (value->>'technical_ordinal')::integer=ordinal;
   SELECT value INTO binding FROM jsonb_array_elements(p_envelope->'line_sources') WHERE value->>'case_id'=p_case AND value->>'source_row_id'=row_data->>'id';
   SELECT value,position::integer-1 INTO ln,idx FROM jsonb_array_elements(member->'lines') WITH ORDINALITY x(value,position) WHERE value->>'line_id'=binding->>'line_id';
   IF idx IS NULL THEN RAISE EXCEPTION 'missing PDF line binding'; END IF;
   target:='lines['||(ln->>'line_id')||'].'||name;
  END IF;
  replacement:=NULL;
  FOR cmd IN SELECT value FROM jsonb_array_elements(p_envelope->'corrections') WHERE value->>'case_id'=p_case LOOP
   FOR op IN SELECT value FROM jsonb_array_elements(cmd->'operations') WHERE value->>'target'=target LOOP replacement:=op; END LOOP;
  END LOOP;
  projection:=app.pdf_field(name,CASE WHEN replacement IS NOT NULL THEN replacement->>'replacement_raw' ELSE field->>'raw' END,replacement IS NULL,CASE WHEN replacement IS NULL THEN coalesce((field->>'uncertain')::boolean,false) ELSE false END);
  IF idx IS NULL THEN
   member:=jsonb_set(member,ARRAY['header',name],projection->'value');
   member:=jsonb_set(member,ARRAY['header','classifications'],coalesce(member->'header'->'classifications','{}')||jsonb_build_object(name,projection->'status'));
  ELSE
   member:=jsonb_set(member,ARRAY['lines',idx::text,name],projection->'value');
   member:=jsonb_set(member,ARRAY['lines',idx::text,'classifications'],coalesce(member->'lines'->idx->'classifications','{}')||jsonb_build_object(name,projection->'status'));
  END IF;
 END LOOP;
 RETURN member;
END $$;
