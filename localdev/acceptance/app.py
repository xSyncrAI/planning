"""Acceptance-only composition; never imported by the production application."""

import os
from pathlib import Path

from sqlalchemy import text
from src.apis import create_app
from src.authorization import AccessDenied, OwnerRouter


def factory():
    app = create_app()
    router = OwnerRouter()

    @router.operation(
        "/api/acceptance/{organization_id}/records/{id}",
        permission="read",
        methods=["GET"],
    )
    def read(request, connection, principal):
        value = connection.scalar(
            text(
                "SELECT name FROM app.batches WHERE organization_id=:org AND "
                "id=CAST(:id AS uuid)"
            ),
            dict(org=principal.organization_id, id=request.path_params["id"]),
        )
        if value is None:
            raise AccessDenied(404, "not_found")
        with Path(os.environ["XS_ACCEPTANCE_EFFECTS"]).open("a") as effects:
            effects.write("open\n")
        return dict(name=value)

    @router.operation(
        "/api/acceptance/{organization_id}/records/{id}",
        permission="write",
        methods=["POST"],
    )
    def write(request, connection, principal):
        result = connection.execute(
            text(
                "UPDATE app.batches SET name='Acceptance updated' WHERE "
                "organization_id=:org AND id=CAST(:id AS uuid)"
            ),
            dict(org=principal.organization_id, id=request.path_params["id"]),
        )
        if not result.rowcount:
            raise AccessDenied(404, "not_found")
        with Path(os.environ["XS_ACCEPTANCE_EFFECTS"]).open("a") as effects:
            effects.write("write\n")
        return dict(status="updated")

    app.include_router(router)
    return app
