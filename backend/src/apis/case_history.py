"""Authorized discovery and immutable run history reads."""

from src import case_history as service
from src.apis.case_corrections import read_options
from src.apis.cases import response
from src.authorization import OwnerRouter
from src.case_inspection import identifier
from src.history_models import (
    HistoryFragment,
    HistoryItem,
    HistoryPage,
    RevisionEntry,
    RunDetail,
    RunEntry,
)

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}/cases", tags=["Case history"]
)


def discover(kind, model):
    @router.operation("/{case_id}/" + kind, **read_options(HistoryPage[model]))
    def read(request, c, p):
        return response(
            HistoryPage[model],
            service.discovery(
                request, c, p, identifier(request.path_params["case_id"]), kind
            ),
        )


for kind, model in (("revisions", RevisionEntry), ("runs", RunEntry)):
    discover(kind, model)


@router.operation(
    "/{case_id}/runs/{request_id}",
    **read_options(RunDetail, "request_id", collection=False),
)
def run_detail(request, c, p):
    value = service.detail(
        request,
        c,
        p,
        identifier(request.path_params["case_id"]),
        identifier(request.path_params["request_id"]),
    )
    return response(RunDetail, value)


def register(kind, path):
    @router.operation(
        "/{case_id}/runs/{request_id}/" + path,
        **read_options(HistoryPage[HistoryItem], "request_id"),
    )
    def read(request, c, p):
        return response(
            HistoryPage[HistoryItem],
            service.collection(
                request,
                c,
                p,
                identifier(request.path_params["case_id"]),
                identifier(request.path_params["request_id"]),
                kind,
            ),
        )


for kind, path in (
    ("inputs", "inputs"),
    ("lines", "inputs/lines"),
    ("evidence", "inputs/evidence"),
    ("checks", "checks"),
    ("explanation", "explanation"),
    ("citations", "citations"),
    ("participations", "participations"),
    ("decisions", "decisions"),
):
    register(kind, path)


fragment_options = read_options(
    HistoryFragment, "request_id", "value_id", collection=False
)
fragment_options["openapi_extra"]["parameters"].extend(
    [
        dict(
            name="kind",
            **{"in": "path"},
            required=True,
            schema=dict(type="string", enum=sorted(service.KINDS)),
        ),
        dict(
            name="cursor",
            **{"in": "query"},
            required=True,
            schema=dict(type="string", maxLength=4096),
        ),
        dict(
            name="offset",
            **{"in": "query"},
            schema=dict(type="integer", minimum=0, maximum=2147483647, default=0),
        ),
    ]
)


@router.operation(
    "/{case_id}/runs/{request_id}/values/{kind}/{value_id}", **fragment_options
)
def run_value(request, c, p):
    return response(
        HistoryFragment,
        service.collection(
            request,
            c,
            p,
            identifier(request.path_params["case_id"]),
            identifier(request.path_params["request_id"]),
            request.path_params["kind"],
            fragment=identifier(request.path_params["value_id"]),
        ),
    )
