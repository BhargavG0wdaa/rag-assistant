"""
FastAPI routes for the chat feature (LLM completion).
Now supports two workflows:
  • Global chat  – query_rewriter → generator (with last-3-message memory)
  • KB chat      – [ingestion] → memory → rewriter → retrieval →
                   controller → style_selector → generator
"""

import json
from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse

from app.chat.schemas import ChatRequest, ChatResponse, FileUploadResponse
from app.chat.llm import chat_completion, chat_completion_stream
from app.chat.workflow import (
    run_global_chat, run_global_chat_stream,
    run_kb_chat, run_kb_chat_stream,
    save_temp_file,
)

chat_router = APIRouter(prefix="/chat", tags=["chat"])


# ── File upload (PDF) ─────────────────────────────────────────

@chat_router.post("/upload", response_model=FileUploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """Upload a PDF to be ingested with the next chat message."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    data = await file.read()
    file_id = await save_temp_file(data, file.filename)
    return FileUploadResponse(file_id=file_id, filename=file.filename)


# ── Non-streaming completion ──────────────────────────────────

@chat_router.post("/completions", response_model=ChatResponse)
async def create_chat_completion(body: ChatRequest):
    """
    Smart routing:
      • conversation_id + project_id → KB chat workflow
      • conversation_id only         → Global chat workflow
      • neither                      → Legacy direct LLM call
    """
    try:
        if body.conversation_id and body.project_id:
            # ── KB chat workflow ──
            attachments = (
                [a.model_dump() for a in body.attachments]
                if body.attachments else None
            )
            reply = await run_kb_chat(
                user_query=body.message,
                conversation_id=body.conversation_id,
                project_id=body.project_id,
                model_id=body.model_id,
                attachments=attachments,
            )
        elif body.conversation_id:
            # ── Global chat workflow ──
            reply = await run_global_chat(
                user_query=body.message,
                conversation_id=body.conversation_id,
                model_id=body.model_id,
            )
        else:
            # ── Legacy: direct LLM call ──
            reply = await chat_completion(
                model_id=body.model_id,
                user_message=body.message,
                history=body.history,
                system_prompt=body.system_prompt,
            )

        return ChatResponse(reply=reply, model_id=body.model_id)

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LLM error: {exc}")


# ── Streaming completion ──────────────────────────────────────

@chat_router.post("/completions/stream")
async def create_chat_completion_stream(body: ChatRequest):
    """
    Streaming variant — pre-processing nodes run internally, then the
    generator tokens are streamed as SSE frames.
    """

    async def event_generator():
        try:
            if body.conversation_id and body.project_id:
                attachments = (
                    [a.model_dump() for a in body.attachments]
                    if body.attachments else None
                )
                token_iter = run_kb_chat_stream(
                    user_query=body.message,
                    conversation_id=body.conversation_id,
                    project_id=body.project_id,
                    model_id=body.model_id,
                    attachments=attachments,
                )
            elif body.conversation_id:
                token_iter = run_global_chat_stream(
                    user_query=body.message,
                    conversation_id=body.conversation_id,
                    model_id=body.model_id,
                )
            else:
                token_iter = chat_completion_stream(
                    model_id=body.model_id,
                    user_message=body.message,
                    history=body.history,
                    system_prompt=body.system_prompt,
                )

            async for token in token_iter:
                yield f"data: {json.dumps({'token': token})}\n\n"
            yield "data: [DONE]\n\n"

        except ValueError as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'error': f'LLM error: {exc}'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@chat_router.get("/models")
async def list_models():
    """
    Return the list of available models so the frontend can stay in sync.
    """
    return [
        # Groq
        {"id": "groq/llama-3.3-70b-versatile",   "label": "Llama 3.3 70B",        "provider": "groq"},
        {"id": "groq/llama-3.1-8b-instant",      "label": "Llama 3.1 8B Instant", "provider": "groq"},
        {"id": "groq/gemma2-9b-it",              "label": "Gemma 2 9B",           "provider": "groq"},
        {"id": "groq/mixtral-8x7b-32768",        "label": "Mixtral 8x7B",         "provider": "groq"},
        # OpenAI
        {"id": "openai/gpt-4.1",                 "label": "GPT-4.1",              "provider": "openai"},
        {"id": "openai/gpt-4.1-mini",            "label": "GPT-4.1 Mini",         "provider": "openai"},
        {"id": "openai/gpt-4o",                  "label": "GPT-4o",               "provider": "openai"},
        {"id": "openai/gpt-4o-mini",             "label": "GPT-4o Mini",          "provider": "openai"},
        # Google Gemini
        {"id": "gemini/gemini-2.5-pro",          "label": "Gemini 2.5 Pro",       "provider": "gemini"},
        {"id": "gemini/gemini-2.5-flash",        "label": "Gemini 2.5 Flash",     "provider": "gemini"},
        {"id": "gemini/gemini-2.0-flash",        "label": "Gemini 2.0 Flash",     "provider": "gemini"},
        # Anthropic Claude
        {"id": "claude/claude-opus-4-8",         "label": "Claude Opus 4.8",      "provider": "claude"},
        {"id": "claude/claude-sonnet-4-6",       "label": "Claude Sonnet 4.6",    "provider": "claude"},
        {"id": "claude/claude-haiku-4-5",        "label": "Claude Haiku 4.5",     "provider": "claude"},
        # Sarvam AI
        {"id": "sarvam/sarvam-m",                "label": "Sarvam M",             "provider": "sarvam"},
    ]
