"""Concurrent reference-SQL checks; disposable Docker cluster only, no dependencies.

Usage: python3 docs/architecture/ddl/verify-concurrency.py xsyncrai-005-verify-<suffix>
Committed synthetic fixtures are destroyed with the disposable tmpfs container.
"""
import subprocess
import sys
from uuid import UUID

container = sys.argv[1] if len(sys.argv) == 2 else ''
if not container.startswith('xsyncrai-005-verify-'):
    raise SystemExit('Refusing a container outside the disposable verification prefix')
base = ['docker', 'exec', '-i', container, 'psql', '-U', 'postgres', '-d', 'postgres', '-qAt', '-v', 'ON_ERROR_STOP=1']

def uid(n):
    return str(UUID(int=9000 + n))

def q(n):
    return "'" + uid(n) + "'"

def run(sql):
    return subprocess.run(base, input=sql, text=True, capture_output=True, check=True).stdout.strip()

# One fixed fixture set per empty disposable cluster; repeat by resetting the container.
run(f"""
BEGIN;
INSERT INTO app.users(id,email_display,email_key,display_name,verified_at) VALUES({q(1)},'race@demo.test','race@demo.test','Race',now());
INSERT INTO app.organizations(id,name) VALUES({q(2)},'Race organization');
INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES({q(3)},{q(2)},{q(1)},'owner');
INSERT INTO app.batches(id,organization_id,name,created_by) VALUES({q(4)},{q(2)},'Race batch',{q(1)});
INSERT INTO app.clients(id,organization_id,name,email) VALUES({q(5)},{q(2)},'Client','client@demo.test');
INSERT INTO app.upload_requests(id,organization_id,batch_id,client_id,created_by,destination_email,secret_digest,expires_at,code_generation)
VALUES({q(6)},{q(2)},{q(4)},{q(5)},{q(1)},'client@demo.test',decode(repeat('a',64),'hex'),now()+interval '1 hour',1);
INSERT INTO app.upload_challenges(id,organization_id,request_id,generation,code_verifier,key_version,expires_at)
VALUES({q(7)},{q(2)},{q(6)},1,decode(repeat('b',64),'hex'),'v1',now()+interval '10 minutes');
COMMIT;
""")

def race(first_sql, second_sql, expected_first):
    # Reading the first result confirms A holds its transaction/row lock before B starts.
    first = subprocess.Popen(base, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    first.stdin.write('BEGIN;\n' + first_sql + ';\nSELECT pg_sleep(0.5);\nCOMMIT;\n')
    first.stdin.close()
    observed = first.stdout.readline().strip()
    if observed != expected_first:
        raise AssertionError((observed, first.stderr.read()))
    second = run('BEGIN;\n' + second_sql + ';\nCOMMIT;\n')
    first.wait(timeout=20)
    if first.returncode:
        raise AssertionError(first.stderr.read())
    return second

def consume(session):
    return f"SET LOCAL ROLE xs_auth; SELECT app.consume_code({q(2)},{q(6)},1,decode(repeat('b',64),'hex'),{q(session)},decode(repeat('{session % 10}',64),'hex'))"

assert race(consume(8), consume(9), 't') == 'f'
assert run(f'SELECT count(*) FROM app.upload_sessions WHERE request_id={q(6)}') == '1'
print('PASS: concurrent code consumption creates exactly one session')

# Resend after the cooldown advances generation without resetting failed attempts.
run(f"UPDATE app.upload_requests SET last_sent_at=now()-interval '61 seconds' WHERE id={q(6)}")
run(f"SET ROLE xs_auth; SELECT app.resend_code({q(2)},{q(6)},decode(repeat('c',64),'hex'),'v2')")
assert run(f'SELECT failed_attempts=1 AND code_generation=2 FROM app.upload_requests WHERE id={q(6)}') == 't'
print('PASS: resend keeps invitation-wide attempts and replaces code generation')

run(f"""
BEGIN;
INSERT INTO app.ingestion_occurrences(id,organization_id,batch_id,intake_scope,idempotency_key,payload_fingerprint,request_id)
VALUES({q(10)},{q(2)},{q(4)},'client','race',repeat('d',64),{q(6)});
INSERT INTO app.documents(id,organization_id,occurrence_id,storage_key,filename,byte_count,state)
VALUES({q(11)},{q(2)},{q(10)},'race/file','safe.csv',100,'validated');
INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version)
VALUES({q(12)},{q(2)},{q(11)},'invoice','RACE-1','v1');
INSERT INTO app.cases(id,organization_id,batch_id,source_record_id,business_pack_id,pack_version)
VALUES({q(13)},{q(2)},{q(4)},{q(12)},'procure_to_pay','v1');
COMMIT;
""")

def finalize():
    return f"SET LOCAL xsyncrai.upload_session_id={q(8)}; SET LOCAL ROLE xs_client; SELECT app.finalize_submission({q(2)},{q(6)},{q(8)},{q(14)},'same-key',repeat('e',64),ARRAY[{q(11)}::uuid])"

assert race(finalize(), finalize(), uid(14)) == uid(14)
assert run(f'SELECT count(*) FROM app.client_submissions WHERE request_id={q(6)}') == '1'
assert run(f"SELECT count(*) FROM app.audit_events WHERE correlation_id={q(14)} AND event_type='submission_finalized'") == '1'
print('PASS: concurrent finalization returns one receipt and writes one audit event')

update = f'UPDATE app.cases SET version=version+1 WHERE id={q(13)} AND version=1 RETURNING version'
assert race(update, update, '2') == ''
assert run(f'SELECT version FROM app.cases WHERE id={q(13)}') == '2'
print('PASS: concurrent expected-version writers have exactly one winner')

# A new request that is revoked after staging cannot be finalized.
run(f"""
INSERT INTO app.upload_requests(id,organization_id,batch_id,client_id,created_by,destination_email,secret_digest,expires_at,revoked_at)
VALUES({q(15)},{q(2)},{q(4)},{q(5)},{q(1)},'client@demo.test',decode(repeat('f',64),'hex'),now()+interval '1 hour',now());
INSERT INTO app.upload_sessions(id,organization_id,request_id,secret_digest,expires_at)
VALUES({q(16)},{q(2)},{q(15)},decode(repeat('a',64),'hex'),now()+interval '30 minutes');
""")
r = subprocess.run(base, input=f"BEGIN; SET LOCAL xsyncrai.upload_session_id={q(16)}; SET LOCAL ROLE xs_client; SELECT app.finalize_submission({q(2)},{q(15)},{q(16)},{q(17)},'revoked',repeat('f',64),ARRAY[{q(11)}::uuid]); COMMIT;", text=True, capture_output=True)
assert r.returncode != 0 and 'request closed' in r.stderr
assert run(f'SELECT count(*) FROM app.client_submissions WHERE request_id={q(15)}') == '0'
print('PASS: revoked invitation cannot finalize staged evidence')
print('Synthetic committed fixtures remain only in the disposable cluster; remove it after catalog/evidence checks.')
