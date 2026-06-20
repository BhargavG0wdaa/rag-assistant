"""
LangGraph Pipeline Definition.
Builds the complete RAG pipeline with all nodes, edges, and conditional routing.
"""

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from app.pipeline.state import PipelineState
from app.pipeline.nodes import (
    # Sprint 1
    generate_sub_subjects,
    wait_for_sub_subject_selection,
    discover_domains,
    wait_for_domain_selection,
    # Sprint 2
    discover_links,
    run_dedup_precheck,
    wait_for_source_selection,
    filter_sources,
    # Sprint 3
    extract_content,
    clean_content,
    # Sprint 4
    process_tables,
    run_final_dedup,
    chunk_content,
    # Sprint 5
    embed_and_upload,
    update_source_registry,
    generate_completion_report,
    handle_all_failed
)


def should_continue_after_filter(state: PipelineState) -> str:
    """Conditional edge: check if there are sources to process after filtering."""
    sources = state.get("sources_to_process", [])
    if sources:
        return "extract_content"
    else:
        return "generate_completion_report"


def should_continue_after_extraction(state: PipelineState) -> str:
    """Conditional edge: check if any extraction succeeded."""
    extraction_results = state.get("extraction_results", {})
    success_count = sum(1 for r in extraction_results.values() if r.get("status") == "success")
    if success_count > 0:
        return "clean_content"
    else:
        return "handle_all_failed"


def should_continue_after_final_dedup(state: PipelineState) -> str:
    """Conditional edge: check if there are sources after final dedup."""
    sources = state.get("sources_to_process", [])
    if sources:
        return "chunk_content"
    else:
        return "generate_completion_report"


def build_rag_pipeline() -> StateGraph:
    """Construct the complete RAG pipeline graph."""
    
    # Create the graph with PipelineState
    graph = StateGraph(PipelineState)
    
    # Add all nodes
    # Sprint 1: Subject → Domain Selection
    graph.add_node("generate_sub_subjects", generate_sub_subjects)
    graph.add_node("wait_for_sub_subject_selection", wait_for_sub_subject_selection)
    graph.add_node("discover_domains", discover_domains)
    graph.add_node("wait_for_domain_selection", wait_for_domain_selection)
    
    # Sprint 2: Link Discovery → Filtering
    graph.add_node("discover_links", discover_links)
    graph.add_node("run_dedup_precheck", run_dedup_precheck)
    graph.add_node("wait_for_source_selection", wait_for_source_selection)
    graph.add_node("filter_sources", filter_sources)
    
    # Sprint 3: Extraction + Cleaning
    graph.add_node("extract_content", extract_content)
    graph.add_node("clean_content", clean_content)
    
    # Sprint 4: Tables + Chunking
    graph.add_node("process_tables", process_tables)
    graph.add_node("run_final_dedup", run_final_dedup)
    graph.add_node("chunk_content", chunk_content)
    
    # Sprint 5: Embed + Upload
    graph.add_node("embed_and_upload", embed_and_upload)
    graph.add_node("update_source_registry", update_source_registry)
    graph.add_node("generate_completion_report", generate_completion_report)
    
    # Error handling
    graph.add_node("handle_all_failed", handle_all_failed)
    
    # Define edges
    # Entry point
    graph.add_edge(START, "generate_sub_subjects")
    
    # Sprint 1 flow
    graph.add_edge("generate_sub_subjects", "wait_for_sub_subject_selection")
    graph.add_edge("wait_for_sub_subject_selection", "discover_domains")
    graph.add_edge("discover_domains", "wait_for_domain_selection")
    graph.add_edge("wait_for_domain_selection", "discover_links")
    
    # Sprint 2 flow
    graph.add_edge("discover_links", "run_dedup_precheck")
    graph.add_edge("run_dedup_precheck", "wait_for_source_selection")
    graph.add_edge("wait_for_source_selection", "filter_sources")
    
    # Conditional: after filter_sources
    graph.add_conditional_edges(
        "filter_sources",
        should_continue_after_filter,
        {
            "extract_content": "extract_content",
            "generate_completion_report": "generate_completion_report"
        }
    )
    
    # Sprint 3 flow with conditional
    graph.add_conditional_edges(
        "extract_content",
        should_continue_after_extraction,
        {
            "clean_content": "clean_content",
            "handle_all_failed": "handle_all_failed"
        }
    )
    graph.add_edge("clean_content", "process_tables")
    
    # Sprint 4 flow
    graph.add_edge("process_tables", "run_final_dedup")
    graph.add_conditional_edges(
        "run_final_dedup",
        should_continue_after_final_dedup,
        {
            "chunk_content": "chunk_content",
            "generate_completion_report": "generate_completion_report"
        }
    )
    graph.add_edge("chunk_content", "embed_and_upload")
    
    # Sprint 5 flow
    graph.add_edge("embed_and_upload", "update_source_registry")
    graph.add_edge("update_source_registry", "generate_completion_report")
    
    # Terminal edges
    graph.add_edge("generate_completion_report", END)
    graph.add_edge("handle_all_failed", END)
    
    return graph


# Build and compile the pipeline (singleton)
_compiled_pipeline = None
_memory_saver = None


def get_compiled_pipeline():
    """Get the compiled pipeline with memory checkpointing."""
    global _compiled_pipeline, _memory_saver
    
    if _compiled_pipeline is None:
        pipeline_graph = build_rag_pipeline()
        _memory_saver = MemorySaver()
        _compiled_pipeline = pipeline_graph.compile(checkpointer=_memory_saver)
        print("✅ RAG Pipeline built and compiled successfully!")
    
    return _compiled_pipeline


def get_memory_saver():
    """Get the memory saver instance."""
    global _memory_saver
    if _memory_saver is None:
        get_compiled_pipeline()  # Initialize if needed
    return _memory_saver
