"""
Sprint 2: Nodes 5-8 (Link Discovery → Filtering)
- Node 5: discover_links - Site search + sitemap crawl for links
- Node 6: run_dedup_precheck - Check Pinecone for existing sources
- Node 7: wait_for_source_selection - Human-in-the-loop selection
- Node 8: filter_sources - Remove already-indexed sources
"""

import requests
from bs4 import BeautifulSoup
from langgraph.types import interrupt

from app.pipeline.state import PipelineState
from app.pipeline.services import get_tavily, get_pinecone
from app.pipeline.storage import get_storage
from app.pipeline.nodes.sprint1 import log_agent_action


def discover_links(state: PipelineState) -> dict:
    """
    Discover links (webpages + PDFs) for selected domains.
    
    Uses site-scoped Tavily search and attempts sitemap parsing.
    
    Input: state.selected_domains, state.selected_sub_subjects
    Output: state.discovered_links {domain: {webpages: [], pdfs: []}}
    """
    selected_domains = state.get("selected_domains", [])
    selected_sub_subjects = state.get("selected_sub_subjects", [])
    tavily = get_tavily()
    
    log_entry = log_agent_action(state, "discover_links", "started",
                                  f"Discovering links for {len(selected_domains)} domains")
    
    discovered_links = {}
    
    try:
        for domain in selected_domains:
            webpages = []
            pdfs = []
            
            # Run site-scoped search for each sub-subject
            for sub_subject in selected_sub_subjects:
                results = tavily.search_site(domain, sub_subject, max_results=10)
                
                for result in results:
                    url = result.get("url", "")
                    if url:
                        # Classify as PDF or webpage
                        if url.lower().endswith(".pdf"):
                            if url not in pdfs:
                                pdfs.append(url)
                        else:
                            if url not in webpages:
                                webpages.append(url)
            
            # Try to fetch sitemap for additional links
            try:
                sitemap_url = f"https://{domain}/sitemap.xml"
                response = requests.get(sitemap_url, timeout=10)
                if response.status_code == 200:
                    # Simple parsing - extract URLs from sitemap
                    soup = BeautifulSoup(response.text, "xml")
                    for loc in soup.find_all("loc"):
                        url = loc.text
                        if url and url not in webpages and url not in pdfs:
                            if url.lower().endswith(".pdf"):
                                pdfs.append(url)
                            else:
                                webpages.append(url)
            except Exception:
                # Sitemap fetch failed, continue with search results
                pass
            
            discovered_links[domain] = {
                "webpages": webpages[:20],  # Limit to top 20 per domain
                "pdfs": pdfs[:10]            # Limit to top 10 PDFs per domain
            }
        
        # Count totals
        total_webpages = sum(len(d["webpages"]) for d in discovered_links.values())
        total_pdfs = sum(len(d["pdfs"]) for d in discovered_links.values())
        
        complete_log = log_agent_action(state, "discover_links", "completed",
                                        f"Found {total_webpages} webpages and {total_pdfs} PDFs")
        
        return {
            "discovered_links": discovered_links,
            "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
            "pipeline_status": "processing"
        }
        
    except Exception as e:
        error_log = log_agent_action(state, "discover_links", "failed",
                                     f"Error: {str(e)}")
        return {
            "discovered_links": {},
            "agent_log": state.get("agent_log", []) + [log_entry, error_log],
            "pipeline_status": "failed"
        }


def run_dedup_precheck(state: PipelineState) -> dict:
    """
    Check Pinecone source_registry for already-indexed URLs.
    
    Input: state.discovered_links
    Output: state.dedup_results {url: "new"|"exists"}
    """
    discovered_links = state.get("discovered_links", {})
    session_id = state.get("session_id", "")
    storage = get_storage(session_id)
    pinecone_service = get_pinecone()
    project_ns = str(state.get("project_id", "default"))
    
    log_entry = log_agent_action(state, "run_dedup_precheck", "started",
                                  "Checking for existing sources in Pinecone")
    
    dedup_results = {}
    
    try:
        # Collect all URLs
        all_urls = []
        for domain, links in discovered_links.items():
            all_urls.extend(links.get("webpages", []))
            all_urls.extend(links.get("pdfs", []))
        
        # Check each URL against Pinecone source_registry
        for url in all_urls:
            url_hash = storage.get_url_hash(url)
            exists = pinecone_service.check_source_exists(url_hash, namespace=project_ns)
            dedup_results[url] = "exists" if exists else "new"
        
        # Count results
        new_count = sum(1 for v in dedup_results.values() if v == "new")
        exists_count = sum(1 for v in dedup_results.values() if v == "exists")
        
        complete_log = log_agent_action(state, "run_dedup_precheck", "completed",
                                        f"{new_count} new, {exists_count} already indexed")
        
        return {
            "dedup_results": dedup_results,
            "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
            "pipeline_status": "awaiting_input"
        }
        
    except Exception as e:
        error_log = log_agent_action(state, "run_dedup_precheck", "failed",
                                     f"Error: {str(e)}")
        # On error, mark all as new (conservative approach)
        all_urls = []
        for domain, links in discovered_links.items():
            all_urls.extend(links.get("webpages", []))
            all_urls.extend(links.get("pdfs", []))
        dedup_results = {url: "new" for url in all_urls}
        
        return {
            "dedup_results": dedup_results,
            "agent_log": state.get("agent_log", []) + [log_entry, error_log],
            "pipeline_status": "awaiting_input"
        }


def wait_for_source_selection(state: PipelineState) -> dict:
    """
    Human-in-the-loop node for selecting sources to process.
    
    Shows dedup status so user knows which are new vs already indexed.
    """
    discovered_links = state.get("discovered_links", {})
    dedup_results = state.get("dedup_results", {})
    
    # Prepare display data with dedup status
    sources_with_status = []
    for domain, links in discovered_links.items():
        for url in links.get("webpages", []):
            sources_with_status.append({
                "url": url,
                "domain": domain,
                "type": "webpage",
                "status": dedup_results.get(url, "new")
            })
        for url in links.get("pdfs", []):
            sources_with_status.append({
                "url": url,
                "domain": domain,
                "type": "pdf",
                "status": dedup_results.get(url, "new")
            })
    
    log_entry = log_agent_action(state, "wait_for_source_selection", "started",
                                  f"Waiting for user to select from {len(sources_with_status)} sources")
    
    # Use interrupt to pause and wait for user input
    user_selection = interrupt({
        "type": "source_selection",
        "message": "Select sources to process (New = not indexed, Exists = already in knowledge base):",
        "sources": sources_with_status,
        "multi_select": True
    })
    
    selected = user_selection if isinstance(user_selection, list) else [user_selection]
    
    complete_log = log_agent_action(state, "wait_for_source_selection", "completed",
                                     f"User selected {len(selected)} sources")
    
    return {
        "selected_sources": selected,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "processing"
    }


def filter_sources(state: PipelineState) -> dict:
    """
    Filter out already-indexed sources (unless re-index requested).
    
    Input: state.selected_sources, state.dedup_results
    Output: state.sources_to_process
    """
    selected_sources = state.get("selected_sources", [])
    dedup_results = state.get("dedup_results", {})
    
    log_entry = log_agent_action(state, "filter_sources", "started",
                                  f"Filtering {len(selected_sources)} selected sources")
    
    # Filter out already-indexed sources
    sources_to_process = []
    skipped_count = 0
    
    for source in selected_sources:
        url = source if isinstance(source, str) else source.get("url", source)
        if dedup_results.get(url) == "exists":
            skipped_count += 1
        else:
            sources_to_process.append(url)
    
    complete_log = log_agent_action(state, "filter_sources", "completed",
                                    f"{len(sources_to_process)} to process, {skipped_count} skipped (already indexed)")
    
    # Determine next status
    status = "processing" if sources_to_process else "done"
    
    return {
        "sources_to_process": sources_to_process,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": status
    }
