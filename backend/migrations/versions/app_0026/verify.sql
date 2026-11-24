CREATE FUNCTION app.pdf_records_valid(p_output jsonb,p_envelope jsonb) RETURNS boolean LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,app AS $$
DECLARE doc jsonb; rec jsonb; cfg jsonb:=p_envelope->'request'->'configuration'->'extraction'; expected text; field jsonb; span jsonb; texts text; spans jsonb; paths text[]; supplied text[]; p app.pdf_preparations; call jsonb; number integer;
BEGIN
 IF jsonb_typeof(p_output->'extractions') IS DISTINCT FROM 'array' OR jsonb_array_length(p_output->'extractions') NOT BETWEEN 1 AND 3 OR (SELECT count(*)<>count(DISTINCT value->>'document_id') FROM jsonb_array_elements(p_output->'extractions')) OR jsonb_array_length(p_output->'extractions')<>(SELECT count(*) FROM jsonb_array_elements(p_envelope->'documents') d WHERE d->>'profile'='pdf') THEN RETURN false; END IF;
 expected:=app.analysis_fingerprint(jsonb_build_object('mode',cfg->'mode','model',cfg->'model','prompt_version',cfg->'prompt_version','parser_version',cfg->'parser_version','schema_version',cfg->'schema_version','input_tokens',cfg->'limits'->'input_tokens','output_tokens',cfg->'limits'->'output_tokens'))::text;
 FOR doc IN SELECT value FROM jsonb_array_elements(p_envelope->'documents') WHERE value->>'profile'='pdf' LOOP
  SELECT * INTO p FROM app.pdf_preparations WHERE organization_id=(p_envelope->'request'->>'organization_id')::uuid AND document_id=(doc->>'document_id')::uuid;
  IF p.id IS NULL OR doc->'preparation' IS DISTINCT FROM p.payload OR doc->>'normalization_id' IS DISTINCT FROM p.id::text OR doc->>'preparation_fingerprint' IS DISTINCT FROM p.preparation_fingerprint::text OR doc->'source_records'->0->>'id' IS DISTINCT FROM p.source_record_id::text OR doc->>'content_hash' IS DISTINCT FROM p.content_hash::text OR encode(sha256(decode(doc->>'content','base64')),'hex') IS DISTINCT FROM p.content_hash::text THEN RETURN false; END IF;
  IF jsonb_array_length(doc->'source_rows')<>(p.payload->>'line_count')::integer OR EXISTS(SELECT 1 FROM jsonb_array_elements(doc->'source_rows') row_data LEFT JOIN app.pdf_preparation_lines l ON l.organization_id=p.organization_id AND l.preparation_id=p.id AND l.source_row_id=(row_data->>'id')::uuid WHERE l.source_row_id IS NULL OR row_data->>'source_record_id' IS DISTINCT FROM p.source_record_id::text OR (row_data->>'technical_ordinal')::integer IS DISTINCT FROM l.technical_ordinal) THEN RETURN false; END IF;
  IF EXISTS(SELECT 1 FROM app.pdf_preparation_lines l WHERE l.organization_id=p.organization_id AND l.preparation_id=p.id AND (SELECT count(*) FROM jsonb_array_elements(p_envelope->'line_sources') binding JOIN app.case_lines cl ON cl.organization_id=p.organization_id AND cl.id=(binding->>'line_id')::uuid AND cl.case_id=(binding->>'case_id')::uuid AND cl.source_row_id=l.source_row_id JOIN app.cases c ON c.organization_id=cl.organization_id AND c.id=cl.case_id AND c.source_record_id=p.source_record_id WHERE binding->>'source_row_id'=l.source_row_id::text)<>1) THEN RETURN false; END IF;
  SELECT value INTO rec FROM jsonb_array_elements(p_output->'extractions') WHERE value->>'document_id'=doc->>'document_id';
  IF rec IS NULL OR rec->>'organization_id' IS DISTINCT FROM p_envelope->'request'->>'organization_id' OR rec->>'occurrence_id' IS DISTINCT FROM doc->>'occurrence_id' OR rec->>'content_hash' IS DISTINCT FROM doc->>'content_hash' OR rec->>'preparation_fingerprint' IS DISTINCT FROM doc->>'preparation_fingerprint' OR rec->>'configuration_fingerprint' IS DISTINCT FROM expected OR rec->>'schema_version' IS DISTINCT FROM 'durable-extraction-v1' OR NOT coalesce(rec->>'state' IN ('completed','transient_failed','permanent_failed','indeterminate'),false) THEN RETURN false; END IF;
  PERFORM (rec->>'id')::uuid,(rec->>'generation')::uuid;
  IF (rec->>'state'='completed') IS DISTINCT FROM (rec->'failure_code'='null'::jsonb) OR jsonb_typeof(rec->'fields') IS DISTINCT FROM 'array' OR jsonb_typeof(rec->'calls') IS DISTINCT FROM 'array' OR jsonb_array_length(rec->'calls') NOT BETWEEN 1 AND 2 THEN RETURN false; END IF;
  number:=0;
  FOR call IN SELECT value FROM jsonb_array_elements(rec->'calls') LOOP
   number:=number+1;
   IF call->>'ordinal' IS DISTINCT FROM number::text OR call->>'requested_model' IS DISTINCT FROM cfg->>'model' OR NOT coalesce(call->>'outcome' IN ('completed','connection','timeout','rate_limit','server','invalid_response','indeterminate','cancelled'),false) OR (call->>'reserved_usd')::numeric<=0 OR (call->>'returned_model' IS NOT NULL AND call->>'returned_model' IS DISTINCT FROM cfg->>'model' AND NOT (cfg->>'model'='gpt-4.1-mini' AND call->>'returned_model'='gpt-4.1-mini-2025-04-14')) THEN RETURN false; END IF;
   IF (call->>'input_tokens' IS NULL) IS DISTINCT FROM (call->>'output_tokens' IS NULL) OR (call->>'input_tokens' IS NOT NULL AND (jsonb_typeof(call->'input_tokens')<>'number' OR jsonb_typeof(call->'output_tokens')<>'number' OR call->>'input_tokens'!~'^[0-9]+$' OR call->>'output_tokens'!~'^[0-9]+$' OR (call->>'input_tokens')::integer>(cfg->'limits'->>'input_tokens')::integer OR (call->>'output_tokens')::integer>(cfg->'limits'->>'output_tokens')::integer)) THEN RETURN false; END IF;
  END LOOP;
  IF rec->>'state'='completed' THEN
   IF call->>'outcome' IS DISTINCT FROM 'completed' OR call->>'returned_model' IS NULL THEN RETURN false; END IF;
   SELECT array_agg(value ORDER BY value) INTO paths FROM jsonb_array_elements_text(doc->'preparation'->'field_paths');
   SELECT array_agg(value->>'field_path' ORDER BY value->>'field_path') INTO supplied FROM jsonb_array_elements(rec->'fields');
   IF supplied IS DISTINCT FROM paths THEN RETURN false; END IF;
   FOR field IN SELECT value FROM jsonb_array_elements(rec->'fields') LOOP
    IF jsonb_typeof(field->'uncertain') IS DISTINCT FROM 'boolean' OR jsonb_typeof(field->'spans') IS DISTINCT FROM 'array' THEN RETURN false; END IF;
    IF field->>'raw' IS NULL THEN
     IF field->'spans'<>'[]'::jsonb THEN RETURN false; END IF;
    ELSE
     SELECT string_agg(value->>'text',' ' ORDER BY position),jsonb_agg(jsonb_build_object('region',value->'region','start',0,'end',length(value->>'text')) ORDER BY position) INTO texts,spans FROM jsonb_array_elements(doc->'preparation'->'regions') WITH ORDINALITY x(value,position) WHERE value->>'field_path'=field->>'field_path';
     IF field->>'raw' IS DISTINCT FROM texts OR field->'spans' IS DISTINCT FROM spans THEN RETURN false; END IF;
    END IF;
   END LOOP;
  ELSIF rec->'fields'<>'[]'::jsonb THEN RETURN false;
  END IF;
 END LOOP;
 RETURN true;
EXCEPTION WHEN invalid_text_representation OR numeric_value_out_of_range THEN RETURN false;
END $$;

-- Conservative independent clearance from actual projected inputs and references.
-- An unbounded sibling or conflicting reference cannot be made safe by a flag.
CREATE FUNCTION app.pdf_clearance_guard(p_output jsonb,p_envelope jsonb,p_case text) RETURNS boolean LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog,app AS $$
DECLARE effective jsonb; target jsonb; member jsonb; original jsonb; ln jsonb; peer jsonb; ref jsonb; po jsonb; doc jsonb; rec jsonb; name text; total numeric:=0; demand numeric; received numeric; quantity numeric; price numeric; amount numeric; duplicate_count integer; refs jsonb:='[]'; parent jsonb;
BEGIN
 FOR ref IN SELECT value FROM jsonb_array_elements(p_envelope->'context'->'reference_records') LOOP
  IF ref ? 'ordered_quantity' THEN
   SELECT value INTO parent FROM jsonb_array_elements(p_envelope->'context'->'reference_records') WHERE value->>'id'=ref->>'po_version_id' AND value ? 'po_date';
   IF parent IS NOT NULL THEN
    FOREACH name IN ARRAY ARRAY['po_number','supplier_id','currency'] LOOP
     IF ref ? name AND ref->name IS DISTINCT FROM parent->name THEN RETURN false; END IF;
    END LOOP;
    ref:=ref||jsonb_build_object('po_number',parent->'po_number','supplier_id',parent->'supplier_id','currency',parent->'currency');
   END IF;
  END IF;
  refs:=refs||jsonb_build_array(ref);
 END LOOP;
 effective:=(SELECT jsonb_agg(app.pdf_effective_input(p_output,p_envelope,value->>'case_id')) FROM jsonb_array_elements(p_envelope->'context'->'registry'));
 SELECT value INTO target FROM jsonb_array_elements(effective) WHERE value->>'case_id'=p_case;
 IF target IS NULL THEN RETURN false; END IF;
 SELECT value INTO doc FROM jsonb_array_elements(p_envelope->'documents') WHERE value->>'profile'='pdf' AND value->'source_records'->0->>'id'=target->>'source_record_id';
 IF doc IS NOT NULL THEN
  SELECT value INTO rec FROM jsonb_array_elements(p_output->'extractions') WHERE value->>'document_id'=doc->>'document_id';
  IF rec->>'state' IS DISTINCT FROM 'completed' THEN RETURN false; END IF;
 END IF;
 FOREACH name IN ARRAY ARRAY['invoice_number','supplier_id','po_number','invoice_date','currency','tax','shipping','discount','invoice_total'] LOOP
  IF target->'header'->>name IS NULL OR coalesce(target->'header'->'classifications'->>name,'') NOT IN ('present','valid') THEN RETURN false; END IF;
 END LOOP;
 IF target->'header'->>'currency'<>'USD' THEN RETURN false; END IF;
 -- Identity evidence and duplicates are independently source-bound.
 IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(refs) r WHERE r ? 'supplier_name' AND r->>'supplier_id'=target->'header'->>'supplier_id') OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(refs) r WHERE r ? 'po_date' AND r->>'supplier_id'=target->'header'->>'supplier_id' AND r->>'po_number'=target->'header'->>'po_number') THEN RETURN false; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(effective) m WHERE m->>'case_id'<>p_case AND m->'header'->>'supplier_id'=target->'header'->>'supplier_id' AND m->'header'->>'invoice_number'=target->'header'->>'invoice_number') THEN RETURN false; END IF;
 IF jsonb_array_length(target->'lines')=0 THEN RETURN false; END IF;
 FOR ln IN SELECT value FROM jsonb_array_elements(target->'lines') LOOP
  FOREACH name IN ARRAY ARRAY['line_number','po_line_number','item_code','quantity','unit','unit_price','line_amount'] LOOP
   IF ln->>name IS NULL OR coalesce(ln->'classifications'->>name,'') NOT IN ('present','valid') THEN RETURN false; END IF;
  END LOOP;
  quantity:=(ln->>'quantity')::numeric; price:=(ln->>'unit_price')::numeric; amount:=(ln->>'line_amount')::numeric;
  IF quantity<=0 OR price<=0 OR round(quantity*price,2)<>amount THEN RETURN false; END IF;
  total:=total+amount;
  SELECT count(DISTINCT jsonb_build_array(r->'supplier_id',r->'currency',r->'item_code',r->'unit',(r->>'unit_price')::numeric,(r->>'ordered_quantity')::numeric)),min(r::text)::jsonb INTO duplicate_count,po FROM jsonb_array_elements(refs) r WHERE r ? 'ordered_quantity' AND r->>'po_number'=target->'header'->>'po_number' AND r->>'supplier_id'=target->'header'->>'supplier_id' AND (r->>'po_line_number')::numeric=(ln->>'po_line_number')::numeric;
  IF duplicate_count<>1 OR po->>'unit_price' IS NULL OR po->>'ordered_quantity' IS NULL OR po->>'item_code' IS DISTINCT FROM ln->>'item_code' OR po->>'unit' IS DISTINCT FROM ln->>'unit' OR po->>'currency' IS DISTINCT FROM 'USD' OR (po->>'unit_price')::numeric<>price OR (po->>'ordered_quantity')::numeric<=0 THEN RETURN false; END IF;
  demand:=0;
  FOR member IN SELECT value FROM jsonb_array_elements(effective) WHERE value->>'rejected_at' IS NULL LOOP
   IF member->'header'->>'supplier_id' IS NULL OR member->'header'->>'po_number' IS NULL OR jsonb_array_length(member->'lines')=0 OR (SELECT count(*)<>count(DISTINCT x->>'line_number') FROM jsonb_array_elements(member->'lines') x) OR (SELECT count(*)<>count(DISTINCT x->>'po_line_number') FROM jsonb_array_elements(member->'lines') x) THEN RETURN false; END IF;
   FOR peer IN SELECT value FROM jsonb_array_elements(member->'lines') LOOP
    IF peer->>'quantity' IS NULL OR peer->>'po_line_number' IS NULL OR peer->>'item_code' IS NULL OR peer->>'unit' IS NULL OR coalesce(peer->'classifications'->>'quantity','') NOT IN ('present','valid') OR coalesce(peer->'classifications'->>'po_line_number','') NOT IN ('present','valid') OR coalesce(peer->'classifications'->>'line_number','') NOT IN ('present','valid') THEN RETURN false; END IF;
    IF member->'header'->>'po_number'=po->>'po_number' AND (peer->>'po_line_number')::numeric=(po->>'po_line_number')::numeric THEN
     IF member->'header'->>'supplier_id' IS DISTINCT FROM po->>'supplier_id' OR peer->>'item_code' IS DISTINCT FROM po->>'item_code' OR peer->>'unit' IS DISTINCT FROM po->>'unit' THEN RETURN false; END IF;
     demand:=demand+(peer->>'quantity')::numeric;
    END IF;
   END LOOP;
  END LOOP;
  received:=0;
  IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_envelope->'context'->'receipts') r WHERE r->>'po_number' IS NULL OR r->>'po_line_number' IS NULL) THEN RETURN false; END IF;
  IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_envelope->'context'->'receipts') r WHERE r->>'po_number'=po->>'po_number' AND (r->>'po_line_number')::numeric=(po->>'po_line_number')::numeric GROUP BY r->'receipt_id',r->'receipt_line_id' HAVING count(DISTINCT jsonb_build_array(r->'supplier_id',r->'item_code',r->'unit',(r->>'received_quantity')::numeric))<>1) THEN RETURN false; END IF;
  FOR ref IN SELECT min(value::text)::jsonb FROM jsonb_array_elements(p_envelope->'context'->'receipts') r(value) WHERE value->>'po_number'=po->>'po_number' AND (value->>'po_line_number')::numeric=(po->>'po_line_number')::numeric GROUP BY value->'receipt_id',value->'receipt_line_id' LOOP
   IF ref->>'received_quantity' IS NULL OR (ref->>'received_quantity')::numeric<=0 OR ref->>'unit' IS DISTINCT FROM po->>'unit' OR ref->>'supplier_id' IS DISTINCT FROM po->>'supplier_id' OR ref->>'item_code' IS DISTINCT FROM po->>'item_code' THEN RETURN false; END IF;
   received:=received+(ref->>'received_quantity')::numeric;
  END LOOP;
  IF demand>(po->>'ordered_quantity')::numeric OR demand>received THEN RETURN false; END IF;
 END LOOP;
 RETURN total+(target->'header'->>'tax')::numeric+(target->'header'->>'shipping')::numeric-(target->'header'->>'discount')::numeric=(target->'header'->>'invoice_total')::numeric;
EXCEPTION WHEN invalid_text_representation OR numeric_value_out_of_range THEN RETURN false;
END $$;
