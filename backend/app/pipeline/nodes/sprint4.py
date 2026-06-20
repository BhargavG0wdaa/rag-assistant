"""
Sprint 4: Nodes 11-13 (Tables + Chunking)
- Node 11: process_tables - Convert tables to semantic sentences
- Node 12: run_final_dedup - Final check before upload
- Node 13: chunk_content - Split content into chunks using LangChain
"""

from app.pipeline.state import PipelineState
from app.pipeline.services import get_pinecone
from app.pipeline.storage import get_storage
from app.pipeline.nodes.sprint1 import log_agent_action

# Import from new modules
from app.pipeline.nodes.table_processing import process_tables
from app.pipeline.nodes.chunking import chunk_content


def run_final_dedup(state: PipelineState) -> dict:
    """
    Final deduplication check before upload.
    
    This catches any sources that were indexed by a concurrent session
    between pre-check and now.
    
    Input: state.sources_to_process
    Output: Updated sources_to_process with duplicates removed
    """
    sources_to_process = state.get("sources_to_process", [])
    session_id = state.get("session_id", "")
    storage = get_storage(session_id)
    pinecone_service = get_pinecone()
    
    log_entry = log_agent_action(state, "run_final_dedup", "started",
                                  f"Running final dedup check on {len(sources_to_process)} sources")
    
    final_sources = []
    removed_count = 0
    
    for url in sources_to_process:
        url_hash = storage.get_url_hash(url)
        exists = pinecone_service.check_source_exists(url_hash)
        
        if exists:
            removed_count += 1
        else:
            final_sources.append(url)
    
    complete_log = log_agent_action(state, "run_final_dedup", "completed",
                                    f"{len(final_sources)} sources to process, {removed_count} removed (concurrent indexed)")
    
    return {
        "sources_to_process": final_sources,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "processing" if final_sources else "done"
    }


# Note: process_tables and chunk_content are now imported from their respective modules above.
# They are re-exported here for backward compatibility with existing imports.

__all__ = ['process_tables', 'run_final_dedup', 'chunk_content']
