"""Owner business operations: authority and database work share one transaction."""

import asyncio
import threading
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from fastapi import APIRouter, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from src.access_policy import OwnerRoute
from src.account_config import load_database
from src.accounts import digest
from src.database import make_engine, transaction


class Permission(StrEnum):
    READ = "read"
    WRITE = "write"


class AccessDenied(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


@dataclass(frozen=True)
class Principal:
    user_id: UUID
    organization_id: UUID
    role: str


def membership(context, organization_id, permission):
    if context is None:
        raise AccessDenied(401, "unauthenticated")
    allowed = {
        Permission.READ: {"owner", "reviewer", "viewer"},
        Permission.WRITE: {"owner", "reviewer"},
    }.get(permission, set())
    for member in context["memberships"]:
        if member["organization_id"] == str(organization_id):
            if member["role"] in allowed:
                return Principal(
                    UUID(context["user"]["id"]), organization_id, member["role"]
                )
    raise AccessDenied(403, "forbidden")


class BusinessStore:
    def __init__(self, path):
        self.settings = load_database(path, capability="app")
        self.engine = make_engine(self.settings)

    def close(self):
        self.engine.dispose()

    def run(
        self,
        secret,
        organization_id,
        permission,
        proof,
        operation,
        *,
        deadline=None,
        read_snapshot=False,
    ):
        if permission not in Permission:
            raise AccessDenied(403, "forbidden")
        with transaction(
            self.engine, self.settings, deadline=deadline, read_snapshot=read_snapshot
        ) as connection:
            result = connection.scalar(
                text(
                    "SELECT app.authorize_business(:session,CAST(:org AS uuid),"
                    ":permission,:proof)"
                ),
                dict(
                    session=digest(secret),
                    org=str(organization_id),
                    permission=str(permission),
                    proof=digest(proof) if proof else None,
                ),
            )
            status = result["status"]
            if status != "authorized":
                raise AccessDenied(401 if status == "unauthenticated" else 403, status)
            principal = Principal(
                UUID(result["user_id"]), organization_id, result["role"]
            )
            return operation(connection, principal)


class BusinessRuntime:
    def __init__(self, settings):
        self.settings, self.store = settings, None
        self.lock = threading.Lock()

    def get_store(self):
        with self.lock:
            if self.store is None:
                if not self.settings.business_database_file:
                    raise ValueError("Business persistence is unconfigured")
                self.store = BusinessStore(self.settings.business_database_file)
            return self.store

    def close(self):
        if self.store:
            self.store.close()


class OwnerRouter(APIRouter):
    """Register synchronous (request, connection, principal) business callbacks."""

    def __init__(self, **kwargs):
        super().__init__(route_class=OwnerRoute, **kwargs)

    def operation(
        self,
        path,
        *,
        permission,
        methods,
        transfer=None,
        resource=None,
        read_snapshot=False,
        **route_options,
    ):
        permission = Permission(permission)
        if (
            not methods
            or any(m.upper() not in {"GET", "HEAD"} for m in methods)
            and permission != Permission.WRITE
        ):
            raise ValueError("Unsafe business methods require write permission")

        def register(handler):
            async def endpoint(request: Request):
                from src.apis.accounts import TOKEN, cookie, error, single, trusted

                lease = None
                handed_off = False
                try:
                    settings = request.app.state.settings
                    secret = cookie(request, owner=True)
                    if not secret or (
                        not settings.account_local_http
                        and request.url.scheme != "https"
                    ):
                        raise AccessDenied(401, "unauthenticated")
                    try:
                        org = UUID(request.path_params["organization_id"])
                    except (ValueError, KeyError):
                        raise AccessDenied(403, "forbidden") from None
                    proof = None
                    if permission == Permission.WRITE:
                        proof = single(request, "x-csrf-token")
                        if (
                            not trusted(request)
                            or not proof
                            or not TOKEN.fullmatch(proof)
                        ):
                            raise AccessDenied(403, "forbidden")

                    if resource is not None:
                        lease = resource(request)
                        lease.acquire()
                        request.state.content_lease = lease

                    def execute(callback):
                        if lease is not None:
                            return lease.run(secret, org, permission, proof, callback)
                        store = request.app.state.business.get_store()
                        return store.run(
                            secret,
                            org,
                            permission,
                            proof,
                            callback,
                            **({"read_snapshot": True} if read_snapshot else {}),
                        )

                    async def run(callback):
                        if lease is not None:
                            # Cancellation cannot release the lease while its
                            # synchronous reader still owns storage/DB locks.
                            worker = asyncio.create_task(
                                run_in_threadpool(execute, callback)
                            )
                            try:
                                return await asyncio.shield(worker)
                            except asyncio.CancelledError:
                                while not worker.done():
                                    try:
                                        await asyncio.shield(worker)
                                    except asyncio.CancelledError:
                                        pass
                                    except Exception:
                                        break
                                if not worker.cancelled():
                                    worker.exception()
                                raise
                        return await run_in_threadpool(execute, callback)

                    result = await run(lambda c, p: handler(request, c, p))
                    if transfer is not None:
                        result = await transfer(request, run, result)
                    from fastapi.encoders import jsonable_encoder
                    from starlette.responses import JSONResponse, Response

                    response = (
                        result
                        if isinstance(result, Response)
                        else JSONResponse(jsonable_encoder(result))
                    )
                    response.headers["Cache-Control"] = "no-store"
                    if lease is not None:
                        response = lease.response(response)
                        handed_off = True
                    return response
                except AccessDenied as failure:
                    return error(request, failure.status, failure.code)
                except (SQLAlchemyError, ValueError, OSError):
                    return error(request, 503, "dependency_unavailable")
                finally:
                    if lease is not None and not handed_off:
                        lease.release()

            endpoint.owner_operation = True
            self.add_api_route(
                path, endpoint, methods=methods, name=handler.__name__, **route_options
            )
            return handler

        return register

    def streaming(self, path, *, prepare, transfer, **route_options):
        """Run preflight before consuming body, transfer outside transaction locks.

        transfer receives an authorized transaction runner and MUST reauthorize
        publication. Preflight can only commit a private transfer reservation.
        """
        return self.operation(
            path,
            permission="write",
            methods=["POST"],
            transfer=transfer,
            **route_options,
        )(prepare)
