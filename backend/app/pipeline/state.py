"""
Pipeline state schema definitions.
Contains TypedDict schemas for PipelineState and AgentLogEntry.
"""

from datetime import datetime
from typing import TypedDict, List, Dict, Optional, Any, Literal


class AgentLogEntry(TypedDict):
    """Log entry for agent monitoring."""
    timestamp: str
    node_name: str
    source_url: Optional[str]
    status: Literal["started", "completed", "failed", "skipped"]
    message: str
    token_usage: Optional[int]


class PipelineState(TypedDict):
    """
    The shared state object that flows through the entire LangGraph pipeline.
    Every node reads from it and writes back to it.
    """
    # Session identification
    session_id: str
    project_id: str  # Used as Pinecone namespace
    
    # User input
    subject: str
    
    # Sub-subject generation (Node 1)
    sub_subjects: List[str]
    sub_subjects_by_category: Dict[str, List[str]]  # {"basic": [], "medium": [], "advanced": []}
    selected_sub_subjects: List[str]
    
    # Domain discovery (Nodes 3-4)
    discovered_domains: Dict[str, List[str]]  # {sub_subject: [domains]}
    selected_domains: List[str]
    
    # Link discovery (Nodes 5-7)
    discovered_links: Dict[str, Dict[str, List[str]]]  # {domain: {webpages: [], pdfs: []}}
    selected_sources: List[str]
    
    # Deduplication (Nodes 6, 8, 12)
    dedup_results: Dict[str, Literal["new", "exists"]]  # {url: status}
    sources_to_process: List[str]
    
    # Extraction results (Node 9)
    extraction_results: Dict[str, Dict[str, Any]]  # {url: {status, content, error}}
    
    # Cleaning results (Node 10)
    cleaning_results: Dict[str, Dict[str, Any]]  # {url: {status, cleaned_content}}
    
    # Chunking results (Node 13)
    chunking_results: Dict[str, Dict[str, Any]]  # {url: {chunks: []}}
    
    # Upload results (Node 14)
    upload_results: Dict[str, Dict[str, Any]]  # {url: {status, vector_count}}
    
    # Completion report (Node 16)
    completion_report: Optional[Dict[str, Any]]
    
    # Agent monitoring
    agent_log: List[AgentLogEntry]
    retry_counts: Dict[str, int]  # {url: retry_count}
    
    # Overall pipeline status
    pipeline_status: Literal["initializing", "awaiting_input", "processing", "uploading", "done", "failed"]


def create_initial_state(subject: str, session_id: str = None, project_id: str = "") -> PipelineState:
    """Create a new pipeline state with default values."""
    return PipelineState(
        session_id=session_id or f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        project_id=project_id,
        subject=subject,
        sub_subjects=[],
        sub_subjects_by_category={},
        selected_sub_subjects=[],
        discovered_domains={},
        selected_domains=[],
        discovered_links={},
        selected_sources=[],
        dedup_results={},
        sources_to_process=[],
        extraction_results={},
        cleaning_results={},
        chunking_results={},
        upload_results={},
        completion_report=None,
        agent_log=[],
        retry_counts={},
        pipeline_status="initializing"
    )
