"""Authorized organization/batch aggregate and evaluation-availability routes."""

from starlette.responses import JSONResponse

from src import summary as service
from src.authorization import AccessDenied, OwnerRouter
from src.summary_models import Evaluation, Summary, SummaryErrorEnvelope

router = OwnerRouter(prefix="/api/v1/organizations/{organization_id}", tags=["Summary"])
MAX_RESPONSE_BYTES = 1024 * 1024


def response(model, value):
    encoded = JSONResponse(model.model_validate(value).model_dump(mode="json"))
    if len(encoded.body) > MAX_RESPONSE_BYTES:
        raise AccessDenied(503, "dependency_unavailable")
    return encoded


def register(path, model, callback):
    batch = "{batch_id}" in path
    parameters = [
        dict(
            name=name,
            **{"in": "path"},
            required=True,
            schema=dict(type="string", format="uuid"),
        )
        for name in (["organization_id", "batch_id"] if batch else ["organization_id"])
    ]
    if not batch:
        parameters.append(
            dict(
                name="batch_id",
                **{"in": "query"},
                schema=dict(type="string", format="uuid"),
            )
        )

    def read(request, connection, principal):
        return response(model, callback(request, connection, principal))

    read.__name__ = (
        "batch_evaluation"
        if model is Evaluation
        else "batch_summary"
        if batch
        else "organization_summary"
    )
    router.operation(
        path,
        permission="read",
        methods=["GET"],
        read_snapshot=True,
        response_model=model,
        responses={
            s: {"model": SummaryErrorEnvelope} for s in (401, 403, 404, 422, 503)
        },
        openapi_extra=dict(security=[{"OwnerCookie": []}], parameters=parameters),
    )(read)


register("/summary", Summary, service.summary)
register("/batches/{batch_id}/summary", Summary, service.summary)
register("/batches/{batch_id}/evaluation", Evaluation, service.evaluation)
