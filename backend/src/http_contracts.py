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
        schema.setdefault("components", {}).setdefault("securitySchemes", {})[
            "OwnerCookie"
        ] = {
            "type": "apiKey",
            "in": "cookie",
            "name": "__Host-xs_owner",
            "description": (
                "Host-only HttpOnly Secure SameSite=Lax Path=/; explicit "
                "local/test loopback HTTP uses xs_owner_local."
            ),
        }
        for endpoint in ("login", "logout", "me"):
            operation = schema["paths"]["/api/v1/auth/" + endpoint][
                "get" if endpoint == "me" else "post"
            ]
            if endpoint != "login":
                operation["security"] = [{"OwnerCookie": []}]
            if endpoint != "me":
                operation["parameters"].extend(
                    [
                        {
                            "name": "Origin",
                            "in": "header",
                            "required": True,
                            "schema": {"type": "string"},
                        },
                        {
                            "name": "X-CSRF-Token",
                            "in": "header",
                            "required": True,
                            "schema": {
                                "type": "string",
                                "pattern": "^[A-Za-z0-9_-]{43}$",
                            },
                        },
                    ]
                )
            for response in operation["responses"].values():
                response.setdefault("headers", {})["Cache-Control"] = {
                    "schema": {"type": "string", "const": "no-store"}
                }
        schema["paths"]["/api/v1/auth/login"]["post"]["responses"]["429"]["headers"][
            "Retry-After"
        ] = {"schema": {"type": "integer", "minimum": 1, "maximum": 900}}
        for endpoint in ("request", "confirm"):
            operation = schema["paths"]["/api/v1/auth/recovery/" + endpoint]["post"]
            operation["parameters"].extend(
                [
                    {
                        "name": "Origin",
                        "in": "header",
                        "required": True,
                        "schema": {"type": "string"},
                    },
                    {
                        "name": "X-CSRF-Token",
                        "in": "header",
                        "required": True,
                        "schema": {"type": "string", "pattern": "^[A-Za-z0-9_-]{43}$"},
                    },
                ]
            )
            for response in operation["responses"].values():
                response.setdefault("headers", {})["Cache-Control"] = {
                    "schema": {"type": "string", "const": "no-store"}
                }
            operation["responses"]["429"]["headers"]["Retry-After"] = {
                "schema": {"type": "integer", "minimum": 1, "maximum": 900}
            }
        bootstrap = schema["paths"]["/api/v1/auth/csrf"]["post"]
        bootstrap["parameters"].append(
            {
                "name": "Origin",
                "in": "header",
                "required": True,
                "schema": {"type": "string"},
                "description": (
                    "Exact trusted browser Origin; no Referer fallback or prior proof."
                ),
            }
        )
        for response in bootstrap["responses"].values():
            response.setdefault("headers", {})["Cache-Control"] = {
                "schema": {"type": "string", "const": "no-store"}
            }
        app.openapi_schema = schema
        return schema

    app.openapi = openapi
