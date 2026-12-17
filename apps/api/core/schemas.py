import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr

from db.models import MessageSender, TicketStatus, UserRole


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: UserRole
    class Config:
        from_attributes = True


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class TicketCreate(BaseModel):
    subject: str
    body: str


class MessageOut(BaseModel):
    id: uuid.UUID
    sender_type: MessageSender
    content: str
    meta: dict | None
    created_at: datetime
    class Config:
        from_attributes = True


class TicketOut(BaseModel):
    id: uuid.UUID
    subject: str
    body: str
    category: str | None
    urgency: str | None
    sentiment: str | None
    status: TicketStatus
    created_at: datetime
    updated_at: datetime
    class Config:
        from_attributes = True


class TicketDetailOut(TicketOut):
    messages: list[MessageOut] = []


class EscalationOut(BaseModel):
    id: uuid.UUID
    ticket_id: uuid.UUID
    reason: str
    status: str
    draft_response: str
    draft_confidence: float | None
    sources: list | None
    created_at: datetime
    ticket_subject: str
    ticket_body: str
    ticket_category: str | None
    class Config:
        from_attributes = True


class HumanReviewCreate(BaseModel):
    action: Literal["approve", "edit", "reject"]
    final_response: str | None = None
    notes: str | None = None


class HumanReviewOut(BaseModel):
    id: uuid.UUID
    escalation_id: uuid.UUID
    action: str
    final_response: str | None
    notes: str | None
    created_at: datetime
    class Config:
        from_attributes = True
