"""Explicit route policies; unclassified routes never receive implicit access."""

from fastapi.routing import APIRoute, iter_route_contexts
from starlette.routing import Match


class AccountRoute(APIRoute):
    access_policy = "account"


class DiagnosticRoute(APIRoute):
    access_policy = "diagnostic"


class InfrastructureRoute(APIRoute):
    access_policy = "infrastructure"


class OwnerRoute(APIRoute):
    access_policy = "owner"


def policy(route):
    value = getattr(route, "access_policy", None)
    if value == "owner" and not getattr(route.endpoint, "owner_operation", False):
        return None
    return value


def inventory(app):
    return [
        (route.path, policy(route.original_route))
        for route in iter_route_contexts(app.routes)
    ]


def install_policy(app):
    # Framework-created routes are exact exceptions, not path-prefix exemptions.
    for route in app.routes:
        if getattr(route, "name", None) in {
            "openapi",
            "swagger_ui_html",
            "swagger_ui_redirect",
            "redoc_html",
        }:
            route.access_policy = "infrastructure"

    @app.middleware("http")
    async def classify(request, call_next):
        from src.apis.accounts import error

        for route in iter_route_contexts(app.routes):
            match, _ = route.matches(request.scope)
            if match == Match.FULL:
                if policy(route.original_route) not in {
                    "account",
                    "diagnostic",
                    "infrastructure",
                    "owner",
                }:
                    return error(request, 403, "forbidden")
                break
        return await call_next(request)
