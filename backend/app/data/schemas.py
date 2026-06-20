"""
Pydantic schemas for projects, conversations and messages.
"""

from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime


# ── Projects ──────────────────────────────────────────────────

class CreateProjectRequest(BaseModel):
    name: str


class UpdateProjectRequest(BaseModel):
    name: str


class ProjectOut(BaseModel):
    id: str
    user_id: int
    name: str
    kb: int
    created_at: datetime


# ── Conversations ─────────────────────────────────────────────

class CreateConversationRequest(BaseModel):
    title: str = "New Chat"


class ConversationOut(BaseModel):
    id: str
    project_id: str
    title: str
    created_at: datetime
    updated_at: datetime


# ── Messages ──────────────────────────────────────────────────

class CreateMessageRequest(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class MessageOut(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    created_at: datetime


# ── Global Conversations ──────────────────────────────────────

class CreateGlobalConversationRequest(BaseModel):
    title: str = "New Chat"


class GlobalConversationOut(BaseModel):
    id: str
    user_id: int
    title: str
    created_at: datetime
    updated_at: datetime


# ── Global Messages ───────────────────────────────────────────

class GlobalMessageOut(BaseModel):
    id: str
    conversation_id: str  # Alias for compatibility with frontend MessageOut
    role: str
    content: str
    created_at: datetime
