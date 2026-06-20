"""
Pydantic schemas for API request/response models.
"""

from typing import List, Dict, Optional, Any, Union
from pydantic import BaseModel


class StartPipelineRequest(BaseModel):
    """Request body for starting a new pipeline."""
    subject: str
    project_id: str = ""


class StartPipelineResponse(BaseModel):
    """Response after starting a pipeline."""
    session_id: str
    status: str


class ResumeRequest(BaseModel):
    """Request body for resuming a pipeline with user selection."""
    selection: Union[List[str], List[Dict[str, Any]]]


class ResumeResponse(BaseModel):
    """Response after resuming a pipeline."""
    status: str


class InterruptData(BaseModel):
    """Data about a pipeline interrupt requiring user input."""
    type: str  # "sub_subject_selection" | "domain_selection" | "source_selection"
    message: str
    options: Optional[List[str]] = None
    sources: Optional[List[Dict[str, Any]]] = None  # only for source_selection
    domains_by_subject: Optional[Dict[str, List[str]]] = None
    sub_subjects_by_category: Optional[Dict[str, List[str]]] = None  # {"basic": [], "medium": [], "advanced": []}
    multi_select: bool = True


class PipelineStats(BaseModel):
    """Statistics about the pipeline progress."""
    sub_subjects_count: int = 0
    selected_sub_subjects: List[str] = []
    discovered_domains_count: int = 0
    selected_domains: List[str] = []
    sources_to_process_count: int = 0
    agent_log_count: int = 0


class CompletionReport(BaseModel):
    """Final completion report from the pipeline."""
    session_id: str
    subject: str
    sub_subjects_selected: List[str]
    domains_searched: List[str]
    statistics: Dict[str, Any]
    errors: List[Dict[str, Any]]
    completed_at: str


class PipelineStatusResponse(BaseModel):
    """Response for pipeline status query."""
    session_id: str
    pipeline_status: str  # "initializing" | "starting" | "awaiting_input" | "processing" | "uploading" | "done" | "failed"
    interrupt: Optional[InterruptData] = None
    current_node: Optional[str] = None
    stats: PipelineStats
    completion_report: Optional[CompletionReport] = None
    error: Optional[str] = None


class LogEntry(BaseModel):
    """A single agent log entry."""
    timestamp: str
    node_name: str
    status: str
    message: str
    source_url: Optional[str] = None
    token_usage: Optional[int] = None


class LogsResponse(BaseModel):
    """Response containing agent logs."""
    logs: List[LogEntry]


class ErrorResponse(BaseModel):
    """Error response."""
    error: str
    detail: Optional[str] = None
