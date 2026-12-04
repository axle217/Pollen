"""Outgoing email. With no SMTP host configured, messages are logged instead
of sent, so development and small test deployments work without a mail server."""

import logging
import smtplib
from email.message import EmailMessage

from . import service
from .config import settings
from .models import Poll

log = logging.getLogger("pollen.mail")


def send(to: str, subject: str, body: str, ics: str | None = None) -> bool:
    msg = EmailMessage()
    msg["From"] = settings.mail_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    if ics is not None:
        msg.add_attachment(
            ics.encode(), maintype="text", subtype="calendar", filename="event.ics"
        )

    if not settings.smtp_host:
        log.info("SMTP not configured; would have sent to %s: %r\n%s", to, subject, body)
        return False
    try:
        if settings.smtp_security == "ssl":
            server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
        with server:
            if settings.smtp_security == "starttls":
                server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        # Email is best-effort: a mail outage must never break poll operations.
        log.warning("sending email to %s failed: %s", to, exc)
        return False


def send_admin_link(poll: Poll) -> None:
    if not poll.notify_email:
        return
    send(
        poll.notify_email,
        f"Your poll: {poll.title}",
        f"""Your poll "{poll.title}" is ready.

Share this link with participants (anyone with it can vote):
{service.public_url(poll)}

Keep this admin link to yourself (anyone with it controls the poll):
{service.admin_url(poll)}

The poll and all its answers are deleted automatically on {poll.expires_at:%Y-%m-%d}.
This is the only email we will send unprompted; your address is stored with the
poll and deleted with it.
""",
    )


def send_finalized(poll: Poll) -> None:
    if not poll.notify_email or poll.final_slot is None:
        return
    send(
        poll.notify_email,
        f"Final date picked: {poll.title}",
        f"""The final date for "{poll.title}" is set:

{poll.final_slot.starts_at:%A %d %B %Y, %H:%M} ({poll.timezone})

The attached event.ics adds it to any calendar. Participants can download it
from the poll page too:
{service.public_url(poll)}
""",
        ics=service.poll_ics(poll),
    )
