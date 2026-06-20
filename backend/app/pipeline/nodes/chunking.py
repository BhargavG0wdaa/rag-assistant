"""
Chunking Module for RAG Pipeline.
Uses LangChain MarkdownHeaderTextSplitter + RecursiveCharacterTextSplitter.
"""

from typing import List, Dict
from urllib.parse import urlparse

from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter
)

from app.pipeline.state import PipelineState
from app.pipeline.storage import get_storage
from app.pipeline.nodes.sprint1 import log_agent_action
from app.config import (
    CHUNK_SIZE_CHARS,
    CHUNK_OVERLAP_CHARS,
    MIN_CHUNK_SIZE_CHARS
)


class MarkdownChunker:
    """
    Two-stage markdown chunking:
    1. Split by headers to preserve document structure
    2. Further split large sections with recursive splitter
    """
    
    def __init__(
        self,
        max_chunk_size: int = None,
        chunk_overlap: int = None,
        min_chunk_size: int = None
    ):
        """
        Args:
            max_chunk_size: Target chunk size in characters
            chunk_overlap: Overlap between chunks
            min_chunk_size: Minimum chunk size (smaller chunks are merged)
        """
        self.max_chunk_size = max_chunk_size or CHUNK_SIZE_CHARS
        self.chunk_overlap = chunk_overlap or CHUNK_OVERLAP_CHARS
        self.min_chunk_size = min_chunk_size or MIN_CHUNK_SIZE_CHARS
        
        # Stage 1: Header-based splitting
        self.headers_to_split_on = [
            ("#", "h1"),
            ("##", "h2"),
            ("###", "h3"),
            ("####", "h4"),
            ("#####", "h5"),
        ]
        
        self.header_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=self.headers_to_split_on,
            strip_headers=False  # Keep headers for context
        )
        
        # Stage 2: Recursive splitting for large sections
        self.recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.max_chunk_size,
            chunk_overlap=self.chunk_overlap,
            length_function=len,
            separators=[
                "\n\n\n",    # Multiple blank lines
                "\n\n",      # Paragraph breaks
                "\n",        # Line breaks
                ". ",        # Sentences
                "! ",
                "? ",
                "; ",
                ", ",
                " ",         # Words
                ""
            ],
            is_separator_regex=False
        )
    
    def chunk(self, markdown_text: str, base_metadata: dict = None) -> List[Dict]:
        """
        Chunk markdown text using two-stage approach.
        
        Args:
            markdown_text: Input markdown
            base_metadata: Base metadata to include in all chunks
            
        Returns:
            List of chunk dicts: [{text, metadata}]
        """
        base_metadata = base_metadata or {}
        
        # Stage 1: Split by headers
        try:
            header_chunks = self.header_splitter.split_text(markdown_text)
        except Exception as e:
            # Fallback if header splitting fails
            print(f"Header splitting failed: {e}. Using recursive splitter only.")
            header_chunks = [type('obj', (object,), {
                'page_content': markdown_text,
                'metadata': {}
            })]
        
        # Stage 2: Further split large chunks
        final_chunks = []
        
        for doc in header_chunks:
            content = doc.page_content
            header_metadata = doc.metadata  # Contains h1, h2, h3, etc.
            
            # Check if this section needs further splitting
            if len(content) <= self.max_chunk_size:
                # Small enough - use as single chunk
                final_chunks.append({
                    'text': content,
                    'metadata': {
                        **base_metadata,
                        **header_metadata,
                        'char_count': len(content)
                    }
                })
            else:
                # Too large - split recursively
                sub_chunks = self.recursive_splitter.split_text(content)
                
                for sub_chunk in sub_chunks:
                    # Skip very small chunks (usually artifacts)
                    if len(sub_chunk.strip()) < self.min_chunk_size:
                        continue
                    
                    final_chunks.append({
                        'text': sub_chunk,
                        'metadata': {
                            **base_metadata,
                            **header_metadata,
                            'char_count': len(sub_chunk),
                            'was_split': True  # Flag for large section splits
                        }
                    })
        
        return final_chunks
    
    def add_chunk_indices(self, chunks: List[Dict]) -> List[Dict]:
        """
        Add chunk_index and total_chunks to metadata.
        """
        total = len(chunks)
        for idx, chunk in enumerate(chunks):
            chunk['metadata']['chunk_index'] = idx
            chunk['metadata']['total_chunks'] = total
        return chunks


def chunk_content(state: PipelineState) -> dict:
    """
    Split cleaned content into chunks using LangChain markdown-aware chunking.
    
    Strategy:
    1. Use MarkdownHeaderTextSplitter to split by headers
    2. Further split large sections with RecursiveCharacterTextSplitter
    3. Preserve heading hierarchy in metadata
    
    Input: state.cleaning_results, state.sources_to_process
    Output: state.chunking_results {url: {chunks: [...]}}
    """
    cleaning_results = state.get("cleaning_results", {})
    sources_to_process = state.get("sources_to_process", [])
    subject = state.get("subject", "")
    selected_sub_subjects = state.get("selected_sub_subjects", [])
    session_id = state.get("session_id", "")
    storage = get_storage(session_id)
    
    log_entry = log_agent_action(state, "chunk_content", "started",
                                  f"Chunking content for {len(sources_to_process)} sources")
    
    chunking_results = {}
    total_chunks = 0
    
    # Initialize chunker
    chunker = MarkdownChunker(
        max_chunk_size=CHUNK_SIZE_CHARS,
        chunk_overlap=CHUNK_OVERLAP_CHARS,
        min_chunk_size=MIN_CHUNK_SIZE_CHARS
    )
    
    for url in sources_to_process:
        result = cleaning_results.get(url, {})
        if result.get("status") != "success":
            chunking_results[url] = {
                "status": "skipped",
                "chunks": [],
                "reason": "Cleaning failed"
            }
            continue
        
        content = result["cleaned_content"]
        
        # Extract domain from URL
        parsed_url = urlparse(url)
        domain = parsed_url.netloc.replace("www.", "")
        
        # Determine source type
        source_type = "pdf" if url.lower().endswith(".pdf") else "webpage"
        
        # Base metadata for all chunks from this source
        base_metadata = {
            "source_url": url,
            "source_type": source_type,
            "domain": domain,
            "subject": subject,
            "sub_subjects": selected_sub_subjects,
            "session_id": session_id,
        }
        
        try:
            # Chunk the content
            raw_chunks = chunker.chunk(content, base_metadata)
            
            # Add chunk indices
            raw_chunks = chunker.add_chunk_indices(raw_chunks)
            
            # Convert to pipeline format with chunk IDs
            chunks = []
            for chunk_data in raw_chunks:
                chunk = {
                    "chunk_id": f"{storage.get_url_hash(url)}_chunk_{len(chunks)}",
                    "text": chunk_data["text"],
                    "metadata": chunk_data["metadata"]
                }
                chunks.append(chunk)
            
            # Save chunks to file
            storage.save_chunks(url, chunks)
            
            chunking_results[url] = {
                "status": "success",
                "chunks": chunks,
                "chunk_count": len(chunks)
            }
            total_chunks += len(chunks)
            
        except Exception as e:
            chunking_results[url] = {
                "status": "failed",
                "chunks": [],
                "reason": str(e)
            }
    
    complete_log = log_agent_action(state, "chunk_content", "completed",
                                    f"Created {total_chunks} chunks from {len(sources_to_process)} sources")
    
    return {
        "chunking_results": chunking_results,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "uploading"
    }
