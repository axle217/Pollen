from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from .models import ANSWERS


class SlotIn(BaseModel):
    starts_at: datetime
    duration_minutes: int | None = Field(default=None, ge=1, le=24 * 60)


class PollCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    timezone: str = Field(default="UTC", max_length=64)
    slots: list[SlotIn] = Field(min_length=1, max_length=100)
    notify_email: str | None = Field(default=None, max_length=254)
    webhook_url: str | None = Field(default=None, max_length=500)

    @field_validator("webhook_url")
    @classmethod
    def webhook_must_be_http(cls, v):
        if v is not None and not v.startswith(("http://", "https://")):
            raise ValueError("webhook_url must be an http(s) URL")
        return v


class SlotOut(BaseModel):
    id: int
    starts_at: datetime
    duration_minutes: int | None
    counts: dict[str, int]


class ParticipantOut(BaseModel):
    id: int
    name: str
    answers: dict[int, str]  # slot_id -> yes/ifneedbe/no


class PollOut(BaseModel):
    title: str
    description: str
    timezone: str
    public_url: str
    slots: list[SlotOut]
    participants: list[ParticipantOut]
    final_slot_id: int | None
    expires_at: datetime


class PollCreated(PollOut):
    admin_url: str
    admin_token: str


class VoteIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    answers: dict[int, str]  # slot_id -> yes/ifneedbe/no

    @field_validator("answers")
    @classmethod
    def valid_answers(cls, v):
        for answer in v.values():
            if answer not in ANSWERS:
                raise ValueError(f"answers must be one of {ANSWERS}")
        return v


class FinalizeIn(BaseModel):
    slot_id: int
