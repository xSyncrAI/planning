"""Service-local correlation transport; no cross-service Python imports."""

import logging
import re
from uuid import uuid4

from fastapi.openapi.utils import get_openapi

CORRELATION_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"


class CorrelationMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        values = [
            v.decode("latin-1")
            for k, v in scope.get("headers", [])
            if k.lower() == b"x-correlation-id"
        ]
        correlation = (
            values[0]
            if len(values) == 1 and re.fullmatch(CORRELATION_PATTERN, values[0])
            else str(uuid4())
        )
        scope.setdefault("state", {})["correlation_id"] = correlation

        async def correlated_send(message):
            if message["type"] == "http.response.start":
                message = dict(message)
                message["headers"] = [
                    (k, v)
                    for k, v in message.get("headers", [])
                    if k.lower() != b"x-correlation-id"
                ] + [(b"x-correlation-id", correlation.encode("ascii"))]
            if message["type"] == "http.response.start":
                logging.getLogger("uvicorn.error").info(
                    "HTTP correlation_id=%s status=%s", correlation, message["status"]
                )
            await send(message)

        await self.app(scope, receive, correlated_send)


def install_http_contracts(app):
    app.add_middleware(CorrelationMiddleware)

    def openapi():
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        from src.contracts.durable import RunSubmission

        request_schema = RunSubmission.model_json_schema(
            ref_template="#/components/schemas/{model}"
        )
        definitions = request_schema.pop("$defs", {})
        schema.setdefault("components", {}).setdefault("schemas", {}).update(
            definitions
        )
        schema["components"]["schemas"]["RunSubmission"] = request_schema
        schema["paths"]["/internal/v1/runs"]["post"]["requestBody"]["content"][
            "application/json"
        ]["schema"] = {"$ref": "#/components/schemas/RunSubmission"}
        from src.contracts.business_transport import Submission
        from src.contracts.business_v2 import BusinessSubmissionV2
        from src.contracts.business_v3 import BusinessSubmissionV3
        from src.contracts.business_v4 import BusinessSubmissionV4

        business_schema = Submission.model_json_schema(
            ref_template="#/components/schemas/{model}"
        )
        schema["components"]["schemas"].update(business_schema.pop("$defs", {}))
        schema["components"]["schemas"]["BusinessSubmission"] = business_schema
        v2 = BusinessSubmissionV2.model_json_schema(
            ref_template="#/components/schemas/{model}"
        )
        schema["components"]["schemas"].update(v2.pop("$defs", {}))
        schema["components"]["schemas"]["BusinessSubmissionV2"] = v2
        v3 = BusinessSubmissionV3.model_json_schema(
            ref_template="#/components/schemas/{model}"
        )
        schema["components"]["schemas"].update(v3.pop("$defs", {}))
        schema["components"]["schemas"]["BusinessSubmissionV3"] = v3
        v4 = BusinessSubmissionV4.model_json_schema(
            ref_template="#/components/schemas/{model}"
        )
        schema["components"]["schemas"].update(v4.pop("$defs", {}))
        schema["components"]["schemas"]["BusinessSubmissionV4"] = v4
        schema["paths"]["/internal/v1/business-runs"]["post"]["requestBody"]["content"][
            "application/json"
        ]["schema"] = {
            "anyOf": [
                {"$ref": "#/components/schemas/BusinessSubmission"},
                {"$ref": "#/components/schemas/BusinessSubmissionV2"},
                {"$ref": "#/components/schemas/BusinessSubmissionV3"},
                {"$ref": "#/components/schemas/BusinessSubmissionV4"},
            ]
        }
        schema["components"].setdefault("securitySchemes", {})[
            "WorkflowServiceBearer"
        ] = {"type": "http", "scheme": "bearer"}
        for route in (
            "/internal/v1/runs",
            "/internal/v1/runs/{request_id}",
            "/internal/v1/business-runs",
            "/internal/v1/business-runs/{request_id}",
            "/internal/v1/business-capability",
        ):
            for op in schema["paths"][route].values():
                op["security"] = [{"WorkflowServiceBearer": []}]
        header = {
            "description": "Transport trace UUID; distinct from operation request_id.",
            "schema": {
                "type": "string",
                "format": "uuid",
                "pattern": CORRELATION_PATTERN,
            },
        }
        for path in schema["paths"].values():
            for operation in path.values():
                operation.setdefault("parameters", []).append(
                    {
                        "name": "X-Correlation-ID",
                        "in": "header",
                        "required": False,
                        "description": (
                            "One canonical UUID is echoed; missing, malformed "
                            "or duplicate values are replaced."
                        ),
                        "schema": header["schema"],
                    }
                )
                for response in operation["responses"].values():
                    response.setdefault("headers", {})["X-Correlation-ID"] = header
        app.openapi_schema = schema
        return schema

    app.openapi = openapi
