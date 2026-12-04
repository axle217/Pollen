from datetime import datetime, timedelta, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .config import settings
from .db import Base

ANSWERS = ("yes", "ifneedbe", "no")


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Poll(Base):
    __tablename__ = "polls"

    id: Mapped[int] = mapped_column(primary_key=True)
    public_token: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    admin_token: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    # Optional email, used only to send the admin link. Never shown publicly.
    notify_email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    # Optional callback for API-created polls: POSTed on vote and finalize.
    webhook_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    final_slot_id: Mapped[int | None] = mapped_column(nullable=True)
    api_key_id: Mapped[int | None] = mapped_column(ForeignKey("api_keys.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: utcnow() + timedelta(days=settings.poll_ttl_days)
    )

    slots: Mapped[list["Slot"]] = relationship(
        back_populates="poll", cascade="all, delete-orphan", order_by="Slot.starts_at"
    )
    participants: Mapped[list["Participant"]] = relationship(
        back_populates="poll", cascade="all, delete-orphan", order_by="Participant.id"
    )

    @property
    def final_slot(self) -> "Slot | None":
        if self.final_slot_id is None:
            return None
        return next((s for s in self.slots if s.id == self.final_slot_id), None)


class Slot(Base):
    __tablename__ = "slots"

    id: Mapped[int] = mapped_column(primary_key=True)
    poll_id: Mapped[int] = mapped_column(ForeignKey("polls.id", ondelete="CASCADE"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    duration_minutes: Mapped[int | None] = mapped_column(nullable=True)

    poll: Mapped[Poll] = relationship(back_populates="slots")
    votes: Mapped[list["Vote"]] = relationship(back_populates="slot", cascade="all, delete-orphan")

    def counts(self) -> dict[str, int]:
        c = {a: 0 for a in ANSWERS}
        for v in self.votes:
            c[v.answer] += 1
        return c


class Participant(Base):
    __tablename__ = "participants"

    id: Mapped[int] = mapped_column(primary_key=True)
    poll_id: Mapped[int] = mapped_column(ForeignKey("polls.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    poll: Mapped[Poll] = relationship(back_populates="participants")
    votes: Mapped[list["Vote"]] = relationship(
        back_populates="participant", cascade="all, delete-orphan"
    )

    def answer_for(self, slot_id: int) -> str:
        return next((v.answer for v in self.votes if v.slot_id == slot_id), "no")


class Vote(Base):
    __tablename__ = "votes"
    __table_args__ = (UniqueConstraint("participant_id", "slot_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    participant_id: Mapped[int] = mapped_column(
        ForeignKey("participants.id", ondelete="CASCADE"), index=True
    )
    slot_id: Mapped[int] = mapped_column(ForeignKey("slots.id", ondelete="CASCADE"), index=True)
    answer: Mapped[str] = mapped_column(String(10))

    participant: Mapped[Participant] = relationship(back_populates="votes")
    slot: Mapped[Slot] = relationship(back_populates="votes")


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    label: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(254))
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class KeyRequest(Base):
    __tablename__ = "key_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254))
    use_case: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/approved/rejected
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
