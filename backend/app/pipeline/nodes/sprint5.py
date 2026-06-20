"""
Sprint 5: Nodes 14-16 (Embed + Upload)
- Node 14: embed_and_upload - Generate embeddings and upload to Pinecone
- Node 15: update_source_registry - Write source records to Pinecone registry
- Node 16: generate_completion_report - Generate final pipeline report
"""

import time
from datetime import datetime
from urllib.parse import urlparse

from app.pipeline.state import PipelineState
from app.pipeline.services import get_embedding_service, get_pinecone
from app.pipeline.storage import get_storage
from app.pipeline.nodes.sprint1 import log_agent_action


def embed_and_upload(state: PipelineState) -> dict:
    """
    Generate embeddings and upload vectors to Pinecone.
    
    Processes in batches of 100 chunks with retry logic.
    
    Input: state.chunking_results
    Output: state.upload_results {url: {status, vector_count}}
    """
    chunking_results = state.get("chunking_results", {})
    embedding_service = get_embedding_service()
    pinecone_service = get_pinecone()
    project_ns = str(state.get("project_id", "default"))
    
    log_entry = log_agent_action(state, "embed_and_upload", "started",
                                  "Generating embeddings and uploading to Pinecone")
    
    upload_results = {}
    total_vectors = 0
    batch_size = 100
    
    for url, chunk_result in chunking_results.items():
        if chunk_result.get("status") != "success":
            upload_results[url] = {
                "status": "skipped",
                "vector_count": 0,
                "reason": "Chunking failed"
            }
            continue
        
        chunks = chunk_result["chunks"]
        
        try:
            # Extract texts for embedding
            texts = [chunk["text"] for chunk in chunks]
            
            # Generate embeddings
            embeddings = embedding_service.embed(texts, batch_size=32)
            
            # Prepare vectors for Pinecone
            vectors = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                vector = {
                    "id": chunk["chunk_id"],
                    "values": embedding,
                    "metadata": {
                        **chunk["metadata"],
                        "text": chunk["text"][:1000]  # Store first 1000 chars for retrieval
                    }
                }
                vectors.append(vector)
            
            # Upload in batches with retry
            max_retries = 2
            for attempt in range(max_retries + 1):
                try:
                    pinecone_service.upsert_vectors(vectors, namespace=project_ns, batch_size=batch_size)
                    break
                except Exception as e:
                    if attempt < max_retries:
                        time.sleep(2 ** attempt)  # Exponential backoff
                    else:
                        raise e
            
            upload_results[url] = {
                "status": "success",
                "vector_count": len(vectors)
            }
            total_vectors += len(vectors)
            
        except Exception as e:
            upload_results[url] = {
                "status": "failed",
                "vector_count": 0,
                "error": str(e)
            }
    
    complete_log = log_agent_action(state, "embed_and_upload", "completed",
                                    f"Uploaded {total_vectors} vectors to Pinecone")
    
    return {
        "upload_results": upload_results,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "uploading"
    }


def update_source_registry(state: PipelineState) -> dict:
    """
    Register successfully uploaded sources in Pinecone source_registry namespace.
    
    This enables deduplication for future pipeline runs.
    
    Input: state.upload_results
    Output: Updated agent_log
    """
    upload_results = state.get("upload_results", {})
    chunking_results = state.get("chunking_results", {})
    subject = state.get("subject", "")
    selected_sub_subjects = state.get("selected_sub_subjects", [])
    session_id = state.get("session_id", "")
    storage = get_storage(session_id)
    pinecone_service = get_pinecone()
    project_ns = str(state.get("project_id", "default"))
    
    log_entry = log_agent_action(state, "update_source_registry", "started",
                                  "Updating source registry in Pinecone")
    
    registered_count = 0
    
    for url, result in upload_results.items():
        if result.get("status") != "success":
            continue
        
        try:
            url_hash = storage.get_url_hash(url)
            chunk_count = chunking_results.get(url, {}).get("chunk_count", 0)
            
            # Parse URL for metadata
            parsed_url = urlparse(url)
            domain = parsed_url.netloc.replace("www.", "")
            source_type = "pdf" if url.lower().endswith(".pdf") else "webpage"
            
            metadata = {
                "source_url": url,
                "domain": domain,
                "type": source_type,
                "subject": subject,
                "sub_subjects": selected_sub_subjects,
                "chunk_count": chunk_count,
                "vector_count": result["vector_count"],
                "upload_timestamp": datetime.now().isoformat(),
                "session_id": session_id
            }
            
            pinecone_service.register_source(url_hash, metadata, namespace=project_ns)
            registered_count += 1
            
        except Exception as e:
            # Log but continue
            pass
    
    complete_log = log_agent_action(state, "update_source_registry", "completed",
                                    f"Registered {registered_count} sources in registry")
    
    return {
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "uploading"
    }


def generate_completion_report(state: PipelineState) -> dict:
    """
    Generate a final completion report summarizing the pipeline run.
    
    Input: Entire state
    Output: Completion report and final status
    """
    log_entry = log_agent_action(state, "generate_completion_report", "started",
                                  "Generating completion report")
    
    # Gather statistics
    sources_to_process = state.get("sources_to_process", [])
    extraction_results = state.get("extraction_results", {})
    cleaning_results = state.get("cleaning_results", {})
    chunking_results = state.get("chunking_results", {})
    upload_results = state.get("upload_results", {})
    
    # Count by status
    extraction_success = sum(1 for r in extraction_results.values() if r.get("status") == "success")
    extraction_failed = sum(1 for r in extraction_results.values() if r.get("status") == "failed")
    
    total_chunks = sum(r.get("chunk_count", 0) for r in chunking_results.values() if r.get("status") == "success")
    total_vectors = sum(r.get("vector_count", 0) for r in upload_results.values() if r.get("status") == "success")
    
    upload_success = sum(1 for r in upload_results.values() if r.get("status") == "success")
    upload_failed = sum(1 for r in upload_results.values() if r.get("status") == "failed")
    
    # Build report
    report = {
        "session_id": state.get("session_id"),
        "subject": state.get("subject"),
        "sub_subjects_selected": state.get("selected_sub_subjects", []),
        "domains_searched": state.get("selected_domains", []),
        "statistics": {
            "sources_selected": len(sources_to_process),
            "extraction_success": extraction_success,
            "extraction_failed": extraction_failed,
            "total_chunks": total_chunks,
            "total_vectors_uploaded": total_vectors,
            "sources_indexed": upload_success,
            "sources_failed": upload_failed
        },
        "errors": [],
        "completed_at": datetime.now().isoformat()
    }
    
    # Collect errors
    for url, result in extraction_results.items():
        if result.get("status") == "failed":
            report["errors"].append({
                "url": url,
                "stage": "extraction",
                "error": result.get("error", "Unknown error")
            })
    
    for url, result in upload_results.items():
        if result.get("status") == "failed":
            report["errors"].append({
                "url": url,
                "stage": "upload",
                "error": result.get("error", "Unknown error")
            })
    
    # Print report
    print("\n" + "=" * 60)
    print("📊 PIPELINE COMPLETION REPORT")
    print("=" * 60)
    print(f"Session ID: {report['session_id']}")
    print(f"Subject: {report['subject']}")
    print(f"Sub-subjects: {', '.join(report['sub_subjects_selected'])}")
    print(f"Domains: {', '.join(report['domains_searched'])}")
    print("-" * 60)
    print(f"Sources selected: {report['statistics']['sources_selected']}")
    print(f"Extraction: {report['statistics']['extraction_success']} success, {report['statistics']['extraction_failed']} failed")
    print(f"Chunks created: {report['statistics']['total_chunks']}")
    print(f"Vectors uploaded: {report['statistics']['total_vectors_uploaded']}")
    print(f"Sources indexed: {report['statistics']['sources_indexed']}")
    if report['errors']:
        print(f"Errors: {len(report['errors'])}")
        for err in report['errors'][:5]:  # Show first 5 errors
            print(f"  - {err['stage']}: {err['url'][:50]}...")
    print("=" * 60)
    
    complete_log = log_agent_action(state, "generate_completion_report", "completed",
                                    f"Report generated: {total_vectors} vectors indexed")
    
    return {
        "completion_report": report,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "done"
    }


def handle_all_failed(state: PipelineState) -> dict:
    """
    Handle the case when all extractions have failed.
    """
    log_entry = log_agent_action(state, "handle_all_failed", "completed",
                                  "All extractions failed - ending pipeline")
    
    return {
        "agent_log": state.get("agent_log", []) + [log_entry],
        "pipeline_status": "failed"
    }
