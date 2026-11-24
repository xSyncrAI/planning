DROP FUNCTION workflow.pdf_complete(uuid,uuid,bigint,uuid,jsonb);
DROP FUNCTION workflow.pdf_record(uuid,uuid,bigint,uuid,integer,jsonb,jsonb);
DROP FUNCTION workflow.pdf_reserve(uuid,uuid,bigint,uuid,integer,numeric);
DROP FUNCTION workflow.pdf_claim(uuid,uuid,bigint,uuid,text);
DROP FUNCTION workflow.pdf_profile(jsonb);
DROP TABLE workflow.pdf_calls,workflow.pdf_extractions,workflow.pdf_documents,workflow.pdf_batches;
