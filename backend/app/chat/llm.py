"""
LLM provider abstraction for the chat feature.
Completely separate from the RAG pipeline — used only for user chat.
"""

from __future__ import annotations

import os
from typing import AsyncIterator

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_core.language_models.chat_models import BaseChatModel

from app.config import (
    GROQ_API_KEY,
    SARVAM_API_KEY,
)

# ── Provider → factory mapping ─────────────────────────────────

def _require_key(provider: str, env_var: str, value: str | None) -> str:
    """Return the key or raise a clear error instead of a cryptic SDK one."""
    if not value:
        raise ValueError(
            f"No API key configured for '{provider}'. "
            f"Set {env_var} in backend/.env to use this model, "
            f"or choose a Groq model instead."
        )
    return value


def _make_groq(model_name: str) -> BaseChatModel:
    """Groq-hosted models via langchain-groq."""
    from langchain_groq import ChatGroq

    return ChatGroq(
        model=model_name,
        api_key=_require_key("groq", "GROQ_API_KEY", GROQ_API_KEY),
        temperature=0.7,
        max_tokens=4096,
        streaming=True,
    )


def _make_openai(model_name: str) -> BaseChatModel:
    """OpenAI models via langchain-openai."""
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=model_name,
        api_key=_require_key("openai", "OPENAI_API_KEY", os.getenv("OPENAI_API_KEY")),
        temperature=0.7,
        max_tokens=4096,
        streaming=True,
    )


def _make_gemini(model_name: str) -> BaseChatModel:
    """Google Gemini models via langchain-google-genai."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=_require_key("gemini", "GOOGLE_API_KEY", os.getenv("GOOGLE_API_KEY")),
        temperature=0.7,
        max_output_tokens=4096,
        convert_system_message_to_human=True,
    )


def _make_claude(model_name: str) -> BaseChatModel:
    """Anthropic Claude models via langchain-anthropic."""
    from langchain_anthropic import ChatAnthropic

    return ChatAnthropic(
        model=model_name,
        api_key=_require_key("claude", "ANTHROPIC_API_KEY", os.getenv("ANTHROPIC_API_KEY")),
        temperature=0.7,
        max_tokens=4096,
        streaming=True,
    )


def _make_sarvam(model_name: str) -> BaseChatModel:
    """
    Sarvam AI models.
    Sarvam exposes an OpenAI-compatible endpoint so we reuse ChatOpenAI
    pointed at their base URL.
    """
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=model_name,
        api_key=_require_key("sarvam", "SARVAM_API_KEY", SARVAM_API_KEY or os.getenv("SARVAM_API_KEY")),
        base_url="https://api.sarvam.ai/v1",
        temperature=0.7,
        max_tokens=4096,
        streaming=True,
    )


_PROVIDERS = {
    "groq":   _make_groq,
    "openai": _make_openai,
    "gemini": _make_gemini,
    "claude": _make_claude,
    "sarvam": _make_sarvam,
}


# ── Public helpers ──────────────────────────────────────────────

def get_chat_llm(model_id: str) -> BaseChatModel:
    """
    Resolve a model_id such as ``"groq/llama-3.3-70b-versatile"`` into
    a ready-to-use LangChain chat model instance.

    Raises ``ValueError`` if the provider prefix is unknown.
    """
    if "/" not in model_id:
        raise ValueError(
            f"model_id must be in '<provider>/<model>' format, got: {model_id}"
        )

    provider, model_name = model_id.split("/", 1)
    factory = _PROVIDERS.get(provider)
    if factory is None:
        raise ValueError(
            f"Unknown provider '{provider}'. "
            f"Supported: {', '.join(_PROVIDERS)}"
        )
    return factory(model_name)


async def chat_completion(
    model_id: str,
    user_message: str,
    history: list[dict] | None = None,
    system_prompt: str | None = None,
) -> str:
    """
    One-shot chat completion. Returns the full assistant reply as a string.
    """
    llm = get_chat_llm(model_id)

    messages = []
    if system_prompt:
        messages.append(SystemMessage(content=system_prompt))

    # Replay history
    for msg in (history or []):
        if msg["role"] == "user":
            messages.append(HumanMessage(content=msg["content"]))
        elif msg["role"] == "assistant":
            messages.append(AIMessage(content=msg["content"]))

    messages.append(HumanMessage(content=user_message))

    response = await llm.ainvoke(messages)
    return response.content


async def chat_completion_stream(
    model_id: str,
    user_message: str,
    history: list[dict] | None = None,
    system_prompt: str | None = None,
) -> AsyncIterator[str]:
    """
    Streaming chat completion. Yields text chunks as they arrive.
    """
    llm = get_chat_llm(model_id)

    messages = []
    if system_prompt:
        messages.append(SystemMessage(content=system_prompt))

    for msg in (history or []):
        if msg["role"] == "user":
            messages.append(HumanMessage(content=msg["content"]))
        elif msg["role"] == "assistant":
            messages.append(AIMessage(content=msg["content"]))

    messages.append(HumanMessage(content=user_message))

    async for chunk in llm.astream(messages):
        if chunk.content:
            yield chunk.content
