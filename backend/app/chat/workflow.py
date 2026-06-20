"""
Chat Workflow Engine — powered by two LangGraph StateGraphs.

Graph 1 — Global Chat:
    memory_node → query_rewriter_node → generator_node

Graph 2 — KB Chat:
    ingestion_node → memory_node → query_rewriter_node → retrieval_node →
    controller_node → style_selector_node → generator_node

Token budget (KB chat generator):
  - Chat history     : 10-15 %
  - Retrieved content: 40-50 %
  - Response         : 40-50 %
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import uuid
import tempfile
from pathlib import Path
from typing import AsyncIterator, Dict, List, Optional, TypedDict, Annotated

import yaml
import aiomysql
import fitz  # PyMuPDF

from langgraph.graph import StateGraph, START, END
from langchain_core.messages import SystemMessage, HumanMessage

from app.chat.llm import get_chat_llm
from app.chat.metadata import build_chunk_metadata
from app.chat.query_analyzer import analyse_query, QueryAnalysis
from app.chat.smart_retriever import smart_retrieve
from app.chat.prompt_builder import build_generator_prompts
from app.db.database import get_db_pool
from app.pipeline.services import (
    get_embedding_service,
    get_pinecone,
    get_tavily,
)


# ═══════════════════════════════════════════════════════════════
#  PROMPT LOADING
# ═══════════════════════════════════════════════════════════════

_PROMPTS_DIR = Path(__file__).parent / "prompts"


def _load_prompt(name: str) -> dict:
    with open(_PROMPTS_DIR / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


_QUERY_REWRITER = _load_prompt("query_rewritter_agent")
_GENERATOR      = _load_prompt("generator_agent")
_CONTROLLER     = _load_prompt("controller_agent")
_STYLE_SELECTOR = _load_prompt("style_selector_agent")


# ═══════════════════════════════════════════════════════════════
#  TOKEN-BUDGET CONSTANTS
# ═══════════════════════════════════════════════════════════════

_TOTAL_TOKENS  = 8192
_CHARS_PER_TOK = 4
_HIST_RATIO    = 0.12   # 10-15 %
_CTX_RATIO     = 0.45   # 40-50 %
_RESP_RATIO    = 0.43   # 40-50 %

HISTORY_BUDGET_CHARS = int(_TOTAL_TOKENS * _HIST_RATIO * _CHARS_PER_TOK)
CONTEXT_BUDGET_CHARS = int(_TOTAL_TOKENS * _CTX_RATIO * _CHARS_PER_TOK)
RESPONSE_MAX_TOKENS  = int(_TOTAL_TOKENS * _RESP_RATIO)


# ═══════════════════════════════════════════════════════════════
#  TEMPORARY FILE STORAGE (PDF UPLOADS)
# ═══════════════════════════════════════════════════════════════

TEMP_UPLOAD_DIR = Path(tempfile.gettempdir()) / "rag_chat_uploads"
TEMP_UPLOAD_DIR.mkdir(exist_ok=True)


async def save_temp_file(data: bytes, filename: str) -> str:
    """Save uploaded bytes and return a short file_id."""
    file_id = uuid.uuid4().hex[:12]
    ext = Path(filename).suffix
    dest = TEMP_UPLOAD_DIR / f"{file_id}{ext}"
    await asyncio.to_thread(dest.write_bytes, data)
    return file_id


def _get_temp_path(file_id: str) -> Optional[Path]:
    for p in TEMP_UPLOAD_DIR.iterdir():
        if p.stem == file_id:
            return p
    return None


# ═══════════════════════════════════════════════════════════════
#  STATE SCHEMAS
# ═══════════════════════════════════════════════════════════════

class GlobalChatState(TypedDict):
    """State flowing through the Global Chat LangGraph."""
    # ── inputs (set at invocation) ──
    user_query: str
    conversation_id: str
    model_id: str
    # ── filled by nodes ──
    memory: List[Dict]
    rewritten_query: str
    intent_type: str
    keywords_added: List[str]
    response: str


class KBChatState(TypedDict):
    """State flowing through the KB Chat LangGraph."""
    # ── inputs (set at invocation) ──
    user_query: str
    conversation_id: str
    project_id: str
    model_id: str
    attachments: Optional[List[Dict]]
    # ── filled by nodes ──
    ingestion_done: bool
    attachment_ids: List[str]
    memory: List[Dict]
    rewritten_query: str
    intent_type: str
    keywords_added: List[str]
    # ── query analysis (source refs) ──
    query_analysis: Optional[QueryAnalysis]
    # ── retrieval ──
    retrieved_docs: List[Dict]
    # ── controller / style ──
    depth: str
    format: str
    confidence: str
    styles: List[str]
    response: str


# ═══════════════════════════════════════════════════════════════
#  SHARED HELPERS (extraction, prompts, JSON parsing)
# ═══════════════════════════════════════════════════════════════

def _parse_json(text: str, fallback: dict) -> dict:
    """Best-effort JSON extraction from LLM output."""
    try:
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]
        return json.loads(text.strip())
    except Exception:
        return fallback


async def _extract_web(url: str) -> str:
    """Extract content from a web URL via Tavily."""
    tavily = get_tavily()
    if not tavily:
        return ""
    result = await asyncio.to_thread(tavily.extract, [url])
    results = result.get("results", [])
    return results[0].get("raw_content", "") if results else ""


async def _extract_pdf(file_id: str) -> str:
    """Extract text from a temporarily-uploaded PDF."""
    path = _get_temp_path(file_id)
    if not path or not path.exists():
        return ""

    def _read() -> str:
        doc = fitz.open(str(path))
        parts = [pg.get_text("text") for pg in doc if pg.get_text("text").strip()]
        doc.close()
        return "\n\n".join(parts)

    return await asyncio.to_thread(_read)


def _build_generator_prompts(
    user_query: str,
    memory: List[Dict],
    retrieved_context: Optional[List[Dict]] = None,
    depth: str = "detailed",
    fmt: str = "plain",
    styles: Optional[List[str]] = None,
) -> tuple[str, str]:
    """Return (system_prompt, user_prompt) for the generator LLM call."""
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

    system = (
        f"You are {cfg['agent']['name']} ({cfg['agent']['role']}).\n"
        f"{cfg['objective']}\n\n"
        "Core rules:\n"
        + "\n".join(f"- {r}" for r in cfg["core_rules"])
        + f"\n\nDepth: {depth} → {', '.join(depth_beh)}"
        + f"\nFormat: {fmt} → {', '.join(fmt_beh)}"
        + "\nStyles:\n" + "\n".join(f"  - {l}" for l in style_lines)
    )

    parts: list[str] = []

    # chat history (budget-limited)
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

    # retrieved context (budget-limited)
    if retrieved_context:
        total = 0
        ctx: list[str] = []
        for i, doc in enumerate(retrieved_context):
            chunk = f"[Source {i+1}] (score: {doc['score']:.3f})\n{doc['text']}"
            if total + len(chunk) > CONTEXT_BUDGET_CHARS:
                break
            ctx.append(chunk)
            total += len(chunk)
        if ctx:
            parts.append("Retrieved Context:\n" + "\n\n".join(ctx))

    parts.append(f"User Query: {user_query}")
    parts.append(
        "Generate a comprehensive response following the specified depth, format, and style."
    )

    return system, "\n\n".join(parts)


# ═══════════════════════════════════════════════════════════════
#  NODE FUNCTIONS — GLOBAL CHAT GRAPH
# ═══════════════════════════════════════════════════════════════

async def global_memory_node(state: GlobalChatState) -> dict:
    """Fetch last 3 assistant messages from global_messages table."""
    pool = get_db_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT role, content FROM global_messages "
                "WHERE global_conversation_id = %s AND role = 'assistant' "
                "ORDER BY created_at DESC LIMIT 3",
                (state["conversation_id"],),
            )
            rows = await cur.fetchall()
    rows = list(rows)
    rows.reverse()
    return {"memory": [dict(r) for r in rows]}


async def global_query_rewriter_node(state: GlobalChatState) -> dict:
    """Rewrite query using query_rewriter prompt + memory."""
    cfg = _QUERY_REWRITER
    system = (
        f"You are {cfg['agent']['name']} ({cfg['agent']['role']}).\n"
        f"{cfg['instructions']['objective']}\n\n"
        "Rules:\n"
        + "\n".join(f"- {r}" for r in cfg["instructions"]["rules"])
        + "\n\nRewrite strategy:\n"
        + "\n".join(f"- {s}" for s in cfg["instructions"]["rewrite_strategy"])
        + "\n\nReturn valid JSON only: "
        '{"rewritten_query": "...", "intent_type": "...", "keywords_added": [...]}'
    )

    mem_text = ""
    if state.get("memory"):
        mem_text = "Recent assistant responses:\n" + "\n".join(
            f"- {m['content'][:400]}" for m in state["memory"]
        )

    user_prompt = (
        f"{mem_text}\n\nUser Query: {state['user_query']}\n\n"
        "Rewrite the query. Return JSON only."
    )

    llm  = get_chat_llm(state["model_id"])
    resp = await llm.ainvoke([
        SystemMessage(content=system),
        HumanMessage(content=user_prompt),
    ])
    result = _parse_json(
        resp.content,
        {"rewritten_query": state["user_query"], "intent_type": "general", "keywords_added": []},
    )
    return {
        "rewritten_query": result["rewritten_query"],
        "intent_type":     result.get("intent_type", "general"),
        "keywords_added":  result.get("keywords_added", []),
    }


async def global_generator_node(state: GlobalChatState) -> dict:
    """Generate the final response (global — no retrieved context)."""
    system, user_prompt = _build_generator_prompts(
        user_query=state["rewritten_query"],
        memory=state.get("memory", []),
    )
    llm  = get_chat_llm(state["model_id"])
    resp = await llm.ainvoke([
        SystemMessage(content=system),
        HumanMessage(content=user_prompt),
    ])
    return {"response": resp.content}


# ═══════════════════════════════════════════════════════════════
#  NODE FUNCTIONS — KB CHAT GRAPH
# ═══════════════════════════════════════════════════════════════


async def kb_ingestion_node(state: KBChatState) -> dict:
    """If attachments exist, extract → chunk → embed → upsert into Pinecone.

    Now uses ``build_chunk_metadata`` to store rich, filterable metadata
    (source_origin, source_name_lower, attachment_id, etc.) and tracks
    attachment IDs for the smart retriever.
    """
    attachments = state.get("attachments") or []
    if not attachments:
        return {"ingestion_done": True, "attachment_ids": []}

    from app.pipeline.nodes.chunking import MarkdownChunker

    embedding_svc = get_embedding_service()
    pinecone_svc  = get_pinecone()
    chunker       = MarkdownChunker()
    project_id    = state["project_id"]
    collected_att_ids: List[str] = []

    if not pinecone_svc or not embedding_svc:
        print("⚠️  Pinecone or embedding service unavailable — skipping ingestion")
        return {"ingestion_done": False, "attachment_ids": []}

    for att in attachments:
        try:
            if att.get("type") == "link":
                content    = await _extract_web(att["url"])
                source_url = att["url"]
            elif att.get("type") == "pdf":
                content    = await _extract_pdf(att["file_id"])
                source_url = f"pdf://{att.get('filename', att['file_id'])}"
            else:
                continue

            if not content or len(content.strip()) < 20:
                continue

            # Build rich metadata using the new helper
            att_id = att.get("file_id") or hashlib.md5(source_url.encode()).hexdigest()[:12]
            collected_att_ids.append(att_id)

            base_meta = build_chunk_metadata(
                source_url=source_url,
                source_type=att["type"],
                source_origin="chat_attachment",
                attachment_id=att_id,
            )

            chunks = chunker.chunk(content, base_metadata=base_meta)
            url_hash = base_meta["url_hash"]
            for i, c in enumerate(chunks):
                c["chunk_id"] = f"{url_hash}_chunk_{i}"

            texts      = [c["text"] for c in chunks]
            embeddings = await asyncio.to_thread(embedding_svc.embed, texts, 32)

            vectors = [
                {
                    "id":       c["chunk_id"],
                    "values":   emb,
                    "metadata": {**c.get("metadata", {}), "text": c["text"][:1000]},
                }
                for c, emb in zip(chunks, embeddings)
            ]
            await asyncio.to_thread(
                pinecone_svc.upsert_vectors, vectors, project_id, 100,
            )
            print(f"✅ Ingested {len(vectors)} chunks for {source_url}")

        except Exception as exc:
            print(f"⚠️  Ingestion error ({att}): {exc}")

    return {"ingestion_done": True, "attachment_ids": collected_att_ids}


async def kb_memory_node(state: KBChatState) -> dict:
    """Fetch last 3 assistant messages from project messages table."""
    pool = get_db_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT role, content FROM messages "
                "WHERE conversation_id = %s AND role = 'assistant' "
                "ORDER BY created_at DESC LIMIT 3",
                (state["conversation_id"],),
            )
            rows = await cur.fetchall()
    rows = list(rows)
    rows.reverse()
    return {"memory": [dict(r) for r in rows]}


async def kb_query_rewriter_node(state: KBChatState) -> dict:
    """Rewrite query using query_rewriter prompt + memory."""
    cfg = _QUERY_REWRITER
    system = (
        f"You are {cfg['agent']['name']} ({cfg['agent']['role']}).\n"
        f"{cfg['instructions']['objective']}\n\n"
        "Rules:\n"
        + "\n".join(f"- {r}" for r in cfg["instructions"]["rules"])
        + "\n\nRewrite strategy:\n"
        + "\n".join(f"- {s}" for s in cfg["instructions"]["rewrite_strategy"])
        + "\n\nReturn valid JSON only: "
        '{"rewritten_query": "...", "intent_type": "...", "keywords_added": [...]}'
    )

    mem_text = ""
    if state.get("memory"):
        mem_text = "Recent assistant responses:\n" + "\n".join(
            f"- {m['content'][:400]}" for m in state["memory"]
        )

    user_prompt = (
        f"{mem_text}\n\nUser Query: {state['user_query']}\n\n"
        "Rewrite the query. Return JSON only."
    )

    llm  = get_chat_llm(state["model_id"])
    resp = await llm.ainvoke([
        SystemMessage(content=system),
        HumanMessage(content=user_prompt),
    ])
    result = _parse_json(
        resp.content,
        {"rewritten_query": state["user_query"], "intent_type": "general", "keywords_added": []},
    )
    return {
        "rewritten_query": result["rewritten_query"],
        "intent_type":     result.get("intent_type", "general"),
        "keywords_added":  result.get("keywords_added", []),
    }


async def kb_query_analysis_node(state: KBChatState) -> dict:
    """Analyse the rewritten query for explicit source references."""
    analysis = analyse_query(state["rewritten_query"])
    if analysis.has_source_refs:
        print(
            f"🔍 Query references — files: {analysis.filenames}, "
            f"urls: {analysis.urls}, domains: {analysis.domains}"
        )
    return {"query_analysis": analysis}


async def kb_smart_retrieval_node(state: KBChatState) -> dict:
    """Triple retrieval: attachment lane + source-ref lane + broad KB lane."""
    analysis = state.get("query_analysis")
    if analysis is None:
        analysis = analyse_query(state["rewritten_query"])

    attachment_ids = state.get("attachment_ids") or []

    docs = await smart_retrieve(
        query=state["rewritten_query"],
        project_id=state["project_id"],
        analysis=analysis,
        attachment_ids=attachment_ids if attachment_ids else None,
        top_k=10,
    )
    docs.sort(key=lambda d: d["score"], reverse=True)
    return {"retrieved_docs": docs}


async def kb_controller_node(state: KBChatState) -> dict:
    """Decide depth (short/detailed) and format (plain/code/table/hybrid)."""
    cfg = _CONTROLLER
    system = (
        f"You are {cfg['agent']['name']} ({cfg['agent']['role']}).\n"
        f"{cfg['objective']}\n\n"
        "Rules:\n" + "\n".join(f"- {r}" for r in cfg["rules"])
        + "\n\nReturn valid JSON only: "
        '{"depth": "short|detailed", "format": "plain|code|table|hybrid", "confidence": "high|medium|low"}'
    )

    docs = state.get("retrieved_docs", [])
    ctx_summary = " | ".join(d["text"][:200] for d in docs[:3])

    user_prompt = (
        f"User Query: {state['rewritten_query']}\n\n"
        f"Retrieved Context Summary:\n{ctx_summary[:600]}\n\n"
        "Return JSON only."
    )

    llm  = get_chat_llm(state["model_id"])
    resp = await llm.ainvoke([
        SystemMessage(content=system),
        HumanMessage(content=user_prompt),
    ])
    result = _parse_json(
        resp.content,
        {"depth": "detailed", "format": "plain", "confidence": "medium"},
    )
    return {
        "depth":      result.get("depth", "detailed"),
        "format":     result.get("format", "hybrid"),
        "confidence": result.get("confidence", "medium"),
    }


async def kb_style_selector_node(state: KBChatState) -> dict:
    """Select personalisation styles (always includes 'professional')."""
    cfg = _STYLE_SELECTOR
    system = (
        f"You are {cfg['agent']['name']} ({cfg['agent']['role']}).\n"
        f"{cfg['objective']}\n\n"
        "Rules:\n" + "\n".join(f"- {r}" for r in cfg["rules"])
        + f"\n\nAvailable styles: {list(cfg['style_definitions'].keys())}\n\n"
        'Return valid JSON only: {"styles": ["...", ...]}'
    )
    user_prompt = (
        f"User Query: {state['rewritten_query']}\n"
        f"Depth: {state.get('depth', 'detailed')}\n"
        f"Format: {state.get('format', 'plain')}\n\n"
        "Return JSON only."
    )

    llm  = get_chat_llm(state["model_id"])
    resp = await llm.ainvoke([
        SystemMessage(content=system),
        HumanMessage(content=user_prompt),
    ])
    result = _parse_json(resp.content, {"styles": ["professional"]})
    return {"styles": result.get("styles", ["professional"])}


async def kb_generator_node(state: KBChatState) -> dict:
    """Generate the final response using retrieved context + controller decisions."""
    system, user_prompt = build_generator_prompts(
        user_query=state["rewritten_query"],
        memory=state.get("memory", []),
        retrieved_docs=state.get("retrieved_docs"),
        depth=state.get("depth", "detailed"),
        fmt=state.get("format", "plain"),
        styles=state.get("styles"),
    )
    llm  = get_chat_llm(state["model_id"])
    resp = await llm.ainvoke([
        SystemMessage(content=system),
        HumanMessage(content=user_prompt),
    ])
    return {"response": resp.content}


# ═══════════════════════════════════════════════════════════════
#  GRAPH BUILDERS
# ═══════════════════════════════════════════════════════════════

def _build_global_chat_graph() -> StateGraph:
    """
    Global Chat Graph:
      START → memory_node → query_rewriter_node → generator_node → END
    """
    g = StateGraph(GlobalChatState)

    g.add_node("memory_node",         global_memory_node)
    g.add_node("query_rewriter_node", global_query_rewriter_node)
    g.add_node("generator_node",      global_generator_node)

    g.add_edge(START,                 "memory_node")
    g.add_edge("memory_node",         "query_rewriter_node")
    g.add_edge("query_rewriter_node", "generator_node")
    g.add_edge("generator_node",      END)

    return g


def _build_kb_chat_graph() -> StateGraph:
    """
    KB Chat Graph (with smart retrieval):
      START → ingestion_node → memory_node → query_rewriter_node →
      query_analysis_node → smart_retrieval_node →
      controller_node → style_selector_node → generator_node → END
    """
    g = StateGraph(KBChatState)

    g.add_node("ingestion_node",        kb_ingestion_node)
    g.add_node("memory_node",           kb_memory_node)
    g.add_node("query_rewriter_node",   kb_query_rewriter_node)
    g.add_node("query_analysis_node",   kb_query_analysis_node)
    g.add_node("smart_retrieval_node",  kb_smart_retrieval_node)
    g.add_node("controller_node",       kb_controller_node)
    g.add_node("style_selector_node",   kb_style_selector_node)
    g.add_node("generator_node",        kb_generator_node)

    g.add_edge(START,                    "ingestion_node")
    g.add_edge("ingestion_node",         "memory_node")
    g.add_edge("memory_node",            "query_rewriter_node")
    g.add_edge("query_rewriter_node",    "query_analysis_node")
    g.add_edge("query_analysis_node",    "smart_retrieval_node")
    g.add_edge("smart_retrieval_node",   "controller_node")
    g.add_edge("controller_node",        "style_selector_node")
    g.add_edge("style_selector_node",    "generator_node")
    g.add_edge("generator_node",         END)

    return g


# ── Compiled singletons ────────────────────────────────────────

_global_chat_app = None
_kb_chat_app     = None


def get_global_chat_app():
    """Compile and cache the Global Chat LangGraph."""
    global _global_chat_app
    if _global_chat_app is None:
        _global_chat_app = _build_global_chat_graph().compile()
        print("✅ Global Chat LangGraph compiled")
    return _global_chat_app


def get_kb_chat_app():
    """Compile and cache the KB Chat LangGraph."""
    global _kb_chat_app
    if _kb_chat_app is None:
        _kb_chat_app = _build_kb_chat_graph().compile()
        print("✅ KB Chat LangGraph compiled (smart retrieval + relevance gate)")
    return _kb_chat_app


# ═══════════════════════════════════════════════════════════════
#  PUBLIC ORCHESTRATORS  (called by routes.py)
# ═══════════════════════════════════════════════════════════════

async def run_global_chat(
    user_query: str,
    conversation_id: str,
    model_id: str,
) -> str:
    """Run the Global Chat LangGraph and return the final response."""
    app   = get_global_chat_app()
    state = await app.ainvoke({
        "user_query":      user_query,
        "conversation_id": conversation_id,
        "model_id":        model_id,
    })
    return state["response"]


async def run_global_chat_stream(
    user_query: str,
    conversation_id: str,
    model_id: str,
) -> AsyncIterator[str]:
    """
    Streaming global chat — run the graph up to generator_node,
    then stream the generator tokens.
    """
    app = get_global_chat_app()

    # Run the full graph to get all intermediate state
    final_state = await app.ainvoke({
        "user_query":      user_query,
        "conversation_id": conversation_id,
        "model_id":        model_id,
    })

    # For streaming, we rebuild generator call with the computed state
    # and stream tokens instead
    system, user_prompt = _build_generator_prompts(
        user_query=final_state["rewritten_query"],
        memory=final_state.get("memory", []),
    )
    llm = get_chat_llm(model_id)
    async for chunk in llm.astream([
        SystemMessage(content=system),
        HumanMessage(content=user_prompt),
    ]):
        if chunk.content:
            yield chunk.content


async def run_kb_chat(
    user_query: str,
    conversation_id: str,
    project_id: str,
    model_id: str,
    attachments: Optional[List[Dict]] = None,
) -> str:
    """Run the KB Chat LangGraph and return the final response."""
    app   = get_kb_chat_app()
    state = await app.ainvoke({
        "user_query":      user_query,
        "conversation_id": conversation_id,
        "project_id":      project_id,
        "model_id":        model_id,
        "attachments":     attachments,
    })
    return state["response"]


async def run_kb_chat_stream(
    user_query: str,
    conversation_id: str,
    project_id: str,
    model_id: str,
    attachments: Optional[List[Dict]] = None,
) -> AsyncIterator[str]:
    """
    Streaming KB chat — run the full graph first (ingestion through
    style_selector), then stream the generator tokens.
    """
    app = get_kb_chat_app()

    final_state = await app.ainvoke({
        "user_query":      user_query,
        "conversation_id": conversation_id,
        "project_id":      project_id,
        "model_id":        model_id,
        "attachments":     attachments,
    })

    system, user_prompt = build_generator_prompts(
        user_query=final_state["rewritten_query"],
        memory=final_state.get("memory", []),
        retrieved_docs=final_state.get("retrieved_docs"),
        depth=final_state.get("depth", "detailed"),
        fmt=final_state.get("format", "plain"),
        styles=final_state.get("styles"),
    )
    llm = get_chat_llm(model_id)
    async for chunk in llm.astream([
        SystemMessage(content=system),
        HumanMessage(content=user_prompt),
    ]):
        if chunk.content:
            yield chunk.content
