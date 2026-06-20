"""
Prompt Builder — constructs labelled context for the generator.

Instead of dumping all retrieved docs as a flat list, this module
groups them by origin (attachment vs. KB) and labels each source
so the LLM knows *where* information came from.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

import yaml


# ── Load constants directly (avoids circular import with workflow.py) ──

_TOTAL_TOKENS  = 8192
_CHARS_PER_TOK = 4
_HIST_RATIO    = 0.12
_CTX_RATIO     = 0.45

HISTORY_BUDGET_CHARS = int(_TOTAL_TOKENS * _HIST_RATIO * _CHARS_PER_TOK)
CONTEXT_BUDGET_CHARS = int(_TOTAL_TOKENS * _CTX_RATIO * _CHARS_PER_TOK)

_PROMPTS_DIR = Path(__file__).parent / "prompts"

def _load_prompt(name: str) -> dict:
    with open(_PROMPTS_DIR / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)

_GENERATOR = _load_prompt("generator_agent")


def build_generator_prompts(
    *,
    user_query: str,
    memory: List[Dict],
    retrieved_docs: Optional[List[Dict]] = None,
    depth: str = "detailed",
    fmt: str = "plain",
    styles: Optional[List[str]] = None,
) -> tuple[str, str]:
    """
    Build (system_prompt, user_prompt) for the final generator call.

    This replaces the old ``_build_generator_prompts`` when the smart
    retrieval pipeline is active.  The key difference is **labelled
    context sections** so the LLM knows where information came from.
    """
    cfg    = _GENERATOR
    styles = styles or ["professional"]

    depth_beh = cfg["depth_modes"].get(depth, {}).get("behavior", [])
    fmt_beh   = cfg["format_modes"].get(fmt, {}).get("behavior", [])

    style_lines: list[str] = []
    for s in styles:
        mode = (cfg.get("personalization_modes") or {}).get(s, {})
        for key in ("tone", "formatting", "collaboration"):
            if key in mode:
                style_lines.append(f"{s}/{key}: {', '.join(mode[key])}")

    # ── System prompt ───────────────────────────────────────────
    system = (
        f"You are {cfg['agent']['name']} ({cfg['agent']['role']}).\n"
        f"{cfg['objective']}\n\n"
        "Core rules:\n"
        + "\n".join(f"- {r}" for r in cfg["core_rules"])
        + f"\n\nDepth: {depth} → {', '.join(depth_beh)}"
        + f"\nFormat: {fmt} → {', '.join(fmt_beh)}"
        + "\nStyles:\n" + "\n".join(f"  - {l}" for l in style_lines)
    )

    # ── User prompt parts ───────────────────────────────────────
    parts: list[str] = []

    # Chat history (budget-limited)
    if memory:
        total = 0
        hist: list[str] = []
        for m in memory:
            snippet = f"Assistant: {m['content']}"
            if total + len(snippet) > HISTORY_BUDGET_CHARS:
                break
            hist.append(snippet)
            total += len(snippet)
        if hist:
            parts.append("Chat History:\n" + "\n".join(hist))

    # Retrieved context — split into labelled sections
    if retrieved_docs:
        attachment_docs = [
            d for d in retrieved_docs
            if d.get("metadata", {}).get("source_origin") == "chat_attachment"
        ]
        kb_docs = [
            d for d in retrieved_docs
            if d.get("metadata", {}).get("source_origin") != "chat_attachment"
        ]

        total = 0

        if attachment_docs:
            ctx: list[str] = []
            for i, doc in enumerate(attachment_docs):
                source_name = doc.get("metadata", {}).get("source_name", "attachment")
                chunk = (
                    f"[Attachment Source: {source_name}] "
                    f"(score: {doc['score']:.3f})\n{doc['text']}"
                )
                if total + len(chunk) > CONTEXT_BUDGET_CHARS:
                    break
                ctx.append(chunk)
                total += len(chunk)
            if ctx:
                parts.append(
                    "── Attached Documents ──\n" + "\n\n".join(ctx)
                )

        if kb_docs:
            ctx2: list[str] = []
            for i, doc in enumerate(kb_docs):
                source_name = doc.get("metadata", {}).get("source_name", "KB")
                chunk = (
                    f"[KB Source: {source_name}] "
                    f"(score: {doc['score']:.3f})\n{doc['text']}"
                )
                if total + len(chunk) > CONTEXT_BUDGET_CHARS:
                    break
                ctx2.append(chunk)
                total += len(chunk)
            if ctx2:
                parts.append(
                    "── Knowledge Base Documents ──\n" + "\n\n".join(ctx2)
                )

    parts.append(f"User Query: {user_query}")
    parts.append(
        "Generate a comprehensive response following the specified depth, "
        "format, and style.  Cite sources when possible."
    )

    return system, "\n\n".join(parts)
