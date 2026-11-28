"""Organization-scoped persistent case inspection endpoints."""

from fastapi.encoders import jsonable_encoder
from starlette.responses import JSONResponse

from src import case_inspection as service
from src.apis.intake_provenance import contract
from src.authorization import AccessDenied, OwnerRouter
from src.case_models import (
    CaseCollection,
    CaseErrorEnvelope,
    Check,
    CheckOutcomesPage,
    Citation,
    Detail,
    Event,
    Evidence,
    ExplanationPage,
    Fragment,
    Line,
    MatchingAssistancePage,
    Page,
    Participation,
    PdfExtractionPage,
    ReviewContext,
)

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}/cases", tags=["Cases"]
)
ERRORS = {
    status: {"model": CaseErrorEnvelope} for status in (401, 403, 404, 409, 422, 503)
}
MODELS = dict(
    lines=Line,
    checks=Check,
    evidence=Evidence,
    history=Event,
    participations=Participation,
    citations=Citation,
)


def response(model, value, *, exclude_unset=False):
    data = model.model_validate(value).model_dump(
        mode="json", exclude_unset=exclude_unset
    )
    encoded = JSONResponse(jsonable_encoder(data))
    if len(encoded.body) > 1024 * 1024:
        raise AccessDenied(503, "dependency_unavailable")
    return encoded


def options(model, resource="case_id"):
    extra = contract(resource)
    for param in extra["parameters"]:
        if param["name"] == "limit":
            param["schema"]["default"] = 25
        if param["name"] == "cursor":
            param["schema"]["maxLength"] = 4096
    return dict(
        permission="read",
        methods=["GET"],
        read_snapshot=True,
        response_model=model,
        responses=ERRORS,
        openapi_extra=extra,
    )


list_options = options(CaseCollection, "organization_id")
list_options["openapi_extra"]["parameters"] = [
    p for i, p in enumerate(list_options["openapi_extra"]["parameters"]) if i != 1
]
for name in ("status", "cohort", "type", "supplier_id", "batch_id", "q"):
    schema = {"type": "string"}
    if name == "status":
        schema["enum"] = list(service.Status.__args__)
    elif name == "cohort":
        schema["enum"] = ["review_required"]
        schema["description"] = (
            "Combined review cohort; mutually exclusive with status."
        )
    elif name == "type":
        schema["enum"] = list(service.IssueType.__args__)
    elif name == "batch_id":
        schema["format"] = "uuid"
    else:
        schema["maxLength"] = 200 if name == "q" else 2048
    list_options["openapi_extra"]["parameters"].append(
        dict(name=name, **{"in": "query"}, schema=schema)
    )


@router.operation("", **list_options)
def case_list(request, c, p):
    return response(CaseCollection, service.list_cases(request, c, p))


context_options = options(ReviewContext, "organization_id")
context_options["openapi_extra"]["parameters"] = [
    param
    for param in list_options["openapi_extra"]["parameters"]
    if param["name"] not in ("limit", "cursor")
]


@router.operation("/review-context", **context_options)
def review_context(request, c, p):
    from src.review_projection import read_context

    return response(ReviewContext, read_context(request, c, p))


detail_options = options(Detail)
detail_options["openapi_extra"]["parameters"] = [
    p for p in detail_options["openapi_extra"]["parameters"] if p["in"] == "path"
]


@router.operation("/{case_id}", **detail_options)
def case_detail(request, c, p):
    return response(
        Detail,
        service.detail(
            request, c, p, service.identifier(request.path_params["case_id"])
        ),
    )


@router.operation("/{case_id}/explanation", **options(ExplanationPage))
def case_explanation(request, c, p):
    from src.business_inspection import explanation

    return response(
        ExplanationPage,
        explanation(request, c, p, service.identifier(request.path_params["case_id"])),
    )


def register(kind, model):
    def read(request, c, p):
        row = service.get_case(c, p, service.identifier(request.path_params["case_id"]))
        return response(Page[model], service.collection(request, c, p, row, kind))

    read.__name__ = "case_" + kind
    router.operation("/{case_id}/" + kind, **options(Page[model]))(read)


for kind, model in MODELS.items():
    register(kind, model)


fragment_options = options(Fragment)
fragment_options["openapi_extra"]["parameters"] = [
    p for p in fragment_options["openapi_extra"]["parameters"] if p["in"] == "path"
] + [
    dict(
        name="kind",
        **{"in": "path"},
        required=True,
        schema=dict(
            type="string",
            enum=[
                "revisions",
                "lines",
                "checks",
                "shared",
                "decisions",
                "citations",
                "explanations",
            ],
        ),
    ),
    dict(
        name="value_id",
        **{"in": "path"},
        required=True,
        schema=dict(type="string", format="uuid"),
    ),
    dict(
        name="offset",
        **{"in": "query"},
        schema=dict(type="integer", minimum=0, maximum=2147483647, default=0),
    ),
]


@router.operation("/{case_id}/values/{kind}/{value_id}", **fragment_options)
def case_value(request, c, p):
    row = service.get_case(c, p, service.identifier(request.path_params["case_id"]))
    return response(
        Fragment,
        service.fragment(
            request,
            c,
            p,
            row,
            request.path_params["kind"],
            service.identifier(request.path_params["value_id"]),
        ),
    )


matching_options = options(MatchingAssistancePage)
for parameter in matching_options["openapi_extra"]["parameters"]:
    if parameter["name"] == "limit":
        parameter["schema"]["maximum"] = 25


@router.operation("/{case_id}/matching-assistance", **matching_options)
def matching_assistance(request, c, p):
    from src.matching_inspection import assistance

    return response(
        MatchingAssistancePage,
        assistance(request, c, p, service.identifier(request.path_params["case_id"])),
    )


@router.operation("/{case_id}/extraction", **options(PdfExtractionPage))
def pdf_extraction(request, c, p):
    from src import pdf_inspection

    return response(
        PdfExtractionPage,
        pdf_inspection.read(
            request, c, p, service.identifier(request.path_params["case_id"])
        ),
    )


pdf_fragment_options = options(Fragment)
pdf_fragment_options["openapi_extra"]["parameters"] = [
    x for x in pdf_fragment_options["openapi_extra"]["parameters"] if x["in"] == "path"
] + [
    dict(
        name="field_path",
        **{"in": "path"},
        required=True,
        schema=dict(
            type="string", pattern=r"^(header\.[a-z_]+|lines\.[1-5]\.[a-z_]+)$"
        ),
    ),
    dict(
        name="version",
        **{"in": "query"},
        required=True,
        schema=dict(type="string", pattern=r"^[1-9][0-9]{0,18}$"),
    ),
    dict(
        name="record",
        **{"in": "query"},
        required=True,
        schema=dict(
            anyOf=[
                dict(type="string", format="uuid"),
                dict(type="string", const="pending"),
            ]
        ),
    ),
    dict(
        name="region",
        **{"in": "query"},
        schema=dict(type="string", pattern=r"^r[1-9][0-9]{0,5}$"),
    ),
    dict(
        name="offset",
        **{"in": "query"},
        schema=dict(type="integer", minimum=0, maximum=2147483647, default=0),
    ),
]


@router.operation("/{case_id}/extraction/fields/{field_path}", **pdf_fragment_options)
def pdf_extraction_field(request, c, p):
    from src import pdf_inspection

    return response(
        Fragment,
        pdf_inspection.fragment(
            request,
            c,
            p,
            service.identifier(request.path_params["case_id"]),
            request.path_params["field_path"],
        ),
    )


@router.operation("/{case_id}/check-outcomes", **options(CheckOutcomesPage))
def check_outcomes(request, c, p):
    from src.check_outcomes import read

    return response(
        CheckOutcomesPage,
        read(request, c, p, service.identifier(request.path_params["case_id"])),
    )
