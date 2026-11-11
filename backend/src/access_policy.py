"""Explicit route policies; unclassified routes never receive implicit access."""

from fastapi.routing import APIRoute, iter_route_contexts
from starlette.requests import Request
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

    app.add_middleware(PolicyMiddleware, owner_app=app)


class PolicyMiddleware:
    """Classify without buffering response bodies or changing send ownership."""

    def __init__(self, app, owner_app):
        self.app, self.owner_app = app, owner_app

    async def __call__(self, scope, receive, send):
        from src.apis.accounts import error

        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        for route in iter_route_contexts(self.owner_app.routes):
            match, _ = route.matches(scope)
            if match == Match.FULL:
                if policy(route.original_route) not in {
                    "account",
                    "diagnostic",
                    "infrastructure",
                    "owner",
                }:
                    response = error(Request(scope), 403, "forbidden")
                    return await response(scope, receive, send)
                break
        return await self.app(scope, receive, send)
