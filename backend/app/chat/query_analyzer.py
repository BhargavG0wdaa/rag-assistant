"""
Query Analyser — extracts source references from the user query.

Detects:
  • Filenames   – report.pdf, data.csv, notes.docx …
  • URLs / domains – https://example.com/page, example.com …

The extracted references are used by the smart retriever to issue
targeted, metadata-filtered Pinecone queries alongside the broad
semantic query.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List
from urllib.parse import urlparse


# ── Regex patterns ──────────────────────────────────────────────

# Matches things like  report.pdf  data.csv  notes.docx  thesis.txt
_FILE_RE = re.compile(
    r'\b([\w\-]+\.(?:pdf|docx?|xlsx?|csv|txt|pptx?|md|html?))\b',
    re.IGNORECASE,
)

# Matches full URLs  (http / https)
_URL_RE = re.compile(
    r'(https?://[^\s,;\"\'<>\]\)]+)',
    re.IGNORECASE,
)

# Matches bare domains  (example.com, docs.python.org)
_DOMAIN_RE = re.compile(
    r'\b((?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:com|org|net|io|dev|ai|edu|gov|co|in|info|xyz))\b',
    re.IGNORECASE,
)


@dataclass
class QueryAnalysis:
    """Result of analysing a user query for source references."""
    original_query: str
    cleaned_query: str                       # query with refs stripped (for semantic search)
    filenames: List[str] = field(default_factory=list)
    urls: List[str]      = field(default_factory=list)
    domains: List[str]   = field(default_factory=list)

    @property
    def has_source_refs(self) -> bool:
        return bool(self.filenames or self.urls or self.domains)


def analyse_query(query: str) -> QueryAnalysis:
    """
    Parse the query string and pull out any explicit source references.

    Returns a ``QueryAnalysis`` with filenames, urls, domains and a
    *cleaned_query* (the original query with references removed so
    the semantic embedding isn't polluted by raw URLs).
    """
    filenames: List[str] = []
    urls: List[str]      = []
    domains: List[str]   = []

    # 1. Extract full URLs first (so domain regex doesn't re-match parts)
    for m in _URL_RE.finditer(query):
        url = m.group(1).rstrip(".,;:!?)")
        urls.append(url)
        # Also extract domain from each URL
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        if domain and domain not in domains:
            domains.append(domain)

    # 2. Extract filenames
    for m in _FILE_RE.finditer(query):
        fname = m.group(1).strip()
        if fname.lower() not in {f.lower() for f in filenames}:
            filenames.append(fname)

    # 3. Extract bare domains (skip any already captured from URLs)
    url_domains = set(domains)
    for m in _DOMAIN_RE.finditer(query):
        d = m.group(1).lower()
        if d not in url_domains and d not in {x.lower() for x in domains}:
            domains.append(d)

    # 4. Build a cleaned query (strip out the matched refs)
    cleaned = query
    for url in urls:
        cleaned = cleaned.replace(url, "")
    for fname in filenames:
        cleaned = cleaned.replace(fname, "")
    # Don't remove bare domains — they're often integral to the question

    # Collapse whitespace
    cleaned = re.sub(r'\s{2,}', ' ', cleaned).strip()
    if not cleaned:
        cleaned = query   # fallback: don't leave it empty

    return QueryAnalysis(
        original_query=query,
        cleaned_query=cleaned,
        filenames=filenames,
        urls=urls,
        domains=domains,
    )
