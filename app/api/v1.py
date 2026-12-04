"""REST API v1. Every endpoint requires an API key (see /request-key)."""

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import mail, service
from ..db import get_db
from ..models import ApiKey, Poll
from ..schemas import FinalizeIn, PollCreate, PollCreated, PollOut, VoteIn
from ..tokens import hash_key

router = APIRouter(prefix="/api/v1", tags=["polls"])


def require_api_key(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> ApiKey:
    key = x_api_key
    if key is None and authorization and authorization.lower().startswith("bearer "):
        key = authorization[7:].strip()
    if not key:
        raise HTTPException(401, "Missing API key. Pass 'Authorization: Bearer <key>'.")
    found = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(key), ApiKey.active))
    if found is None:
        raise HTTPException(401, "Invalid or revoked API key.")
    return found


def _get_poll(db: Session, token: str) -> Poll:
    poll = service.get_poll_by_public(db, token)
    if poll is None:
        raise HTTPException(404, "Poll not found.")
    return poll


def _get_admin_poll(db: Session, admin_token: str) -> Poll:
    poll = service.get_poll_by_admin(db, admin_token)
    if poll is None:
        raise HTTPException(404, "Poll not found (admin token required).")
    return poll


@router.post("/polls", response_model=PollCreated, status_code=201)
def create_poll(
    data: PollCreate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    api_key: ApiKey = Depends(require_api_key),
):
    poll = service.create_poll(db, data, api_key_id=api_key.id)
    if poll.notify_email:
        background.add_task(mail.send_admin_link, poll)
    return {
        **service.serialize_poll(poll),
        "admin_url": service.admin_url(poll),
        "admin_token": poll.admin_token,
    }


@router.get("/polls/{token}", response_model=PollOut)
def get_poll(
    token: str,
    db: Session = Depends(get_db),
    api_key: ApiKey = Depends(require_api_key),
):
    return service.serialize_poll(_get_poll(db, token))


@router.post("/polls/{token}/votes", response_model=PollOut, status_code=201)
def vote(
    token: str,
    data: VoteIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    api_key: ApiKey = Depends(require_api_key),
):
    poll = _get_poll(db, token)
    service.add_vote(db, poll, data)
    if poll.webhook_url:
        background.add_task(
            service.fire_webhook, poll.webhook_url, "vote.created", service.serialize_poll(poll)
        )
    return service.serialize_poll(poll)


@router.post("/polls/{admin_token}/finalize", response_model=PollOut)
def finalize(
    admin_token: str,
    data: FinalizeIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    api_key: ApiKey = Depends(require_api_key),
):
    poll = _get_admin_poll(db, admin_token)
    if not service.finalize(db, poll, data.slot_id):
        raise HTTPException(422, "slot_id does not belong to this poll.")
    if poll.notify_email:
        background.add_task(mail.send_finalized, poll)
    if poll.webhook_url:
        background.add_task(
            service.fire_webhook, poll.webhook_url, "poll.finalized", service.serialize_poll(poll)
        )
    return service.serialize_poll(poll)


@router.delete("/polls/{admin_token}", status_code=204)
def delete_poll(
    admin_token: str,
    db: Session = Depends(get_db),
    api_key: ApiKey = Depends(require_api_key),
):
    service.delete_poll(db, _get_admin_poll(db, admin_token))
