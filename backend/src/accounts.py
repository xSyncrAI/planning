"""Narrow persistence adapter. No raw password or token is sent to PostgreSQL."""

import hashlib
import hmac

from sqlalchemy import text

from src.account_config import load_database
from src.database import make_engine, transaction


def digest(value):
    return hashlib.sha256(value.encode("ascii")).digest()


class AccountStore:
    def __init__(self, path):
        self.settings = load_database(path)
        self.engine = make_engine(self.settings)

    def close(self):
        self.engine.dispose()

    def bootstrap(self, cookie, proof, old):
        with transaction(self.engine, self.settings) as c:
            c.execute(
                text("SELECT app.create_prelogin(:cookie,:proof,:old)"),
                {
                    "cookie": digest(cookie),
                    "proof": digest(proof),
                    "old": digest(old) if old else None,
                },
            )

    def valid(self, cookie, proof):
        with transaction(self.engine, self.settings) as c:
            expected = c.scalar(
                text("SELECT app.prelogin_proof(:cookie)"), {"cookie": digest(cookie)}
            )
        return expected is not None and hmac.compare_digest(
            bytes(expected), digest(proof)
        )

    def register(self, data, password_hash):
        with transaction(self.engine, self.settings) as c:
            c.execute(
                text("SELECT app.register_owner(:key,:email,:name,:org,:hash)"),
                {
                    "key": data.email.lower(),
                    "email": data.email,
                    "name": data.name,
                    "org": data.organization_name,
                    "hash": password_hash,
                },
            )

    def cleanup(self):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(text("SELECT app.cleanup_prelogin()"))

    def request_verification(self, email, source_ip, token):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text(
                    "SELECT app.request_verification(:email,CAST(:ip AS inet),:digest)"
                ),
                {"email": email, "ip": source_ip, "digest": digest(token)},
            )

    def confirm_verification(self, token):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text("SELECT app.confirm_verification(:digest)"),
                {"digest": digest(token)},
            )

    def cleanup_verification(self):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(text("SELECT app.cleanup_verification()"))

    def begin_login(self, email, ip):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text("SELECT app.begin_login(:email,CAST(:ip AS inet))"),
                {"email": email, "ip": ip},
            )

    def finish_login(self, attempt, correct, cookie, proof, session, newproof):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text(
                    "SELECT app.finish_login(CAST(:attempt AS uuid),:correct,"
                    ":cookie,:proof,:session,:newproof)"
                ),
                dict(
                    attempt=attempt,
                    correct=correct,
                    cookie=digest(cookie),
                    proof=digest(proof),
                    session=digest(session),
                    newproof=digest(newproof),
                ),
            )

    def owner_context(self, session, organization_id=None):
        with transaction(self.engine, self.settings) as c:
            context = c.scalar(
                text("SELECT app.owner_context(:session)"), {"session": digest(session)}
            )
        if context is not None and organization_id is not None:
            if not any(
                m["organization_id"] == str(organization_id)
                for m in context["memberships"]
            ):
                return None
        return context

    def rotate_owner_proof(self, session, proof):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text("SELECT app.rotate_owner_proof(:session,:proof)"),
                {"session": digest(session), "proof": digest(proof)},
            )

    def valid_owner_proof(self, session, proof):
        with transaction(self.engine, self.settings) as c:
            expected = c.scalar(
                text("SELECT app.owner_proof(:session)"), {"session": digest(session)}
            )
        return expected is not None and hmac.compare_digest(
            bytes(expected), digest(proof)
        )

    def logout_owner(self, session, proof):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text("SELECT app.logout_owner(:session,:proof)"),
                {"session": digest(session), "proof": digest(proof)},
            )

    def cleanup_login(self):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(text("SELECT app.cleanup_login()"))

    def recovery_browser(self, owner, context, proof):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text("SELECT app.recovery_browser(:owner,:context,:proof)"),
                dict(owner=owner, context=digest(context), proof=digest(proof)),
            )

    def request_recovery(self, email, ip, token, owner, context, proof):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text(
                    "SELECT app.request_recovery(:email,CAST(:ip AS inet),"
                    ":token,:owner,:context,:proof)"
                ),
                dict(
                    email=email,
                    ip=ip,
                    token=digest(token),
                    owner=owner,
                    context=digest(context),
                    proof=digest(proof),
                ),
            )

    def begin_recovery(self, token, ip, owner, context, proof):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text(
                    "SELECT app.begin_recovery(:token,CAST(:ip AS inet),"
                    ":owner,:context,:proof)"
                ),
                dict(
                    token=digest(token),
                    ip=ip,
                    owner=owner,
                    context=digest(context),
                    proof=digest(proof),
                ),
            )

    def finish_recovery(self, attempt, encoded, owner, context, proof):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(
                text(
                    "SELECT app.finish_recovery(CAST(:attempt AS uuid),"
                    ":encoded,:owner,:context,:proof)"
                ),
                dict(
                    attempt=attempt,
                    encoded=encoded,
                    owner=owner,
                    context=digest(context),
                    proof=digest(proof),
                ),
            )

    def cleanup_recovery(self):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(text("SELECT app.cleanup_recovery()"))
