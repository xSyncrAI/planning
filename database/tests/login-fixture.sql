INSERT INTO app.users(id,email_display,email_key,display_name,verified_at) VALUES ({uid:1},'a@demo.test','a@demo.test','A',now()),
        ({uid:2},'b@demo.test','b@demo.test','B',now());
        INSERT INTO app.organizations(id,name) VALUES({uid:10},'A'),
        ({uid:11},'B');
        INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES({uid:20},{uid:10},{uid:1},'owner'),
        ({uid:21},{uid:11},{uid:2},'owner');
        INSERT INTO app.batches(id,organization_id,name,created_by) VALUES({uid:30},{uid:10},'A',{uid:1}),
        ({uid:31},{uid:11},'B',{uid:2});
        INSERT INTO app.clients(id,organization_id,name,email) VALUES({uid:40},{uid:10},'Client','client@demo.test');
        INSERT INTO app.upload_requests(id,organization_id,batch_id,client_id,created_by,destination_email,secret_digest,expires_at)
        VALUES({uid:50},{uid:10},{uid:30},{uid:40},{uid:1},'client@demo.test',decode(repeat('a',64),'hex'),now()+interval '1 hour'),
        ({uid:51},{uid:10},{uid:30},{uid:40},{uid:1},'client@demo.test',decode(repeat('b',64),'hex'),now()+interval '1 hour');
        INSERT INTO app.upload_sessions(id,organization_id,request_id,secret_digest,expires_at)
        VALUES({uid:60},{uid:10},{uid:50},decode(repeat('c',64),'hex'),now()+interval '30 minutes');
        INSERT INTO app.ingestion_occurrences(id,organization_id,batch_id,intake_scope,idempotency_key,payload_fingerprint,request_id)
        VALUES({uid:70},{uid:10},{uid:30},'client','a',repeat('a',64),{uid:50}),
        ({uid:71},{uid:10},{uid:30},'client','b',repeat('b',64),{uid:51});
        INSERT INTO app.documents(id,organization_id,occurrence_id,storage_key,filename,byte_count,state)
        VALUES({uid:80},{uid:10},{uid:70},'a/doc','a.csv',10,'staged'),
        ({uid:81},{uid:10},{uid:71},'b/doc','b.csv',10,'staged');
