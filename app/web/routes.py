"""Anonymous web UI. No accounts: possession of a link is the authorization."""

import time
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from .. import mail, service
from ..config import settings
from ..db import get_db
from ..models import ANSWERS, KeyRequest, Poll
from ..schemas import PollCreate, SlotIn, VoteIn

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
templates.env.globals["base_url"] = settings.base_url

# Simple in-memory per-IP limiter for anonymous writes (per process; put a
# reverse-proxy limiter in front for multi-worker deployments).
_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "?"
    now = time.monotonic()
    window = _hits[ip]
    while window and now - window[0] > 3600:
        window.popleft()
    if len(window) >= settings.rate_limit_per_hour:
        raise HTTPException(429, "Too many requests from this address; try again later.")
    window.append(now)


def _public_poll(db: Session, token: str) -> Poll:
    poll = service.get_poll_by_public(db, token)
    if poll is None:
        raise HTTPException(404, "This poll does not exist or has expired.")
    return poll


def _admin_poll(db: Session, token: str) -> Poll:
    poll = service.get_poll_by_admin(db, token)
    if poll is None:
        raise HTTPException(404, "This poll does not exist or has expired.")
    return poll


@router.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(request, "index.html", {})


@router.post("/create")
async def create(
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit),
):
    form = await request.form()
    title = str(form.get("title", "")).strip()
    slots = []
    for raw in form.getlist("slot"):
        raw = str(raw).strip()
        if not raw:
            continue
        try:
            slots.append(SlotIn(starts_at=datetime.fromisoformat(raw)))
        except ValueError:
            raise HTTPException(422, f"Invalid date/time: {raw}")
    if not title or not slots:
        raise HTTPException(422, "A title and at least one time option are required.")
    duration = str(form.get("duration", "")).strip()
    if duration.isdigit() and int(duration) > 0:
        for s in slots:
            s.duration_minutes = int(duration)
    data = PollCreate(
        title=title,
        description=str(form.get("description", "")).strip(),
        timezone=str(form.get("timezone", "UTC")).strip() or "UTC",
        slots=slots,
        notify_email=str(form.get("email", "")).strip() or None,
    )
    poll = service.create_poll(db, data)
    if poll.notify_email:
        background.add_task(mail.send_admin_link, poll)
    return RedirectResponse(f"/a/{poll.admin_token}?created=1", status_code=303)


@router.get("/p/{token}", response_class=HTMLResponse)
def view_poll(token: str, request: Request, db: Session = Depends(get_db)):
    poll = _public_poll(db, token)
    return templates.TemplateResponse(
        request, "poll.html", {"poll": poll, "answers": ANSWERS, "admin": False}
    )


@router.post("/p/{token}/vote")
async def vote(
    token: str,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit),
):
    poll = _public_poll(db, token)
    if poll.final_slot_id is not None:
        raise HTTPException(422, "This poll has been finalized; voting is closed.")
    form = await request.form()
    name = str(form.get("name", "")).strip()
    if not name:
        raise HTTPException(422, "Please enter your name.")
    answers = {}
    for slot in poll.slots:
        answer = str(form.get(f"slot_{slot.id}", "no"))
        answers[slot.id] = answer if answer in ANSWERS else "no"
    service.add_vote(db, poll, VoteIn(name=name, answers=answers))
    if poll.webhook_url:
        background.add_task(
            service.fire_webhook, poll.webhook_url, "vote.created", service.serialize_poll(poll)
        )
    return RedirectResponse(f"/p/{token}?voted=1", status_code=303)


@router.get("/a/{token}", response_class=HTMLResponse)
def admin(token: str, request: Request, db: Session = Depends(get_db)):
    poll = _admin_poll(db, token)
    return templates.TemplateResponse(
        request,
        "poll.html",
        {
            "poll": poll,
            "answers": ANSWERS,
            "admin": True,
            "share_url": service.public_url(poll),
            "admin_url": service.admin_url(poll),
            "created": request.query_params.get("created") == "1",
        },
    )


@router.post("/a/{token}/finalize")
async def finalize(
    token: str,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    poll = _admin_poll(db, token)
    form = await request.form()
    try:
        slot_id = int(str(form.get("slot_id", "")))
    except ValueError:
        raise HTTPException(422, "Invalid slot.")
    if not service.finalize(db, poll, slot_id):
        raise HTTPException(422, "Invalid slot.")
    if poll.notify_email:
        background.add_task(mail.send_finalized, poll)
    if poll.webhook_url:
        background.add_task(
            service.fire_webhook, poll.webhook_url, "poll.finalized", service.serialize_poll(poll)
        )
    return RedirectResponse(f"/a/{token}", status_code=303)


@router.post("/a/{token}/delete")
def delete(token: str, db: Session = Depends(get_db)):
    service.delete_poll(db, _admin_poll(db, token))
    return RedirectResponse("/?deleted=1", status_code=303)


@router.post("/a/{token}/extend")
def extend(token: str, db: Session = Depends(get_db)):
    service.extend_poll(db, _admin_poll(db, token))
    return RedirectResponse(f"/a/{token}", status_code=303)


@router.get("/p/{token}/event.ics")
def ics(token: str, db: Session = Depends(get_db)):
    poll = _public_poll(db, token)
    body = service.poll_ics(poll)
    if body is None:
        raise HTTPException(404, "Poll is not finalized yet.")
    return Response(
        body,
        media_type="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="event.ics"'},
    )


@router.get("/request-key", response_class=HTMLResponse)
def request_key_form(request: Request):
    return templates.TemplateResponse(request, "request_key.html", {"sent": False})


@router.post("/request-key", response_class=HTMLResponse)
def request_key(
    request: Request,
    email: str = Form(...),
    use_case: str = Form(...),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit),
):
    db.add(KeyRequest(email=email.strip()[:254], use_case=use_case.strip()[:5000]))
    db.commit()
    return templates.TemplateResponse(request, "request_key.html", {"sent": True})
