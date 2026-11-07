"""Protected registration endpoints; intentionally no owner session authority."""

import re
import secrets
import threading
from datetime import datetime, timezone
from typing import Literal
from urllib.parse import urlsplit

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    field_validator,
)
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from src.access_policy import AccountRoute
from src.accounts import AccountStore
from src.contracts.foundation import BusinessError, ErrorEnvelope
from src.passwords import PasswordRejected, PasswordService, PasswordUnavailable
from src.verification import VerificationMail, source_ip

router = APIRouter(
    route_class=AccountRoute, prefix="/api/v1/auth", tags=["Owner registration"]
)
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
ERRORS = {s: {"model": ErrorEnvelope} for s in (403, 422, 500, 503)}


class Registration(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    name: str = Field(min_length=1, max_length=4096, strict=True)
    organization_name: str = Field(min_length=1, max_length=4096, strict=True)
    email: str = Field(min_length=3, max_length=320, strict=True)
    password: SecretStr = Field(min_length=15, max_length=128)

    @field_validator("name", "organization_name")
    @classmethod
    def nonblank(cls, value):
        if not value.strip() or "\x00" in value:
            raise ValueError("Invalid name")
        return value.strip()

    @field_validator("email")
    @classmethod
    def email_syntax(cls, value):
        value = value.strip()
        try:
            validate_email(value, check_deliverability=False, test_environment=True)
        except EmailNotValidError:
            raise ValueError("Invalid email") from None
        if "\x00" in value or len(value.lower()) > 320:
            raise ValueError("Invalid email")
        return value


class RegistrationAccepted(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["registration_received"] = "registration_received"


class CsrfProof(BaseModel):
    model_config = ConfigDict(extra="forbid")
    csrf_token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class AccountRuntime:
    def __init__(self, settings):
        self.settings = settings
        self.lock = threading.Lock()
        self.store = None
        self.passwords = PasswordService()
        self.mail = VerificationMail(settings)

    def get_store(self):
        if not self.settings.account_database_file:
            raise PasswordUnavailable
        with self.lock:
            if self.store is None:
                try:
                    self.store = AccountStore(self.settings.account_database_file)
                except ValueError:
                    raise PasswordUnavailable from None
        return self.store

    def close(self):
        if self.store:
            self.store.close()


def error(request, status, code, field=None):
    details = [{"field": field, "code": "invalid"}] if field else []
    return JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": code,
                "correlation_id": request.state.correlation_id,
                "details": details,
            }
        },
        headers={"Cache-Control": "no-store"},
    )


def single(request, name):
    values = request.headers.getlist(name)
    return values[0] if len(values) == 1 else None


def trusted(request, bootstrap=False):
    settings = request.app.state.settings
    if not settings.account_local_http and request.url.scheme != "https":
        return False
    value = single(request, "origin")
    if value is None and not request.headers.getlist("origin") and bootstrap:
        referer = single(request, "referer")
        if referer:
            try:
                p = urlsplit(referer)
                if p.username or p.password:
                    return False
                value = f"{p.scheme}://{p.netloc}"
            except ValueError:
                return False
    return value in settings.account_trusted_origins


def cookie_name(settings):
    return "xs_prelogin_local" if settings.account_local_http else "__Host-xs_prelogin"


def cookie(request, owner=False):
    # Reject ambiguous duplicate cookie headers and duplicate security cookies.
    raw = single(request, "cookie")
    if not raw:
        return None
    name = (
        owner_cookie_name(request.app.state.settings)
        if owner
        else cookie_name(request.app.state.settings)
    )
    matches = [
        v.strip()
        for part in raw.split(";")
        for k, sep, v in [part.strip().partition("=")]
        if sep and k == name
    ]
    return matches[0] if len(matches) == 1 and TOKEN.fullmatch(matches[0]) else None


@router.get("/csrf", response_model=CsrfProof, responses=ERRORS)
async def csrf(request: Request):
    return await issue_csrf(request)


@router.post("/csrf", response_model=CsrfProof, responses=ERRORS)
async def csrf_post(request: Request):
    # Bootstrap has no prior proof. Exact browser Origin is mandatory before
    # persistence; account mutations still require their bound synchronizer proof.
    if not trusted(request):
        return error(request, 403, "forbidden")
    async for chunk in request.stream():
        if chunk:
            return error(request, 422, "validation_error")
    return await issue_csrf(request)


async def issue_csrf(request: Request):
    runtime = request.app.state.accounts
    try:
        store = await run_in_threadpool(runtime.get_store)
        if not trusted(request, True):
            return error(request, 403, "forbidden")
        proof = secrets.token_urlsafe(32)
        owner = cookie(request, owner=True)
        if owner and await run_in_threadpool(store.rotate_owner_proof, owner, proof):
            return JSONResponse(
                {"csrf_token": proof}, headers={"Cache-Control": "no-store"}
            )
        secret = secrets.token_urlsafe(32)
        await run_in_threadpool(store.bootstrap, secret, proof, cookie(request))
        response = JSONResponse(
            {"csrf_token": proof}, headers={"Cache-Control": "no-store"}
        )
        response.set_cookie(
            cookie_name(runtime.settings),
            secret,
            max_age=900,
            secure=not runtime.settings.account_local_http,
            httponly=True,
            samesite="lax",
            path="/",
        )
        return response
    except (SQLAlchemyError, PasswordUnavailable):
        return error(request, 503, "dependency_unavailable")
    except Exception:
        return error(request, 500, "internal_error")


@router.post(
    "/register",
    status_code=202,
    response_model=RegistrationAccepted,
    responses=ERRORS,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": Registration.model_json_schema()}
            },
        }
    },
)
async def register(request: Request):
    runtime = request.app.state.accounts
    try:
        store = await run_in_threadpool(runtime.get_store)
        proof = single(request, "x-csrf-token")
        secret = cookie(request)
        if (
            not trusted(request)
            or not secret
            or not proof
            or not TOKEN.fullmatch(proof)
        ):
            return error(request, 403, "forbidden")
        if not await run_in_threadpool(store.valid, secret, proof):
            return error(request, 403, "forbidden")
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > 65536:
                return error(request, 422, "validation_error")
            raw.extend(chunk)
        try:
            data = Registration.model_validate_json(raw)
        except ValidationError:
            return error(request, 422, "validation_error")
        encoded = await run_in_threadpool(
            runtime.passwords.hash, data.password.get_secret_value()
        )
        await run_in_threadpool(store.register, data, encoded)
        return JSONResponse(
            {"status": "registration_received"},
            status_code=202,
            headers={"Cache-Control": "no-store"},
        )
    except PasswordRejected:
        return error(request, 422, "validation_error", "password")
    except (SQLAlchemyError, PasswordUnavailable):
        return error(request, 503, "dependency_unavailable")
    except Exception:
        return error(request, 500, "internal_error")


class VerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: str = Field(min_length=3, max_length=320, strict=True)
    email_syntax = field_validator("email")(Registration.email_syntax.__func__)


class VerificationConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    token: SecretStr


class VerificationRequested(BaseModel):
    status: Literal["verification_requested"] = "verification_requested"


class VerificationTokenError(BusinessError):
    code: Literal["invalid_verification_token"]


class VerificationTokenErrorEnvelope(BaseModel):
    error: VerificationTokenError


class EmailVerified(BaseModel):
    status: Literal["email_verified"] = "email_verified"


async def verification_input(request, model):
    runtime = request.app.state.accounts
    store = await run_in_threadpool(runtime.get_store)
    proof, secret = single(request, "x-csrf-token"), cookie(request)
    if not trusted(request) or not secret or not proof or not TOKEN.fullmatch(proof):
        return None, None, error(request, 403, "forbidden")
    if not await run_in_threadpool(store.valid, secret, proof):
        return None, None, error(request, 403, "forbidden")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 65536:
            return None, None, error(request, 422, "validation_error")
        raw.extend(chunk)
    try:
        data = model.model_validate_json(raw)
    except ValidationError:
        return None, None, error(request, 422, "validation_error")
    return store, data, None


@router.post(
    "/verification/request",
    status_code=202,
    response_model=VerificationRequested,
    responses=ERRORS,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": VerificationRequest.model_json_schema()}
            },
        }
    },
)
async def request_verification(request: Request):
    try:
        store, data, failure = await verification_input(request, VerificationRequest)
        if failure is not None:
            return failure
        runtime = request.app.state.accounts
        if not runtime.mail.configured():
            return error(request, 503, "dependency_unavailable")
        try:
            ip = source_ip(request)
        except ValueError:
            return error(request, 403, "forbidden")
        token = secrets.token_urlsafe(32)
        recipient = await run_in_threadpool(
            store.request_verification, data.email.lower(), ip, token
        )
        if recipient:
            await run_in_threadpool(runtime.mail.send, recipient, token)
        return JSONResponse(
            {"status": "verification_requested"},
            status_code=202,
            headers={"Cache-Control": "no-store"},
        )
    except (SQLAlchemyError, PasswordUnavailable):
        return error(request, 503, "dependency_unavailable")
    except Exception:
        return error(request, 500, "internal_error")


@router.post(
    "/verification/confirm",
    response_model=EmailVerified,
    responses={**ERRORS, 400: {"model": VerificationTokenErrorEnvelope}},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": VerificationConfirmation.model_json_schema()
                }
            },
        }
    },
)
async def confirm_verification(request: Request):
    try:
        store, data, failure = await verification_input(
            request, VerificationConfirmation
        )
        if failure is not None:
            return failure
        token = data.token.get_secret_value()
        if not TOKEN.fullmatch(token) or not await run_in_threadpool(
            store.confirm_verification, token
        ):
            return error(request, 400, "invalid_verification_token")
        return JSONResponse(
            {"status": "email_verified"}, headers={"Cache-Control": "no-store"}
        )
    except (SQLAlchemyError, PasswordUnavailable):
        return error(request, 503, "dependency_unavailable")
    except Exception:
        return error(request, 500, "internal_error")


class Login(VerificationRequest):
    password: SecretStr = Field(min_length=15, max_length=128)


class Authenticated(BaseModel):
    status: Literal["authenticated"] = "authenticated"
    expires_at: str
    csrf_token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class OwnerUser(BaseModel):
    id: str
    display_name: str
    email: str


class OwnerMembership(BaseModel):
    organization_id: str
    organization_name: str
    role: Literal["owner", "reviewer", "viewer"]


class OwnerContext(BaseModel):
    user: OwnerUser
    expires_at: str
    memberships: list[OwnerMembership]


class LoggedOut(BaseModel):
    status: Literal["logged_out"] = "logged_out"


class SessionError(BusinessError):
    code: Literal[
        "unauthenticated",
        "forbidden",
        "email_verification_required",
        "rate_limited",
        "validation_error",
        "dependency_unavailable",
        "internal_error",
    ]


class SessionErrorEnvelope(BaseModel):
    error: SessionError


SESSION_ERRORS = {
    s: {"model": SessionErrorEnvelope} for s in (401, 403, 422, 429, 500, 503)
}


def owner_cookie_name(settings):
    return "xs_owner_local" if settings.account_local_http else "__Host-xs_owner"


def clear_cookie(response, settings, name):
    response.delete_cookie(
        name,
        path="/",
        secure=not settings.account_local_http,
        httponly=True,
        samesite="lax",
    )


async def owner_principal(request, organization_id=None):
    """Resolve current authority; business writes must recheck in their transaction."""
    if (
        not request.app.state.settings.account_local_http
        and request.url.scheme != "https"
    ):
        return None
    secret = cookie(request, owner=True)
    if not secret:
        return None
    store = await run_in_threadpool(request.app.state.accounts.get_store)
    return await run_in_threadpool(store.owner_context, secret, organization_id)


@router.post(
    "/login",
    response_model=Authenticated,
    responses=SESSION_ERRORS,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": Login.model_json_schema()}},
        }
    },
)
async def login(request: Request):
    try:
        store, data, failure = await verification_input(request, Login)
        if failure is not None:
            return failure
        try:
            ip = source_ip(request)
        except ValueError:
            return error(request, 403, "forbidden")
        attempt = await run_in_threadpool(store.begin_login, data.email.lower(), ip)
        if "retry_after" in attempt:
            response = error(request, 429, "rate_limited")
            response.headers["Retry-After"] = str(attempt["retry_after"])
            return response
        correct = await run_in_threadpool(
            request.app.state.accounts.passwords.verify,
            data.password.get_secret_value(),
            attempt["password_hash"],
        )
        secret, proof = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        result = await run_in_threadpool(
            store.finish_login,
            attempt["attempt_id"],
            correct,
            cookie(request),
            single(request, "x-csrf-token"),
            secret,
            proof,
        )
        status = result["status"]
        if status != "authenticated":
            return error(
                request,
                403 if status in ("forbidden", "email_verification_required") else 401,
                status,
            )
        response = JSONResponse(
            {**result, "csrf_token": proof}, headers={"Cache-Control": "no-store"}
        )
        settings = request.app.state.settings
        response.set_cookie(
            owner_cookie_name(settings),
            secret,
            max_age=max(
                0,
                min(
                    28800,
                    int(
                        (
                            datetime.fromisoformat(result["expires_at"])
                            - datetime.now(timezone.utc)
                        ).total_seconds()
                    ),
                ),
            ),
            secure=not settings.account_local_http,
            httponly=True,
            samesite="lax",
            path="/",
        )
        clear_cookie(response, settings, cookie_name(settings))
        return response
    except (SQLAlchemyError, PasswordUnavailable):
        return error(request, 503, "dependency_unavailable")
    except Exception:
        return error(request, 500, "internal_error")


@router.get("/me", response_model=OwnerContext, responses=SESSION_ERRORS)
async def me(request: Request):
    try:
        context = await owner_principal(request)
        if context is None:
            return error(request, 401, "unauthenticated")
        return JSONResponse(context, headers={"Cache-Control": "no-store"})
    except (SQLAlchemyError, PasswordUnavailable):
        return error(request, 503, "dependency_unavailable")
    except Exception:
        return error(request, 500, "internal_error")


@router.post("/logout", response_model=LoggedOut, responses=SESSION_ERRORS)
async def logout(request: Request):
    try:
        if not trusted(request):
            return error(request, 403, "forbidden")
        secret, proof = cookie(request, owner=True), single(request, "x-csrf-token")
        if not secret:
            return error(request, 401, "unauthenticated")
        if not proof or not TOKEN.fullmatch(proof):
            return error(request, 403, "forbidden")
        store = await run_in_threadpool(request.app.state.accounts.get_store)
        # Constant-time comparison outside SQL, with an atomic recheck at revocation.
        if not await run_in_threadpool(store.valid_owner_proof, secret, proof):
            code = (
                "forbidden"
                if await run_in_threadpool(store.owner_context, secret)
                else "unauthenticated"
            )
            return error(request, 403 if code == "forbidden" else 401, code)
        status = await run_in_threadpool(store.logout_owner, secret, proof)
        if status != "logged_out":
            return error(request, 403 if status == "forbidden" else 401, status)
        response = JSONResponse(
            {"status": status}, headers={"Cache-Control": "no-store"}
        )
        clear_cookie(
            response,
            request.app.state.settings,
            owner_cookie_name(request.app.state.settings),
        )
        return response
    except (SQLAlchemyError, PasswordUnavailable):
        return error(request, 503, "dependency_unavailable")
    except Exception:
        return error(request, 500, "internal_error")


class RecoveryConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    token: SecretStr
    password: SecretStr = Field(min_length=15, max_length=128)


class RecoveryRequested(BaseModel):
    status: Literal["recovery_requested"] = "recovery_requested"


class PasswordReset(BaseModel):
    status: Literal["password_reset"] = "password_reset"


class RecoveryTokenError(BusinessError):
    code: Literal["invalid_reset_token"]


class RecoveryTokenErrorEnvelope(BaseModel):
    error: RecoveryTokenError


RECOVERY_ERRORS = {
    **ERRORS,
    400: {"model": RecoveryTokenErrorEnvelope},
    429: {"model": SessionErrorEnvelope},
}


def ambiguous_security_cookie(request):
    """Reject ambiguity instead of downgrading an owner cookie to pre-login."""
    if len(request.headers.getlist("cookie")) > 1:
        return True
    raw = single(request, "cookie") or ""
    for name in (
        owner_cookie_name(request.app.state.settings),
        cookie_name(request.app.state.settings),
    ):
        if sum(part.strip().partition("=")[0] == name for part in raw.split(";")) > 1:
            return True
    return False


async def recovery_input(request, model):
    if not trusted(request) or ambiguous_security_cookie(request):
        return None, None, None, error(request, 403, "forbidden")
    proof = single(request, "x-csrf-token")
    if not proof or not TOKEN.fullmatch(proof):
        return None, None, None, error(request, 403, "forbidden")
    store = await run_in_threadpool(request.app.state.accounts.get_store)
    owner_secret = cookie(request, owner=True)
    owner = bool(
        owner_secret and await run_in_threadpool(store.owner_context, owner_secret)
    )
    secret = owner_secret if owner else cookie(request)
    if not secret:
        return None, None, None, error(request, 403, "forbidden")
    valid = await run_in_threadpool(
        store.valid_owner_proof if owner else store.valid, secret, proof
    )
    if not valid:
        return None, None, None, error(request, 403, "forbidden")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 65536:
            return None, None, None, error(request, 422, "validation_error")
        raw.extend(chunk)
    try:
        data = model.model_validate_json(raw)
    except ValidationError:
        return None, None, None, error(request, 422, "validation_error")
    return store, data, (owner, secret, proof), None


def recovery_dependency_error(request, exc):
    # A browser context can expire while a request waits on a bucket lock.
    if getattr(getattr(exc, "orig", None), "sqlstate", None) == "42501":
        return error(request, 403, "forbidden")
    return error(request, 503, "dependency_unavailable")


@router.post(
    "/recovery/request",
    status_code=202,
    response_model=RecoveryRequested,
    responses=RECOVERY_ERRORS,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": VerificationRequest.model_json_schema()}
            },
        }
    },
)
async def request_recovery(request: Request):
    try:
        store, data, browser, failure = await recovery_input(
            request, VerificationRequest
        )
        if failure is not None:
            return failure
        runtime = request.app.state.accounts
        if not runtime.mail.configured():
            return error(request, 503, "dependency_unavailable")
        try:
            ip = source_ip(request)
        except ValueError:
            return error(request, 403, "forbidden")
        token = secrets.token_urlsafe(32)
        recipient = await run_in_threadpool(
            store.request_recovery, data.email.lower(), ip, token, *browser
        )
        if recipient:
            await run_in_threadpool(runtime.mail.send_recovery, recipient, token)
        return JSONResponse(
            {"status": "recovery_requested"},
            status_code=202,
            headers={"Cache-Control": "no-store"},
        )
    except SQLAlchemyError as exc:
        return recovery_dependency_error(request, exc)
    except PasswordUnavailable:
        return error(request, 503, "dependency_unavailable")
    except Exception:
        return error(request, 500, "internal_error")


@router.post(
    "/recovery/confirm",
    response_model=PasswordReset,
    responses=RECOVERY_ERRORS,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": RecoveryConfirmation.model_json_schema()}
            },
        }
    },
)
async def confirm_recovery(request: Request):
    try:
        store, data, browser, failure = await recovery_input(
            request, RecoveryConfirmation
        )
        if failure is not None:
            return failure
        token = data.token.get_secret_value()
        if not TOKEN.fullmatch(token):
            return error(request, 400, "invalid_reset_token")
        try:
            ip = source_ip(request)
        except ValueError:
            return error(request, 403, "forbidden")
        attempt = await run_in_threadpool(store.begin_recovery, token, ip, *browser)
        if "retry_after" in attempt:
            response = error(request, 429, "rate_limited")
            response.headers["Retry-After"] = str(attempt["retry_after"])
            return response
        encoded = await run_in_threadpool(
            request.app.state.accounts.passwords.hash, data.password.get_secret_value()
        )
        status = await run_in_threadpool(
            store.finish_recovery, attempt["attempt_id"], encoded, *browser
        )
        if status != "password_reset":
            return error(request, 403 if status == "forbidden" else 400, status)
        response = JSONResponse(
            {"status": "password_reset"}, headers={"Cache-Control": "no-store"}
        )
        settings = request.app.state.settings
        if single(request, "cookie") and any(
            part.strip().partition("=")[0] == owner_cookie_name(settings)
            for part in single(request, "cookie").split(";")
        ):
            clear_cookie(response, settings, owner_cookie_name(settings))
        return response
    except PasswordRejected:
        return error(request, 422, "validation_error", "password")
    except SQLAlchemyError as exc:
        return recovery_dependency_error(request, exc)
    except PasswordUnavailable:
        return error(request, 503, "dependency_unavailable")
    except Exception:
        return error(request, 500, "internal_error")
