"""Private mail transport and explicit proxy trust for owner verification."""

import ipaddress
import logging
import smtplib
from email.message import EmailMessage

LOG = logging.getLogger(__name__)


def source_ip(request):
    settings = request.app.state.settings
    peer = ipaddress.ip_address(request.client.host)
    networks = [ipaddress.ip_network(n) for n in settings.account_trusted_proxies]

    def trusted(ip):
        return any(ip in network for network in networks)

    if not trusted(peer):
        return str(peer)
    headers = request.headers.getlist("x-forwarded-for")
    if not headers:
        return str(peer)
    if len(headers) != 1 or len(headers[0]) > 4096:
        raise ValueError("Invalid forwarding chain")
    hops = [ipaddress.ip_address(h.strip()) for h in headers[0].split(",")]
    if len(hops) > 32:
        raise ValueError("Invalid forwarding chain")
    for hop in reversed(hops):
        if not trusted(peer):
            break
        peer = hop
    return str(peer)


class VerificationMail:
    def __init__(self, settings):
        self.settings = settings

    def configured(self):
        return bool(self.settings.account_smtp_host)

    def send(self, recipient, token):
        settings = self.settings
        message = EmailMessage()
        message["From"] = settings.account_smtp_sender
        message["To"] = recipient
        message["Subject"] = "Verify your xSyncrAI email"
        message.set_content(
            "Confirm your xSyncrAI email using this link within 24 hours:\n"
            + settings.account_public_origin
            + "/verify-email#token="
            + token
            + "\nVerification does not sign you in. If the link has expired or was "
            "replaced, request a new verification email."
        )
        try:
            with smtplib.SMTP(
                settings.account_smtp_host,
                settings.account_smtp_port,
                timeout=settings.account_smtp_timeout,
            ) as smtp:
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException):
            LOG.warning("Owner verification delivery failed; resend is available")
            return False
        return True

    def send_recovery(self, recipient, token):
        settings = self.settings
        message = EmailMessage()
        message["From"] = settings.account_smtp_sender
        message["To"] = recipient
        message["Subject"] = "Reset your xSyncrAI password"
        message.set_content(
            "Reset your xSyncrAI password using this link within 30 minutes:\n"
            + settings.account_public_origin
            + "/reset-password#token="
            + token
            + "\nThis link can be used once. "
            "A new request replaces earlier reset links. "
            "Resetting ends all existing owner sessions; sign in again afterward. "
            "If you did not request this, you can ignore this message."
        )
        try:
            with smtplib.SMTP(
                settings.account_smtp_host,
                settings.account_smtp_port,
                timeout=settings.account_smtp_timeout,
            ) as smtp:
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException):
            LOG.warning("Owner recovery delivery failed; resend is available")
            return False
        return True
