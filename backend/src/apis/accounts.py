"""Protected registration endpoints; intentionally no owner session authority."""

import re
import secrets
import threading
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

from src.accounts import AccountStore
from src.contracts.foundation import BusinessError, ErrorEnvelope
from src.passwords import PasswordRejected, PasswordService, PasswordUnavailable
from src.verification import VerificationMail, source_ip

router = APIRouter(prefix="/api/v1/auth", tags=["Owner registration"])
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


def cookie(request):
    # Reject ambiguous duplicate cookie headers and duplicate security cookies.
    raw = single(request, "cookie")
    if not raw:
        return None
    name = cookie_name(request.app.state.settings)
    matches = [
        v.strip()
        for part in raw.split(";")
        for k, sep, v in [part.strip().partition("=")]
        if sep and k == name
    ]
    return matches[0] if len(matches) == 1 and TOKEN.fullmatch(matches[0]) else None


@router.get("/csrf", response_model=CsrfProof, responses=ERRORS)
async def csrf(request: Request):
    runtime = request.app.state.accounts
    try:
        store = await run_in_threadpool(runtime.get_store)
        if not trusted(request, True):
            return error(request, 403, "forbidden")
        secret, proof = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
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
