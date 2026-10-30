DROP FUNCTION workflow.enqueue(uuid,uuid,uuid,uuid,jsonb,text,text,text,text);
DROP FUNCTION workflow.finish(uuid,uuid,bigint,jsonb,text);
DROP FUNCTION workflow.renew(uuid,uuid,bigint,jsonb);
DROP FUNCTION workflow.claim(uuid,interval);
DROP TABLE workflow.job_attempts;
DROP TABLE workflow.jobs;
DROP FUNCTION workflow.protect_input();
