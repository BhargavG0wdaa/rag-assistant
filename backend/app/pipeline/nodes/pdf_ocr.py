"""
PDF OCR Module for RAG Pipeline.
Handles hybrid PDF extraction with PyMuPDF + SarvamAI OCR fallback.
Includes special handling for slide-based PDFs.
"""

import re
import time
import io
import os
import zipfile
import tempfile
from typing import List, Dict, Tuple, Optional
from pathlib import Path

import fitz  # PyMuPDF
from sarvamai import SarvamAI

from app.config import OCR_CHAR_THRESHOLD, OCR_DPI_ZOOM, OCR_MAX_WORKERS, SARVAM_API_KEY


class PDFOCRExtractor:
    """
    Hybrid PDF extractor using PyMuPDF for text-based PDFs
    and SarvamAI OCR for image-based/scanned PDFs.
    """
    
    def __init__(
        self,
        char_threshold: int = None,
        dpi_zoom: float = None,
        max_workers: int = None,
        sarvam_api_key: str = None
    ):
        """
        Args:
            char_threshold: Minimum characters to consider page as text-based (default: 50)
            dpi_zoom: Zoom factor for image rendering (default: 2.0 = ~144 DPI)
            max_workers: Max parallel OCR workers (default: 4)
            sarvam_api_key: SarvamAI API key for OCR
        """
        self.char_threshold = char_threshold or OCR_CHAR_THRESHOLD
        self.dpi_zoom = dpi_zoom or OCR_DPI_ZOOM
        self.max_workers = max_workers or OCR_MAX_WORKERS
        self.sarvam_api_key = sarvam_api_key or SARVAM_API_KEY
        
        # Initialize SarvamAI client
        self.sarvam_client = SarvamAI(api_subscription_key=self.sarvam_api_key)
    
    def extract_pdf(self, pdf_path: Path) -> Dict:
        """
        Extract text from PDF using hybrid approach.
        Uses PyMuPDF for text-based pages and SarvamAI OCR for scanned pages.
        
        Returns:
            {
                "content": str,
                "total_pages": int,
                "ocr_pages": int,
                "text_pages": int,
                "is_slides": bool,
                "creator": str,
                "orientation": str,
                "ocr_time_seconds": float,
                "page_details": [...]
            }
        """
        doc = fitz.open(pdf_path)
        
        try:
            # Gather PDF metadata
            metadata = self._get_pdf_metadata(doc)
            
            # Detect if PDF is slide-based
            is_slides = self._detect_slides(doc, metadata)
            
            # Process each page to determine which need OCR
            page_results = []
            ocr_pages_indices = []
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text()
                char_count = self._count_meaningful_chars(text)
                
                if char_count >= self.char_threshold:
                    # Text extraction successful
                    page_results.append({
                        "page_num": page_num + 1,
                        "text": text,
                        "method": "pymupdf",
                        "char_count": char_count
                    })
                else:
                    # Mark for OCR
                    ocr_pages_indices.append(page_num)
                    page_results.append({
                        "page_num": page_num + 1,
                        "text": None,  # Will be filled by OCR
                        "method": "ocr_pending",
                        "char_count": 0
                    })
            
            # Run SarvamAI OCR if any pages need it
            ocr_time = 0
            if ocr_pages_indices:
                ocr_start = time.time()
                
                # Use SarvamAI to OCR the entire PDF
                ocr_content = self._run_sarvam_ocr(pdf_path)
                ocr_time = time.time() - ocr_start
                
                if ocr_content:
                    # Clean the markdown output
                    cleaned_content = self._clean_ocr_markdown(ocr_content)
                    
                    # Parse OCR content by pages if possible
                    ocr_pages_content = self._parse_ocr_pages(cleaned_content, len(doc))
                    
                    # Merge OCR results with existing page results
                    for page_num in ocr_pages_indices:
                        page_content = ocr_pages_content.get(page_num, "")
                        if page_content:
                            page_results[page_num]["text"] = page_content
                            page_results[page_num]["method"] = "ocr"
                            page_results[page_num]["char_count"] = len(page_content.strip())
                        else:
                            # If we can't parse by page, use entire OCR content for first page
                            if page_num == ocr_pages_indices[0] and cleaned_content:
                                page_results[page_num]["text"] = cleaned_content
                                page_results[page_num]["method"] = "ocr"
                                page_results[page_num]["char_count"] = len(cleaned_content.strip())
                            else:
                                page_results[page_num]["method"] = "ocr_failed"
                else:
                    # Mark all OCR pages as failed
                    for page_num in ocr_pages_indices:
                        page_results[page_num]["method"] = "ocr_failed"
            
            # Format final output
            if is_slides:
                content = self._format_slides(page_results, doc)
            else:
                content = self._format_document(page_results)
            
            # Count statistics
            ocr_count = sum(1 for p in page_results if p["method"] == "ocr")
            text_count = sum(1 for p in page_results if p["method"] == "pymupdf")
            failed_count = sum(1 for p in page_results if p["method"] == "ocr_failed")
            
            return {
                "content": content,
                "total_pages": len(doc),
                "ocr_pages": ocr_count,
                "text_pages": text_count,
                "failed_pages": failed_count,
                "is_slides": is_slides,
                "creator": metadata.get("creator", "unknown"),
                "orientation": metadata.get("orientation", "portrait"),
                "ocr_time_seconds": round(ocr_time, 2),
                "page_details": page_results
            }
            
        finally:
            doc.close()
    
    def _run_sarvam_ocr(self, pdf_path: Path) -> Optional[str]:
        """
        Run SarvamAI Document Intelligence OCR on the PDF.
        
        Returns:
            Extracted markdown content or None if failed
        """
        try:
            # Create a Document Intelligence job
            job = self.sarvam_client.document_intelligence.create_job(
                language="en-IN",
                output_format="md"
            )
            
            # Upload the PDF
            job.upload_file(str(pdf_path))
            
            # Start processing
            job.start()
            
            # Wait for completion
            status = job.wait_until_complete()
            
            if status.job_state != "completed":
                print(f"SarvamAI OCR job failed with state: {status.job_state}")
                return None
            
            # Download output to temp directory
            with tempfile.TemporaryDirectory() as temp_dir:
                output_zip_path = Path(temp_dir) / "ocr_output.zip"
                job.download_output(str(output_zip_path))
                
                # Extract markdown from ZIP
                content = self._extract_markdown_from_zip(output_zip_path)
                return content
                
        except Exception as e:
            print(f"SarvamAI OCR failed: {e}")
            return None
    
    def _extract_markdown_from_zip(self, zip_path: Path) -> Optional[str]:
        """Extract markdown content from SarvamAI output ZIP file."""
        try:
            with zipfile.ZipFile(zip_path, 'r') as zf:
                # Find markdown files in the ZIP
                md_files = [f for f in zf.namelist() if f.endswith('.md')]
                
                if not md_files:
                    print("No markdown files found in OCR output ZIP")
                    return None
                
                # Read all markdown files and concatenate
                contents = []
                for md_file in sorted(md_files):
                    content = zf.read(md_file).decode('utf-8')
                    contents.append(content)
                
                return "\n\n".join(contents)
                
        except Exception as e:
            print(f"Failed to extract markdown from ZIP: {e}")
            return None
    
    def _clean_ocr_markdown(self, content: str) -> str:
        """
        Clean the OCR markdown output.
        
        Removes:
        - Image references (![](...)  and <img> tags)
        - Excessive whitespace
        - Empty headers
        - Garbage characters
        """
        if not content:
            return ""
        
        # Remove markdown image syntax: ![alt](path) or ![](path)
        content = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', content)
        
        # Remove HTML img tags
        content = re.sub(r'<img[^>]*/?>', '', content, flags=re.IGNORECASE)
        
        # Remove base64 encoded images
        content = re.sub(r'!\[[^\]]*\]\(data:image[^)]*\)', '', content)
        
        # Remove empty markdown links that might remain
        content = re.sub(r'\[\]\([^)]*\)', '', content)
        
        # Remove lines that are just image placeholders
        content = re.sub(r'^.*\[image\].*$', '', content, flags=re.MULTILINE | re.IGNORECASE)
        content = re.sub(r'^.*\[figure\].*$', '', content, flags=re.MULTILINE | re.IGNORECASE)
        
        # Remove empty headers (headers with only whitespace)
        content = re.sub(r'^#{1,6}\s*$', '', content, flags=re.MULTILINE)
        
        # Remove horizontal rules that might be excessive
        content = re.sub(r'(\n-{3,}\n){2,}', '\n---\n', content)
        content = re.sub(r'(\n\*{3,}\n){2,}', '\n***\n', content)
        
        # Normalize whitespace - remove excessive blank lines
        content = re.sub(r'\n{4,}', '\n\n\n', content)
        
        # Remove lines with only special characters (artifacts)
        content = re.sub(r'^[^\w\s]{5,}$', '', content, flags=re.MULTILINE)
        
        # Clean up spaces within lines
        content = re.sub(r'[ \t]+', ' ', content)
        
        # Strip leading/trailing whitespace from each line
        lines = [line.strip() for line in content.split('\n')]
        content = '\n'.join(lines)
        
        # Remove multiple consecutive empty lines again
        content = re.sub(r'\n{3,}', '\n\n', content)
        
        return content.strip()
    
    def _parse_ocr_pages(self, content: str, total_pages: int) -> Dict[int, str]:
        """
        Try to parse OCR content into separate pages.
        
        Looks for page markers like:
        - "Page X" or "Page X of Y"
        - "--- Page X ---"
        - Page break markers
        
        Returns:
            {page_index: content} mapping (0-indexed)
        """
        pages = {}
        
        # Try to split by common page markers
        page_patterns = [
            r'---\s*Page\s+(\d+)\s*---',
            r'^\s*Page\s+(\d+)\s*(of\s+\d+)?\s*$',
            r'^\s*#\s*Page\s+(\d+)',
            r'\n\n---\n\n',  # Simple horizontal rule as page break
        ]
        
        # First, try to split by explicit page markers
        for pattern in page_patterns[:3]:
            matches = list(re.finditer(pattern, content, re.MULTILINE | re.IGNORECASE))
            if len(matches) >= 2:  # Found at least 2 page markers
                for i, match in enumerate(matches):
                    page_num = int(match.group(1)) - 1  # Convert to 0-indexed
                    start = match.end()
                    end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
                    page_content = content[start:end].strip()
                    if page_content:
                        pages[page_num] = page_content
                
                if pages:
                    return pages
        
        # If no page markers found, try to split evenly by content
        if total_pages > 1:
            # Split by horizontal rules or double newlines
            sections = re.split(r'\n\n---\n\n|\n{4,}', content)
            sections = [s.strip() for s in sections if s.strip()]
            
            if len(sections) >= total_pages // 2:
                # Distribute sections across pages
                for i, section in enumerate(sections):
                    page_idx = min(i, total_pages - 1)
                    if page_idx in pages:
                        pages[page_idx] += "\n\n" + section
                    else:
                        pages[page_idx] = section
        
        # If still no pages parsed, return entire content as page 0
        if not pages and content:
            pages[0] = content
        
        return pages
    
    def _get_pdf_metadata(self, doc: fitz.Document) -> Dict:
        """Extract PDF metadata."""
        metadata = {}
        
        # Basic metadata
        if doc.metadata:
            metadata["creator"] = doc.metadata.get("creator", "")
            metadata["producer"] = doc.metadata.get("producer", "")
            metadata["title"] = doc.metadata.get("title", "")
        
        # Get page dimensions from first page
        if len(doc) > 0:
            page = doc[0]
            rect = page.rect
            width, height = rect.width, rect.height
            metadata["orientation"] = "landscape" if width > height else "portrait"
            metadata["page_width"] = width
            metadata["page_height"] = height
        
        return metadata
    
    def _detect_slides(self, doc: fitz.Document, metadata: Dict) -> bool:
        """
        Detect if PDF is likely slide-based (e.g., from PowerPoint).
        
        Heuristics:
        - Creator contains "PowerPoint" or "Keynote"
        - Landscape orientation
        - Page count between 5-100
        - Low text density (<500 chars/page average)
        """
        # Check creator
        creator = metadata.get("creator", "").lower()
        producer = metadata.get("producer", "").lower()
        
        if any(kw in creator or kw in producer 
               for kw in ["powerpoint", "keynote", "slides", "presentation", "impress"]):
            return True
        
        # Check orientation
        is_landscape = metadata.get("orientation") == "landscape"
        
        # Check page count
        page_count = len(doc)
        typical_slide_count = 5 <= page_count <= 100
        
        # Check text density (sample first 5 pages)
        sample_pages = min(5, len(doc))
        total_chars = 0
        for i in range(sample_pages):
            text = doc[i].get_text()
            total_chars += self._count_meaningful_chars(text)
        
        avg_chars = total_chars / sample_pages if sample_pages > 0 else 0
        low_text_density = avg_chars < 500
        
        # Slides if landscape AND (low density OR typical count)
        if is_landscape and (low_text_density or typical_slide_count):
            return True
        
        # Slides if very low density AND typical slide count
        if avg_chars < 200 and typical_slide_count:
            return True
        
        return False
    
    def _count_meaningful_chars(self, text: str) -> int:
        """Count meaningful characters (excluding whitespace)."""
        if not text:
            return 0
        # Remove whitespace and count
        cleaned = re.sub(r'\s+', '', text)
        return len(cleaned)
    
    def _format_document(self, page_results: List[Dict]) -> str:
        """Format as continuous document with page markers."""
        parts = []
        
        for page in page_results:
            if page["text"]:
                parts.append(f"--- Page {page['page_num']} ---\n{page['text']}")
        
        return "\n\n".join(parts)
    
    def _format_slides(self, page_results: List[Dict], doc: fitz.Document) -> str:
        """
        Format as slides with structure preserved.
        
        Attempts to identify:
        - Slide title (largest text, usually at top)
        - Bullet points
        - Other content
        """
        parts = []
        
        for page in page_results:
            page_num = page["page_num"]
            text = page["text"]
            
            if not text:
                parts.append(f"--- Slide {page_num} ---\n[Content could not be extracted]")
                continue
            
            # Try to extract structured slide content
            structured = self._extract_slide_structure(text, doc[page_num - 1])
            
            slide_content = [f"--- Slide {page_num} ---"]
            
            if structured["title"]:
                slide_content.append(f"\n### {structured['title']}")
            
            if structured["bullets"]:
                slide_content.append("")
                for bullet in structured["bullets"]:
                    slide_content.append(f"- {bullet}")
            
            if structured["other"]:
                slide_content.append("")
                slide_content.append(structured["other"])
            
            parts.append("\n".join(slide_content))
        
        return "\n\n".join(parts)
    
    def _extract_slide_structure(self, text: str, page: fitz.Page) -> Dict:
        """
        Extract slide structure from text.
        
        Returns:
            {"title": str, "bullets": List[str], "other": str}
        """
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        if not lines:
            return {"title": None, "bullets": [], "other": ""}
        
        # Try to use text blocks with position info
        try:
            blocks = page.get_text("blocks")
            if blocks:
                # Sort by y-position (top to bottom)
                sorted_blocks = sorted(blocks, key=lambda b: b[1])
                
                # First block is likely title
                title = None
                for block in sorted_blocks[:2]:
                    block_text = block[4].strip() if len(block) > 4 else ""
                    if block_text and len(block_text) < 100:  # Titles are short
                        title = block_text.replace('\n', ' ')
                        break
                
                if title:
                    # Remove title from lines if found
                    lines = [l for l in lines if l not in title]
        except Exception:
            # Fallback: first non-empty short line is title
            title = None
            for i, line in enumerate(lines):
                if len(line) < 100 and len(line.split()) <= 10:
                    title = line
                    lines = lines[i+1:]
                    break
        
        # Identify bullets
        bullet_patterns = [r'^[-•●○◦▪▸►]\s*', r'^\d+[\.\)]\s*', r'^[a-zA-Z][\.\)]\s*']
        bullets = []
        other_lines = []
        
        for line in lines:
            is_bullet = False
            for pattern in bullet_patterns:
                if re.match(pattern, line):
                    cleaned = re.sub(pattern, '', line)
                    bullets.append(cleaned)
                    is_bullet = True
                    break
            
            if not is_bullet:
                # Check if line looks like a bullet without marker
                if line[0].isupper() and len(line) < 200:
                    bullets.append(line)
                else:
                    other_lines.append(line)
        
        return {
            "title": title,
            "bullets": bullets,
            "other": '\n'.join(other_lines)
        }


def extract_pdf_with_ocr(pdf_path: Path, session_storage=None) -> Dict:
    """
    Convenience function to extract PDF with OCR support.
    
    Returns full extraction result with metadata.
    """
    extractor = PDFOCRExtractor()
    return extractor.extract_pdf(pdf_path)
