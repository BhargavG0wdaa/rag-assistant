"""
Pydantic schemas for the chat feature.
"""

from pydantic import BaseModel
from typing import Optional, List


class Attachment(BaseModel):
    """A file or link attached to a chat message."""
    type: str                              # "link" or "pdf"
    url: Optional[str] = None             # for links
    file_id: Optional[str] = None         # for uploaded PDFs
    filename: Optional[str] = None        # original filename


class ChatRequest(BaseModel):
    """Body sent by the frontend when the user sends a chat message."""
    model_id: str                                     # e.g. "groq/llama-3.3-70b-versatile"
    message: str                                      # the new user message
    conversation_id: Optional[str] = None             # required for workflow mode
    project_id: Optional[str] = None                  # if set → KB chat; absent → global chat
    attachments: Optional[List[Attachment]] = None     # PDF / link attachments (KB chat only)
    # Legacy fields (still supported for backward compat)
    system_prompt: Optional[str] = None
    history: Optional[list[dict]] = None


class ChatResponse(BaseModel):
    """Non-streaming response returned to the frontend."""
    reply: str
    model_id: str


class FileUploadResponse(BaseModel):
    """Response after uploading a PDF for chat attachment."""
    file_id: str
    filename: str
