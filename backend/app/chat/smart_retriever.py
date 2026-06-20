"""
Smart Retriever — triple-query with weighted merge.

Three retrieval lanes
---------------------
1. **Attachment lane**  – metadata filter ``source_origin == "chat_attachment"``
   and optionally scoped to current attachment IDs.
   Weight: 0.40

2. **Source-reference lane**  – metadata filter on filenames / domains the user
   explicitly mentioned (extracted by ``query_analyzer``).  Skipped when the
   user didn't mention any source.
   Weight: 0.35

3. **Broad KB lane**  – full namespace, no filter (existing behaviour).
   Weight: 0.25  (bumped to 0.60 when lanes 1 or 2 are empty)

Results are de-duplicated by vector ID and the best score wins.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

from app.chat.query_analyzer import QueryAnalysis
from app.pipeline.services import get_embedding_service, get_pinecone


# ── Weight configuration ────────────────────────────────────────

W_ATTACHMENT = 0.40
W_SOURCE_REF = 0.35
W_BROAD      = 0.25

# When a lane is empty we redistribute its weight equally to the others
# The logic below handles that dynamically.


def _weighted_merge(
    lanes: List[tuple[float, List[Dict]]],
) -> List[Dict]:
    """
    Merge results from multiple lanes.

    Each lane is ``(weight, list_of_docs)`` where every doc has at least
    ``id``, ``score``, ``text``, ``source``, ``metadata``.

    Returns a de-duplicated list sorted by weighted score (descending).
    """
    # Filter out empty lanes and redistribute weight
    active = [(w, docs) for w, docs in lanes if docs]
    if not active:
        return []

    total_w = sum(w for w, _ in active)
    # Normalise so weights sum to 1
    active = [(w / total_w, docs) for w, docs in active]

    best: Dict[str, Dict] = {}     # id → doc with highest weighted score

    for weight, docs in active:
        for doc in docs:
            doc_id = doc.get("id", doc.get("metadata", {}).get("chunk_id", ""))
            weighted_score = doc["score"] * weight
            if doc_id in best:
                existing = best[doc_id]
                # Accumulate weighted score from different lanes
                existing["score"] = existing["score"] + weighted_score
            else:
                best[doc_id] = {**doc, "score": weighted_score, "id": doc_id}

    merged = sorted(best.values(), key=lambda d: d["score"], reverse=True)
    return merged


# ── Pinecone helpers ────────────────────────────────────────────

async def _query_pinecone(
    vec: List[float],
    namespace: str,
    top_k: int = 10,
    metadata_filter: Optional[Dict] = None,
) -> List[Dict]:
    """
    Query Pinecone, optionally with a metadata filter.

    Returns a list of dicts: [{id, score, text, source, metadata}, ...]
    """
    pc_svc = get_pinecone()
    if not pc_svc:
        return []

    # Pinecone's query() supports a `filter` kwarg (dict)
    try:
        if metadata_filter:
            response = await asyncio.to_thread(
                lambda: pc_svc.index.query(
                    vector=vec,
                    namespace=namespace,
                    top_k=top_k,
                    include_metadata=True,
                    filter=metadata_filter,
                )
            )
        else:
            raw = await asyncio.to_thread(pc_svc.query, vec, namespace, top_k)
            # Convert to same shape
            return _normalise_matches(raw.get("matches", []))

        # Normalise response
        raw_matches = (
            response.matches
            if hasattr(response, "matches")
            else response.get("matches", [])
        )
        return _normalise_matches(raw_matches or [])

    except Exception as exc:
        print(f"⚠️  Pinecone query error: {exc}")
        return []


def _normalise_matches(raw_matches) -> List[Dict]:
    """Turn Pinecone match objects into plain dicts."""
    docs = []
    for m in raw_matches:
        meta = (
            dict(m.metadata) if hasattr(m, "metadata")
            else dict(m.get("metadata", {}))
        )
        docs.append({
            "id":       m.id if hasattr(m, "id") else m.get("id", ""),
            "score":    m.score if hasattr(m, "score") else m.get("score", 0),
            "text":     meta.get("text", ""),
            "source":   meta.get("source_url", ""),
            "metadata": meta,
        })
    return docs


# ── Public API ──────────────────────────────────────────────────

async def smart_retrieve(
    query: str,
    project_id: str,
    analysis: QueryAnalysis,
    attachment_ids: Optional[List[str]] = None,
    top_k: int = 10,
) -> List[Dict]:
    """
    Run up to three parallel Pinecone queries, then merge results.

    Parameters
    ----------
    query          – The (rewritten) query text to embed.
    project_id     – Pinecone namespace.
    analysis       – Output of ``analyse_query()`` with filenames/URLs/domains.
    attachment_ids – IDs of attachments in the current message (for lane 1).
    top_k          – Max results per lane.

    Returns
    -------
    Merged, de-duped, score-sorted list of doc dicts.
    """
    emb_svc = get_embedding_service()
    if not emb_svc:
        return []

    vec = await asyncio.to_thread(emb_svc.embed_single, query)

    # ── Lane 1: Attachment-scoped query ─────────────────────────
    attachment_filter: Optional[Dict] = None
    if attachment_ids:
        # Narrow to chunks from current attachments
        attachment_filter = {
            "source_origin": {"$eq": "chat_attachment"},
            "attachment_id": {"$in": attachment_ids},
        }
    else:
        # All chat attachments in this project
        attachment_filter = {
            "source_origin": {"$eq": "chat_attachment"},
        }

    # ── Lane 2: Source-reference filter ─────────────────────────
    source_filter: Optional[Dict] = None
    if analysis.has_source_refs:
        or_clauses: List[Dict] = []

        for fname in analysis.filenames:
            or_clauses.append(
                {"source_name_lower": {"$eq": fname.lower()}}
            )
        for domain in analysis.domains:
            or_clauses.append(
                {"source_url_domain": {"$eq": domain.lower()}}
            )
        for url in analysis.urls:
            or_clauses.append(
                {"source_url": {"$eq": url}}
            )

        if len(or_clauses) == 1:
            source_filter = or_clauses[0]
        elif or_clauses:
            source_filter = {"$or": or_clauses}

    # ── Fire queries in parallel ────────────────────────────────
    tasks = [
        _query_pinecone(vec, project_id, top_k, attachment_filter),
        _query_pinecone(vec, project_id, top_k, source_filter) if source_filter else _empty(),
        _query_pinecone(vec, project_id, top_k, None),           # broad lane
    ]
    lane1, lane2, lane3 = await asyncio.gather(*tasks)

    # ── Weighted merge ──────────────────────────────────────────
    lanes = [
        (W_ATTACHMENT, lane1),
        (W_SOURCE_REF, lane2),
        (W_BROAD,      lane3),
    ]

    merged = _weighted_merge(lanes)
    return merged[:top_k]       # cap final result count


async def _empty() -> List[Dict]:
    """Return an empty list (coroutine placeholder for disabled lanes)."""
    return []
