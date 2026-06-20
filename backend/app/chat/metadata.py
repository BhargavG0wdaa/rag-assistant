"""
Standardised metadata builder for chunks ingested during chat.

Ensures every vector upserted through kb_ingestion_node carries
rich, filterable metadata that the smart retriever can use later.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlparse


def build_chunk_metadata(
    *,
    source_url: str,
    source_type: str,                      # "pdf" | "link"
    source_origin: str = "chat_attachment", # "chat_attachment" | "pipeline"
    attachment_id: Optional[str] = None,
    extra: Optional[Dict] = None,
) -> Dict:
    """
    Build a metadata dict that is stored alongside each chunk vector.

    Keys produced
    -------------
    source_url          – Full URL or ``pdf://<filename>``
    source_type         – ``"pdf"`` | ``"link"``
    source_origin       – ``"chat_attachment"`` | ``"pipeline"``
    source_name         – Filename (for PDFs) or netloc+path (for links)
    source_name_lower   – Lower-cased version (for case-insensitive filter)
    source_url_domain   – Root domain for links, empty for PDFs
    url_hash            – Short MD5 of ``source_url`` (for dedup)
    attachment_id       – The chat attachment ID (only for chat attachments)
    """
    url_hash = hashlib.md5(source_url.encode()).hexdigest()[:12]

    # Derive human-readable source name
    if source_type == "pdf":
        # source_url looks like  pdf://report.pdf
        name = source_url.replace("pdf://", "")
    else:
        parsed = urlparse(source_url)
        name = parsed.netloc + parsed.path
        name = name.rstrip("/")

    # Domain (useful for link-based filtering)
    if source_type == "link":
        parsed = urlparse(source_url)
        domain = parsed.netloc.replace("www.", "")
    else:
        domain = ""

    meta: Dict = {
        "source_url":        source_url,
        "source_type":       source_type,
        "source_origin":     source_origin,
        "source_name":       name,
        "source_name_lower": name.lower(),
        "source_url_domain": domain,
        "url_hash":          url_hash,
    }

    if attachment_id:
        meta["attachment_id"] = attachment_id

    if extra:
        meta.update(extra)

    return meta
