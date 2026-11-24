"""Organization-scoped intake operations. All calls use an authorized connection."""

import hashlib
from uuid import UUID, uuid4

from sqlalchemy import text

from src.authorization import AccessDenied
from src.intake_storage import canonical


def batch_id(value):
    try:
        return UUID(str(value))
    except ValueError:
        raise AccessDenied(404, "not_found") from None


def batch(c, p, bid, *, lock=True):
    row = (
        c.execute(
            text(
                "SELECT id,organization_id,name,state FROM app.batches WHERE "
                "organization_id=:org AND id=:bid" + (" FOR UPDATE" if lock else "")
            ),
            dict(org=p.organization_id, bid=batch_id(bid)),
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AccessDenied(404, "not_found")
    return dict(row)


def create(c, p, name):
    bid = uuid4()
    c.execute(
        text(
            "INSERT INTO app.batches(id,organization_id,name,created_by) "
            "VALUES(:id,:org,:name,:uid)"
        ),
        dict(id=bid, org=p.organization_id, name=name, uid=p.user_id),
    )
    c.execute(
        text("SELECT app.attest_owner_origin(:org,:bid,NULL)"),
        dict(org=p.organization_id, bid=bid),
    )
    return dict(id=bid, organization_id=p.organization_id, name=name, state="staging")


def inspect(c, p, bid):
    result = batch(c, p, bid, lock=False)
    result["finalization"] = finalization_receipt(c, p, bid)
    result["intakes"] = []
    operations = c.execute(
        text(
            "SELECT id,state,occurrence_id,failure_code FROM "
            "app.intake_operations WHERE organization_id=:org AND "
            "batch_id=:bid ORDER BY created_at,id"
        ),
        dict(org=p.organization_id, bid=batch_id(bid)),
    ).mappings()
    for op in operations:
        entry = dict(op)
        entry["attempts"] = [
            dict(r)
            for r in c.execute(
                text(
                    "SELECT id,kind,state,failure_code,cleanup_state,deadline FROM "
                    "app.intake_attempts WHERE organization_id=:org AND "
                    "operation_id=:op ORDER BY created_at,id"
                ),
                dict(org=p.organization_id, op=op["id"]),
            ).mappings()
        ]
        entry["documents"] = [
            dict(r)
            for r in c.execute(
                text(
                    "SELECT id,submitted_ordinal AS "
                    "ordinal,filename,media_type,content_hash,byte_count,state,failure_code"
                    " FROM app.documents WHERE organization_id=:org AND "
                    "occurrence_id=:occ ORDER BY submitted_ordinal"
                ),
                dict(org=p.organization_id, occ=op["occurrence_id"]),
            ).mappings()
        ]
        for document in entry["documents"]:
            validation = (
                c.execute(
                    text(
                        "SELECT state,reason,detected_profile,policy_version "
                        "FROM app.document_validations WHERE organization_id=:org "
                        "AND document_id=:doc"
                    ),
                    dict(org=p.organization_id, doc=document["id"]),
                )
                .mappings()
                .first()
            )
            document["validation"] = (
                dict(validation)
                if validation
                else (
                    dict(
                        state="pending",
                        reason=None,
                        detected_profile=None,
                        policy_version=None,
                    )
                    if document["state"] == "staged"
                    else None
                )
            )
            normalization = (
                c.execute(
                    text(
                        "SELECT state,adapter_version,schema_version,reason,"
                        "record_count,finding_count FROM app.document_normalizations "
                        "WHERE organization_id=:org AND document_id=:doc AND "
                        "adapter_version='structured-v1'"
                    ),
                    dict(org=p.organization_id, doc=document["id"]),
                )
                .mappings()
                .first()
            )
            document["normalization"] = dict(normalization) if normalization else None
            document["preparation"] = None
            if (
                document["validation"]
                and document["validation"].get("detected_profile") == "pdf"
            ):
                preparation = (
                    c.execute(
                        text(
                            "SELECT w.state,w.reason,p.parser_version,"
                            "(p.payload->>'line_count')::integer AS line_count "
                            "FROM app.pdf_preparation_work w LEFT JOIN "
                            "app.pdf_preparations p ON "
                            "p.organization_id=w.organization_id "
                            "AND p.id=w.id WHERE w.organization_id=:org "
                            "AND w.document_id=:doc"
                        ),
                        dict(org=p.organization_id, doc=document["id"]),
                    )
                    .mappings()
                    .first()
                )
                document["preparation"] = dict(preparation) if preparation else None
        result["intakes"].append(entry)
    return result


def expire(c, p):
    # Terminalize timed-out operations before reservation/inspection or cleanup.
    c.execute(
        text(
            "UPDATE app.intake_operations o SET "
            "state='failed',failure_code='transfer_expired' WHERE "
            "o.organization_id=:org AND o.state='receiving' AND EXISTS (SELECT"
            " 1 FROM app.intake_attempts a WHERE a.operation_id=o.id AND "
            "a.deadline<=clock_timestamp())"
        ),
        dict(org=p.organization_id),
    )
    c.execute(
        text(
            "UPDATE app.intake_attempts SET "
            "state='failed',failure_code='transfer_expired' WHERE "
            "organization_id=:org AND state='receiving' AND "
            "deadline<=clock_timestamp()"
        ),
        dict(org=p.organization_id),
    )


def reserve(c, p, bid, key):
    current = batch(c, p, bid)  # Serializes reservation with finalization.
    expire(c, p)
    args = dict(
        org=p.organization_id,
        bid=batch_id(bid),
        scope="owner-batch:" + str(batch_id(bid)),
        key=key,
    )
    op = (
        c.execute(
            text(
                "SELECT * FROM app.intake_operations WHERE organization_id=:org "
                "AND intake_scope=:scope AND idempotency_key=:key FOR UPDATE"
            ),
            args,
        )
        .mappings()
        .first()
    )
    if op is None:
        if current["state"] != "staging":
            return dict(error="batch_closed")
        # Do not invent ordering/equality for pre-022 records.
        if c.scalar(
            text(
                "SELECT count(*) FROM app.ingestion_occurrences WHERE "
                "organization_id=:org AND intake_scope=:scope AND "
                "idempotency_key=:key"
            ),
            args,
        ):
            return dict(error="intake_failed")
        oid = uuid4()
        c.execute(
            text(
                "INSERT INTO "
                "app.intake_operations(id,organization_id,batch_id,intake_scope,idempotency_key,state)"
                " VALUES(:id,:org,:bid,:scope,:key,'receiving')"
            ),
            dict(args, id=oid),
        )
        kind = "initial"
    else:
        oid = op["id"]
        if op["state"] == "failed":
            return dict(error="intake_failed")
        if c.scalar(
            text(
                "SELECT count(*) FROM app.intake_attempts WHERE operation_id=:id "
                "AND state='receiving'"
            ),
            dict(id=oid),
        ):
            return dict(error="intake_in_progress")
        kind = "replay"
    aid = uuid4()
    deadline = c.scalar(
        text(
            "INSERT INTO "
            "app.intake_attempts(id,organization_id,operation_id,kind,state) "
            "VALUES(:id,:org,:op,:kind,'receiving') RETURNING deadline"
        ),
        dict(id=aid, org=p.organization_id, op=oid, kind=kind),
    )
    return dict(
        id=aid, operation_id=oid, kind=kind, deadline=deadline, batch_id=batch_id(bid)
    )


def fail(c, p, attempt, code):
    c.execute(
        text(
            "UPDATE app.intake_attempts SET state='failed',failure_code=:code "
            "WHERE organization_id=:org AND id=:id AND state='receiving'"
        ),
        dict(org=p.organization_id, id=attempt["id"], code=code),
    )
    c.execute(
        text(
            "UPDATE app.intake_operations SET "
            "state='failed',failure_code=:code WHERE organization_id=:org AND "
            "id=:op AND state='receiving'"
        ),
        dict(org=p.organization_id, op=attempt["operation_id"], code=code),
    )


def admit(c, p, attempt, files, correlation):
    current = batch(c, p, attempt["batch_id"])
    if attempt["kind"] != "replay" and current["state"] != "staging":
        raise AccessDenied(409, "batch_closed")
    op = (
        c.execute(
            text(
                "SELECT * FROM app.intake_operations WHERE organization_id=:org "
                "AND id=:id FOR UPDATE"
            ),
            dict(org=p.organization_id, id=attempt["operation_id"]),
        )
        .mappings()
        .one()
    )
    live = c.scalar(
        text(
            "SELECT state='receiving' AND deadline>clock_timestamp() FROM "
            "app.intake_attempts WHERE organization_id=:org AND id=:id FOR "
            "UPDATE"
        ),
        dict(org=p.organization_id, id=attempt["id"]),
    )
    if not live:
        raise AccessDenied(409, "intake_failed")
    payload = dict(
        version=1,
        batch_id=str(attempt["batch_id"]),
        files=[
            {k: f[k] for k in ("filename", "media_type", "content_hash", "byte_count")}
            for f in files
        ],
    )
    encoded = canonical(payload)
    fingerprint = hashlib.sha256(encoded.encode()).hexdigest()
    if attempt["kind"] == "replay":
        c.execute(
            text(
                "UPDATE app.intake_attempts SET state='complete' WHERE id=:id AND "
                "organization_id=:org"
            ),
            dict(id=attempt["id"], org=p.organization_id),
        )
        if op["payload"] != payload or op["payload_fingerprint"] != fingerprint:
            return dict(error="idempotency_conflict")
        ids = c.scalars(
            text(
                "SELECT id FROM app.documents WHERE organization_id=:org AND "
                "occurrence_id=:occ ORDER BY submitted_ordinal"
            ),
            dict(org=p.organization_id, occ=op["occurrence_id"]),
        ).all()
        return dict(occurrence_id=op["occurrence_id"], document_ids=ids)
    if op["state"] != "receiving":
        raise AccessDenied(409, "intake_failed")
    occ = uuid4()
    c.execute(
        text(
            "INSERT INTO "
            "app.ingestion_occurrences(id,organization_id,batch_id,intake_scope,idempotency_key,payload_fingerprint)"
            " VALUES(:id,:org,:bid,:scope,:key,:hash)"
        ),
        dict(
            id=occ,
            org=p.organization_id,
            bid=op["batch_id"],
            scope=op["intake_scope"],
            key=op["idempotency_key"],
            hash=fingerprint,
        ),
    )
    ids = []
    for ordinal, f in enumerate(files):
        did = UUID(f["id"])
        ids.append(did)
        c.execute(
            text(
                "INSERT INTO "
                "app.documents(id,organization_id,occurrence_id,storage_key,filename,content_hash,byte_count,media_type,state,submitted_ordinal)"
                " "
                "VALUES(:id,:org,:occ,:storage,:filename,:content_hash,:byte_count,:media_type,'staged',:ordinal)"
            ),
            dict(
                f,
                id=did,
                org=p.organization_id,
                occ=occ,
                storage=f"owner-intake/v1/{attempt['id']}/{did}",
                ordinal=ordinal,
            ),
        )
    c.execute(
        text(
            "UPDATE app.intake_operations SET "
            "state='admitted',occurrence_id=:occ,payload=CAST(:payload AS "
            "jsonb),payload_fingerprint=:hash,fingerprint_version=1 WHERE "
            "id=:id AND organization_id=:org"
        ),
        dict(
            occ=occ,
            payload=encoded,
            hash=fingerprint,
            id=op["id"],
            org=p.organization_id,
        ),
    )
    c.execute(
        text(
            "UPDATE app.intake_attempts SET "
            "state='admitted',cleanup_state='retained' WHERE id=:id AND "
            "organization_id=:org"
        ),
        dict(id=attempt["id"], org=p.organization_id),
    )
    c.execute(
        text(
            "INSERT INTO "
            "app.audit_events(id,organization_id,actor_kind,user_id,event_type,correlation_id,metadata)"
            " VALUES(:id,:org,'owner',:uid,'intake_admitted',:corr,CAST(:meta "
            "AS jsonb))"
        ),
        dict(
            id=uuid4(),
            org=p.organization_id,
            uid=p.user_id,
            corr=UUID(str(correlation)),
            meta=canonical(dict(occurrence_id=str(occ), file_count=len(files))),
        ),
    )
    c.execute(
        text("SELECT app.attest_owner_origin(:org,:bid,:occ)"),
        dict(org=p.organization_id, bid=op["batch_id"], occ=occ),
    )
    return dict(occurrence_id=occ, document_ids=ids)


def finalization_receipt(c, p, bid):
    row = (
        c.execute(
            text(
                "SELECT id,batch_id,user_id,created_at,payload FROM "
                "app.batch_finalizations WHERE organization_id=:org AND batch_id=:bid"
            ),
            dict(org=p.organization_id, bid=batch_id(bid)),
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    return dict(
        id=row["id"],
        batch_id=row["batch_id"],
        user_id=row["user_id"],
        created_at=row["created_at"],
        state="ready",
        **row["payload"],
    )


def finalize(c, p, bid, key, included, excluded, correlation):
    batch(c, p, bid)
    result = c.scalar(
        text(
            "SELECT app.finalize_owner_batch(:org,:bid,:key,"
            "CAST(:included AS uuid[]),CAST(:excluded AS uuid[]),:correlation)"
        ),
        dict(
            org=p.organization_id,
            bid=batch_id(bid),
            key=key,
            included=included,
            excluded=excluded,
            correlation=UUID(str(correlation)),
        ),
    )
    if "error" in result:
        code = result["error"]
        raise AccessDenied(
            404 if code == "not_found" else 422 if code == "invalid_intake" else 409,
            code,
        )
    return result
