"""
Sprint 3: Nodes 9-10 (Extraction + Cleaning)
- Node 9: extract_content - Tavily Extract for webpages, PyMuPDF + OCR for PDFs
- Node 10: clean_content - Remove boilerplate, normalize content
"""

import re
import time
import requests
import fitz  # PyMuPDF
from bs4 import BeautifulSoup

from app.pipeline.state import PipelineState
from app.pipeline.services import get_tavily
from app.pipeline.storage import get_storage
from app.pipeline.nodes.sprint1 import log_agent_action
from app.pipeline.nodes.pdf_ocr import PDFOCRExtractor


def extract_content(state: PipelineState) -> dict:
    """
    Extract content from all sources (webpages via Tavily, PDFs via PyMuPDF + OCR).
    
    Includes retry logic with up to 2 retries per source.
    
    Input: state.sources_to_process
    Output: state.extraction_results {url: {status, content, error, pdf_metadata}}
    """
    sources_to_process = state.get("sources_to_process", [])
    retry_counts = state.get("retry_counts", {})
    session_id = state.get("session_id", "")
    session_storage = get_storage(session_id)
    
    log_entry = log_agent_action(state, "extract_content", "started",
                                  f"Extracting content from {len(sources_to_process)} sources")
    
    extraction_results = {}
    agent_logs = [log_entry]
    
    # Track OCR statistics
    total_ocr_pages = 0
    total_ocr_time = 0
    
    for url in sources_to_process:
        max_retries = 2
        current_retry = retry_counts.get(url, 0)
        
        for attempt in range(max_retries + 1):
            try:
                if url.lower().endswith(".pdf"):
                    # PDF extraction using PyMuPDF + OCR
                    pdf_result = extract_pdf_content(url, session_storage)
                    content = pdf_result["content"]
                    pdf_metadata = pdf_result["pdf_metadata"]
                    source_type = "pdf"
                    
                    # Log PDF extraction details
                    if pdf_metadata["ocr_pages"] > 0:
                        ocr_log = log_agent_action(
                            state, "extract_content", "ocr_used",
                            f"PDF '{url.split('/')[-1]}': {pdf_metadata['total_pages']} pages "
                            f"({pdf_metadata['text_pages']} text, {pdf_metadata['ocr_pages']} OCR) "
                            f"in {pdf_metadata['ocr_time_seconds']}s"
                            f"{' [SLIDES]' if pdf_metadata['is_slides'] else ''}"
                        )
                        agent_logs.append(ocr_log)
                        total_ocr_pages += pdf_metadata["ocr_pages"]
                        total_ocr_time += pdf_metadata["ocr_time_seconds"]
                else:
                    # Webpage extraction using Tavily
                    content = extract_webpage_content(url, session_storage)
                    pdf_metadata = None
                    source_type = "web"
                
                if content:
                    # Save raw content
                    session_storage.save_raw_content(url, content, source_type)
                    
                    extraction_results[url] = {
                        "status": "success",
                        "content": content,
                        "source_type": source_type,
                        "error": None,
                        "pdf_metadata": pdf_metadata
                    }
                    break
                else:
                    raise ValueError("Empty content returned")
                    
            except Exception as e:
                if attempt < max_retries:
                    retry_counts[url] = attempt + 1
                    time.sleep(3)  # Wait before retry
                else:
                    extraction_results[url] = {
                        "status": "failed",
                        "content": None,
                        "source_type": "pdf" if url.lower().endswith(".pdf") else "web",
                        "error": str(e),
                        "pdf_metadata": None
                    }
    
    # Count results
    success_count = sum(1 for r in extraction_results.values() if r["status"] == "success")
    failed_count = sum(1 for r in extraction_results.values() if r["status"] == "failed")
    
    # Summary message with OCR stats
    summary_msg = f"{success_count} succeeded, {failed_count} failed"
    if total_ocr_pages > 0:
        summary_msg += f" (OCR: {total_ocr_pages} pages in {round(total_ocr_time, 1)}s)"
    
    complete_log = log_agent_action(state, "extract_content", "completed", summary_msg)
    agent_logs.append(complete_log)
    
    return {
        "extraction_results": extraction_results,
        "retry_counts": retry_counts,
        "agent_log": state.get("agent_log", []) + agent_logs,
        "pipeline_status": "processing" if success_count > 0 else "failed"
    }


def extract_webpage_content(url: str, session_storage) -> str:
    """Extract content from a webpage using Tavily Extract API."""
    tavily = get_tavily()
    try:
        result = tavily.extract([url])
        if result and "results" in result and len(result["results"]) > 0:
            return result["results"][0].get("raw_content", "")
    except Exception as e:
        # Fallback: simple HTTP fetch + BeautifulSoup
        try:
            response = requests.get(url, timeout=30, headers={
                "User-Agent": "Mozilla/5.0 (compatible; RAGBot/1.0)"
            })
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, "html.parser")
                
                # Remove script and style elements
                for script in soup(["script", "style", "nav", "footer", "header"]):
                    script.decompose()
                
                # Get text
                text = soup.get_text(separator="\n", strip=True)
                return text
        except Exception:
            pass
    return ""


def extract_pdf_content(url: str, session_storage) -> dict:
    """
    Extract content from a PDF using PyMuPDF with OCR fallback.
    
    Returns:
        {
            "content": str,
            "pdf_metadata": {
                "total_pages": int,
                "ocr_pages": int,
                "text_pages": int,
                "is_slides": bool,
                "creator": str,
                "orientation": str,
                "ocr_time_seconds": float
            }
        }
    """
    try:
        # Download PDF
        response = requests.get(url, timeout=60, headers={
            "User-Agent": "Mozilla/5.0 (compatible; RAGBot/1.0)"
        })
        
        if response.status_code != 200:
            raise ValueError(f"Failed to download PDF: HTTP {response.status_code}")
        
        # Save to temp
        pdf_path = session_storage.dirs["raw_pdf"] / f"{session_storage.get_url_hash(url)}.pdf"
        pdf_path.write_bytes(response.content)
        
        # Extract using hybrid OCR extractor
        extractor = PDFOCRExtractor()
        result = extractor.extract_pdf(pdf_path)
        
        return {
            "content": result["content"],
            "pdf_metadata": {
                "total_pages": result["total_pages"],
                "ocr_pages": result["ocr_pages"],
                "text_pages": result["text_pages"],
                "failed_pages": result.get("failed_pages", 0),
                "is_slides": result["is_slides"],
                "creator": result["creator"],
                "orientation": result["orientation"],
                "ocr_time_seconds": result["ocr_time_seconds"]
            }
        }
        
    except Exception as e:
        raise ValueError(f"PDF extraction failed: {str(e)}")


def clean_content(state: PipelineState) -> dict:
    """
    Clean extracted content by removing boilerplate, ads, navigation, etc.
    
    Input: state.extraction_results
    Output: state.cleaning_results {url: {status, cleaned_content}}
    """
    extraction_results = state.get("extraction_results", {})
    session_id = state.get("session_id", "")
    session_storage = get_storage(session_id)
    
    log_entry = log_agent_action(state, "clean_content", "started",
                                  "Cleaning extracted content")
    
    cleaning_results = {}
    
    for url, result in extraction_results.items():
        if result["status"] != "success":
            cleaning_results[url] = {
                "status": "skipped",
                "cleaned_content": None,
                "reason": "Extraction failed"
            }
            continue
        
        try:
            content = result["content"]
            source_type = result["source_type"]
            
            # Apply cleaning based on source type
            if source_type == "pdf":
                cleaned = clean_pdf_content(content)
            else:
                cleaned = clean_webpage_content(content)
            
            # Save cleaned content
            session_storage.save_cleaned_content(url, cleaned, source_type)
            
            cleaning_results[url] = {
                "status": "success",
                "cleaned_content": cleaned,
                "original_length": len(content),
                "cleaned_length": len(cleaned)
            }
            
        except Exception as e:
            cleaning_results[url] = {
                "status": "failed",
                "cleaned_content": None,
                "reason": str(e)
            }
    
    # Count results
    success_count = sum(1 for r in cleaning_results.values() if r["status"] == "success")
    
    complete_log = log_agent_action(state, "clean_content", "completed",
                                    f"Cleaned {success_count} documents")
    
    return {
        "cleaning_results": cleaning_results,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "processing"
    }


def clean_webpage_content(content: str) -> str:
    """Clean webpage content by removing boilerplate and normalizing."""
    lines = content.split("\n")
    cleaned_lines = []
    
    # Patterns to remove
    skip_patterns = [
        r"^(subscribe|sign up|newsletter|cookie|privacy policy|terms of service)",
        r"^(advertisement|sponsored|promoted)",
        r"^(share|tweet|facebook|linkedin|email this)",
        r"^(copyright|©|\u00a9)",
        r"^(all rights reserved)",
        r"^(read more|continue reading|see also)",
        r"^\s*$",  # Empty lines (will normalize later)
    ]
    
    skip_regex = [re.compile(p, re.IGNORECASE) for p in skip_patterns]
    
    for line in lines:
        line = line.strip()
        
        # Skip very short lines (likely navigation)
        if len(line) < 20 and not line.endswith((".", "!", "?", ":")):
            continue
        
        # Skip lines matching skip patterns
        skip = False
        for pattern in skip_regex:
            if pattern.match(line):
                skip = True
                break
        
        if not skip:
            cleaned_lines.append(line)
    
    # Normalize whitespace - max 2 consecutive blank lines
    result = []
    blank_count = 0
    for line in cleaned_lines:
        if not line:
            blank_count += 1
            if blank_count <= 2:
                result.append(line)
        else:
            blank_count = 0
            result.append(line)
    
    return "\n".join(result)


def clean_pdf_content(content: str) -> str:
    """Clean PDF content by removing headers/footers and normalizing."""
    lines = content.split("\n")
    
    # Detect repeating headers/footers
    # Collect first 3 and last 3 lines of each page
    page_starts = []
    page_ends = []
    
    current_page_lines = []
    for line in lines:
        if line.startswith("--- Page "):
            if current_page_lines:
                page_starts.append(current_page_lines[:3])
                page_ends.append(current_page_lines[-3:])
            current_page_lines = []
        else:
            current_page_lines.append(line.strip())
    
    if current_page_lines:
        page_starts.append(current_page_lines[:3])
        page_ends.append(current_page_lines[-3:])
    
    # Find repeated strings (appear in >60% of pages)
    from collections import Counter
    
    header_candidates = Counter()
    footer_candidates = Counter()
    
    for starts in page_starts:
        for line in starts:
            if line:
                header_candidates[line] += 1
    
    for ends in page_ends:
        for line in ends:
            if line:
                footer_candidates[line] += 1
    
    threshold = len(page_starts) * 0.6
    headers_to_remove = {line for line, count in header_candidates.items() if count >= threshold}
    footers_to_remove = {line for line, count in footer_candidates.items() if count >= threshold}
    
    # Also remove page numbers
    page_number_patterns = [
        r"^page\s*\d+\s*(of\s*\d+)?$",
        r"^\d+\s*$",
        r"^-\s*\d+\s*-$",
    ]
    page_number_regex = [re.compile(p, re.IGNORECASE) for p in page_number_patterns]
    
    # Clean lines
    cleaned_lines = []
    for line in lines:
        line_stripped = line.strip()
        
        # Skip page markers
        if line.startswith("--- Page "):
            continue
        
        # Skip headers/footers
        if line_stripped in headers_to_remove or line_stripped in footers_to_remove:
            continue
        
        # Skip page numbers
        skip = False
        for pattern in page_number_regex:
            if pattern.match(line_stripped):
                skip = True
                break
        
        if not skip:
            cleaned_lines.append(line)
    
    return "\n".join(cleaned_lines)
