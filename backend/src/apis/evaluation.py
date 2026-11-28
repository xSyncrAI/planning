"""Read-only organization publication discovery and detail."""

from src import evaluation
from src.authorization import OwnerRouter
from src.summary_models import SummaryErrorEnvelope

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}", tags=["Evaluation"]
)


def register(path, model, handler):
    parameters = [
        {
            "name": name,
            "in": "path",
            "required": True,
            "schema": {"type": "string", "format": "uuid"},
        }
        for name in (
            ["organization_id", "run_id"] if "{run_id}" in path else ["organization_id"]
        )
    ]
    if "{run_id}" not in path:
        parameters += [
            {
                "name": "limit",
                "in": "query",
                "required": False,
                "schema": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 100,
                    "default": 25,
                },
            },
            {
                "name": "cursor",
                "in": "query",
                "required": False,
                "schema": {"type": "string", "maxLength": 512},
            },
        ]

    @router.operation(
        path,
        permission="read",
        methods=["GET"],
        read_snapshot=True,
        response_model=model,
        openapi_extra={"security": [{"OwnerCookie": []}], "parameters": parameters},
        responses={
            s: {"model": SummaryErrorEnvelope} for s in (401, 403, 404, 422, 503)
        },
    )
    def read(request, connection, principal):
        return handler(request, connection, principal)

    return read


register("/evaluations", evaluation.Runs, evaluation.list_runs)
register("/evaluations/{run_id}", evaluation.Published, evaluation.get_run)
