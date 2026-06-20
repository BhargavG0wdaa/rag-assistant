"""
FastAPI routes for the RAG Pipeline API.
Includes SSE endpoint for real-time status streaming.
"""

import asyncio
import json
from queue import Empty

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.models.schemas import (
    StartPipelineRequest,
    StartPipelineResponse,
    ResumeRequest,
    ResumeResponse,
    PipelineStatusResponse,
    InterruptData,
    PipelineStats,
    CompletionReport,
    LogsResponse,
    LogEntry,
    ErrorResponse
)
from app.pipeline.runner import get_session_manager

router = APIRouter()


@router.post("/start", response_model=StartPipelineResponse)
async def start_pipeline(request: StartPipelineRequest):
    """
    Start a new RAG pipeline with the given subject.
    
    Creates a new session and begins the pipeline in a background thread.
    Returns immediately with session_id for polling.
    """
    session_manager = get_session_manager()
    
    # Create and start the session with project_id
    session_id = session_manager.create_session(
        request.subject,
        project_id=request.project_id
    )
    result = session_manager.start_session(session_id)
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return StartPipelineResponse(
        session_id=session_id,
        status="starting"
    )


@router.get("/{session_id}/status", response_model=PipelineStatusResponse)
async def get_pipeline_status(session_id: str):
    """
    Get the current status of a pipeline session.
    
    Returns interrupt data when pipeline is awaiting user input,
    or completion report when done.
    """
    session_manager = get_session_manager()
    result = session_manager.get_session_status(session_id)
    
    if "error" in result and result.get("error") == "Session not found":
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Build response
    interrupt_data = None
    if result.get("interrupt"):
        interrupt_raw = result["interrupt"]
        interrupt_data = InterruptData(
            type=interrupt_raw.get("type", "unknown"),
            message=interrupt_raw.get("message", ""),
            options=interrupt_raw.get("options"),
            sources=interrupt_raw.get("sources"),
            domains_by_subject=interrupt_raw.get("domains_by_subject"),
            sub_subjects_by_category=interrupt_raw.get("sub_subjects_by_category"),
            multi_select=interrupt_raw.get("multi_select", True)
        )
    
    stats = PipelineStats(**result.get("stats", {}))
    
    completion_report = None
    if result.get("completion_report"):
        report_raw = result["completion_report"]
        completion_report = CompletionReport(
            session_id=report_raw.get("session_id", session_id),
            subject=report_raw.get("subject", ""),
            sub_subjects_selected=report_raw.get("sub_subjects_selected", []),
            domains_searched=report_raw.get("domains_searched", []),
            statistics=report_raw.get("statistics", {}),
            errors=report_raw.get("errors", []),
            completed_at=report_raw.get("completed_at", "")
        )
    
    return PipelineStatusResponse(
        session_id=session_id,
        pipeline_status=result.get("pipeline_status", "unknown"),
        interrupt=interrupt_data,
        current_node=result.get("current_node"),
        stats=stats,
        completion_report=completion_report,
        error=result.get("error")
    )


@router.post("/{session_id}/resume", response_model=ResumeResponse)
async def resume_pipeline(session_id: str, request: ResumeRequest):
    """
    Resume a paused pipeline with user selection.
    
    The pipeline must be in 'awaiting_input' status.
    Selection format depends on interrupt type:
    - sub_subject_selection: List of selected sub-subject strings
    - domain_selection: List of selected domain strings
    - source_selection: List of selected URL strings or dicts with 'url' key
    """
    session_manager = get_session_manager()
    result = session_manager.resume_session(session_id, request.selection)
    
    if "error" in result:
        if result["error"] == "Session not found":
            raise HTTPException(status_code=404, detail="Session not found")
        else:
            raise HTTPException(status_code=400, detail=result["error"])
    
    return ResumeResponse(status="resumed")


@router.get("/{session_id}/events")
async def pipeline_events(session_id: str, request: Request):
    """
    SSE endpoint — streams real-time pipeline events.
    
    Event types:
    - status: { step, status, message }
    - log: { node_name, status, message }
    - interrupt: { interrupt: {...} }
    - complete: { message, completion_report }
    - error: { message }
    """
    session_manager = get_session_manager()
    sse_queue = session_manager.get_sse_queue(session_id)
    
    if sse_queue is None:
        raise HTTPException(status_code=404, detail="Session not found")
    
    async def event_generator():
        try:
            while True:
                # Stop if the client disconnected
                if await request.is_disconnected():
                    break
                
                try:
                    # Non-blocking check with a small sleep to yield control
                    event = sse_queue.get_nowait()
                    event_type = event.pop("type", "message")
                    data_str = json.dumps(event)
                    yield f"event: {event_type}\ndata: {data_str}\n\n"
                    
                    # If this is a terminal event, stop streaming
                    if event_type in ("complete", "error"):
                        break
                except Empty:
                    # No events yet — send a heartbeat and wait
                    yield ": heartbeat\n\n"
                    await asyncio.sleep(1)
        except (asyncio.CancelledError, GeneratorExit):
            # Client disconnected — exit gracefully
            return
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{session_id}/logs", response_model=LogsResponse)
async def get_pipeline_logs(session_id: str):
    """
    Get agent logs for a pipeline session.
    
    Returns all log entries generated during pipeline execution.
    """
    session_manager = get_session_manager()
    result = session_manager.get_session_logs(session_id)
    
    if "error" in result and result.get("error") == "Session not found":
        raise HTTPException(status_code=404, detail="Session not found")
    
    logs = []
    for log in result.get("logs", []):
        logs.append(LogEntry(
            timestamp=log.get("timestamp", ""),
            node_name=log.get("node_name", ""),
            status=log.get("status", ""),
            message=log.get("message", ""),
            source_url=log.get("source_url"),
            token_usage=log.get("token_usage")
        ))
    
    return LogsResponse(logs=logs)


@router.delete("/{session_id}")
async def delete_session(session_id: str):
    """
    Delete a pipeline session and clean up resources.
    """
    session_manager = get_session_manager()
    
    # Check if session exists first
    result = session_manager.get_session_status(session_id)
    if "error" in result and result.get("error") == "Session not found":
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_manager.remove_session(session_id)
    
    return {"status": "deleted", "session_id": session_id}
