"""Guarded owner invitation creation and bounded private inspection."""

from src import upload_requests as service
from src.apis.accounts import single
from src.apis.intake import ERRORS, bounded_json, response
from src.authorization import AccessDenied, OwnerRouter

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}/upload-requests",
    tags=["Owner upload requests"],
)


def prepare(request, c, p):
    service.require_owner(p)


async def transfer(request, run, _):
    try:
        if single(request, "content-type") != "application/json":
            raise AccessDenied(415, "unsupported_media_type")
        data = await bounded_json(request, service.Command)
        return response(
            await run(
                lambda c, p: service.create(c, p, data, request.state.correlation_id)
            ),
            201,
        )
    except TimeoutError:
        raise AccessDenied(408, "transfer_timeout") from None


router.streaming(
    "",
    prepare=prepare,
    transfer=transfer,
    responses={201: {"model": service.Created}, **ERRORS},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": service.Command.model_json_schema()}
            },
        }
    },
)


@router.operation(
    "",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    responses={200: {"model": service.Page}, **ERRORS},
    openapi_extra={
        "parameters": [
            {
                "name": "limit",
                "in": "query",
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
                "schema": {"type": "string", "maxLength": 4096},
            },
            {
                "name": "batch_id",
                "in": "query",
                "schema": {"type": "string", "format": "uuid"},
            },
        ]
    },
)
def upload_request_list(request, c, p):
    return service.collect(c, p, request)


@router.operation(
    "/{request_id}",
    permission="read",
    methods=["GET"],
    responses={200: {"model": service.Invitation}, **ERRORS},
)
def upload_request_detail(request, c, p):
    return service.inspect(c, p, request.path_params["request_id"])
