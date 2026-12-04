"""Core poll operations shared by the web UI and the REST API."""

import logging
from datetime import timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import Participant, Poll, Slot, Vote, utcnow
from .schemas import PollCreate, VoteIn
from .tokens import new_token

log = logging.getLogger("pollen")


def public_url(poll: Poll) -> str:
    return f"{settings.base_url}/p/{poll.public_token}"


def admin_url(poll: Poll) -> str:
    return f"{settings.base_url}/a/{poll.admin_token}"


def create_poll(db: Session, data: PollCreate, api_key_id: int | None = None) -> Poll:
    poll = Poll(
        public_token=new_token(),
        admin_token=new_token(),
        title=data.title,
        description=data.description,
        timezone=data.timezone,
        notify_email=data.notify_email or None,
        webhook_url=data.webhook_url,
        api_key_id=api_key_id,
    )
    for s in data.slots:
        poll.slots.append(
            Slot(starts_at=s.starts_at.replace(tzinfo=None), duration_minutes=s.duration_minutes)
        )
    db.add(poll)
    db.commit()
    return poll


def get_poll_by_public(db: Session, token: str) -> Poll | None:
    return db.scalar(select(Poll).where(Poll.public_token == token))


def get_poll_by_admin(db: Session, token: str) -> Poll | None:
    return db.scalar(select(Poll).where(Poll.admin_token == token))


def add_vote(db: Session, poll: Poll, data: VoteIn) -> Participant:
    slot_ids = {s.id for s in poll.slots}
    participant = Participant(poll_id=poll.id, name=data.name.strip())
    for slot_id, answer in data.answers.items():
        if slot_id not in slot_ids:
            continue
        participant.votes.append(Vote(slot_id=slot_id, answer=answer))
    db.add(participant)
    db.commit()
    return participant


def finalize(db: Session, poll: Poll, slot_id: int) -> bool:
    if slot_id not in {s.id for s in poll.slots}:
        return False
    poll.final_slot_id = slot_id
    db.commit()
    return True


def delete_poll(db: Session, poll: Poll) -> None:
    db.delete(poll)
    db.commit()


def extend_poll(db: Session, poll: Poll) -> None:
    poll.expires_at = utcnow() + timedelta(days=settings.poll_ttl_days)
    db.commit()


def purge_expired(db: Session) -> int:
    """Data minimization: expired polls are deleted outright, votes and all."""
    expired = db.scalars(select(Poll).where(Poll.expires_at < utcnow())).all()
    for poll in expired:
        db.delete(poll)
    db.commit()
    return len(expired)


def serialize_poll(poll: Poll) -> dict:
    return {
        "title": poll.title,
        "description": poll.description,
        "timezone": poll.timezone,
        "public_url": public_url(poll),
        "slots": [
            {
                "id": s.id,
                "starts_at": s.starts_at.isoformat(),
                "duration_minutes": s.duration_minutes,
                "counts": s.counts(),
            }
            for s in poll.slots
        ],
        "participants": [
            {
                "id": p.id,
                "name": p.name,
                "answers": {v.slot_id: v.answer for v in p.votes},
            }
            for p in poll.participants
        ],
        "final_slot_id": poll.final_slot_id,
        "expires_at": poll.expires_at.isoformat(),
    }


async def fire_webhook(url: str, event: str, payload: dict) -> None:
    """Best-effort delivery; failures are logged, never raised."""
    try:
        async with httpx.AsyncClient(timeout=settings.webhook_timeout) as client:
            await client.post(url, json={"event": event, "poll": payload})
    except httpx.HTTPError as exc:
        log.warning("webhook delivery to %s failed: %s", url, exc)


def poll_ics(poll: Poll) -> str | None:
    """Minimal VCALENDAR for the finalized slot."""
    slot = poll.final_slot
    if slot is None:
        return None
    start = slot.starts_at
    end = start + timedelta(minutes=slot.duration_minutes or 60)
    fmt = "%Y%m%dT%H%M%S"
    summary = poll.title.replace("\n", " ")
    return "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//pollen//EN",
            "BEGIN:VEVENT",
            f"UID:{poll.public_token}@pollen",
            f"DTSTAMP:{utcnow().strftime(fmt)}Z",
            f"DTSTART:{start.strftime(fmt)}",
            f"DTEND:{end.strftime(fmt)}",
            f"SUMMARY:{summary}",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
