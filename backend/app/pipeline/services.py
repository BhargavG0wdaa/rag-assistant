"""
Service wrappers for external APIs.
Contains: GroqLLM, TavilyService, PineconeService, EmbeddingService
"""

import json
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse

from groq import Groq
from tavily import TavilyClient
from pinecone import Pinecone, ServerlessSpec
from sentence_transformers import SentenceTransformer


from app.config import (
    GROQ_API_KEY, GROQ_MODEL,
    TAVILY_API_KEY,
    PINECONE_API_KEY, PINECONE_INDEX_NAME, PINECONE_CLOUD, PINECONE_REGION,
    EMBEDDING_MODEL, EMBEDDING_DIMENSION
)

class GroqLLM:
    """Wrapper for Groq LLM client using native Groq SDK."""
    
    def __init__(self, model: str = None, api_key: str = None):
        self.model = model or GROQ_MODEL
        self.api_key = api_key or GROQ_API_KEY
        
        # Use native Groq SDK
        self.client = Groq(api_key=self.api_key)
    
    def generate(self, prompt: str, system_prompt: str = None) -> str:
        """Generate a response from the LLM."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages
        )
        return response.choices[0].message.content
    
    def generate_json(self, prompt: str, system_prompt: str = None) -> dict:
        """Generate a JSON response from the LLM."""
        response = self.generate(prompt, system_prompt)
        # Try to extract JSON from the response
        try:
            # Find JSON in response (handle markdown code blocks)
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0]
            else:
                json_str = response
            return json.loads(json_str.strip())
        except json.JSONDecodeError:
            return {"raw_response": response, "error": "Failed to parse JSON"}


class TavilyService:
    """Wrapper for Tavily Search and Extract APIs."""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or TAVILY_API_KEY
        self.client = TavilyClient(api_key=self.api_key)
    
    def search(self, query: str, max_results: int = 10, search_depth: str = "advanced") -> List[Dict]:
        """
        Search the web for relevant results.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            search_depth: "basic" or "advanced"
            
        Returns:
            List of search results with url, title, content
        """
        response = self.client.search(
            query=query,
            max_results=max_results,
            search_depth=search_depth
        )
        return response.get("results", [])
    
    def search_site(self, domain: str, query: str, max_results: int = 10) -> List[Dict]:
        """Search within a specific domain."""
        site_query = f"site:{domain} {query}"
        return self.search(site_query, max_results)
    
    def extract(self, urls: List[str]) -> Dict[str, Any]:
        """
        Extract content from URLs as clean markdown.
        
        Args:
            urls: List of URLs to extract content from
            
        Returns:
            Dictionary with extraction results per URL
        """
        response = self.client.extract(urls=urls)
        return response
    
    def extract_domains(self, results: List[Dict]) -> List[str]:
        """Extract unique root domains from search results."""
        domains = set()
        for result in results:
            url = result.get("url", "")
            parsed = urlparse(url)
            domain = parsed.netloc
            if domain:
                # Remove www. prefix if present
                domain = domain.replace("www.", "")
                domains.add(domain)
        return list(domains)


class PineconeService:
    """Wrapper for Pinecone vector database operations."""
    
    def __init__(self, api_key: str = None, index_name: str = None, dimension: int = None):
        self.api_key = api_key or PINECONE_API_KEY
        self.index_name = index_name or PINECONE_INDEX_NAME
        self.dimension = dimension or EMBEDDING_DIMENSION
        
        self.pc = Pinecone(api_key=self.api_key)
        self.index = None
        
    def create_or_connect_index(self) -> bool:
        """Create index if it doesn't exist, or connect to existing one."""
        existing_indexes = [idx.name for idx in self.pc.list_indexes()]
        
        if self.index_name not in existing_indexes:
            print(f"Creating new Pinecone index: {self.index_name}")
            self.pc.create_index(
                name=self.index_name,
                dimension=self.dimension,
                metric="cosine",
                spec=ServerlessSpec(
                    cloud=PINECONE_CLOUD,
                    region=PINECONE_REGION
                )
            )
            print(f"✅ Created index: {self.index_name}")
        else:
            print(f"✅ Connected to existing index: {self.index_name}")
        
        self.index = self.pc.Index(self.index_name)
        return True
    
    def check_source_exists(self, url_hash: str, namespace: str = "default") -> bool:
        """Check if a source URL already exists in the registry."""
        try:
            response = self.index.fetch(ids=[url_hash], namespace=namespace)
            return len(response.get("vectors", {})) > 0
        except Exception as e:
            print(f"Error checking source: {e}")
            return False
    
    def register_source(self, url_hash: str, metadata: Dict, namespace: str = "default"):
        """Register a new source in the source registry."""
        # Create a dummy vector for the registry (not used for similarity search)
        dummy_vector = [0.0] * self.dimension
        self.index.upsert(
            vectors=[{
                "id": url_hash,
                "values": dummy_vector,
                "metadata": metadata
            }],
            namespace=namespace
        )
    
    def upsert_vectors(self, vectors: List[Dict], namespace: str = "default", batch_size: int = 100):
        """Upsert vectors to Pinecone in batches."""
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            self.index.upsert(vectors=batch, namespace=namespace)
        return len(vectors)
    
    def get_stats(self) -> Dict:
        """Get index statistics."""
        return self.index.describe_index_stats()
    
    def query(self, vector: List[float], namespace: str = "default",
              top_k: int = 10, include_metadata: bool = True) -> Dict:
        """Query Pinecone for similar vectors. Returns {"matches": [...]}."""
        try:
            response = self.index.query(
                vector=vector,
                namespace=namespace,
                top_k=top_k,
                include_metadata=include_metadata,
            )
            matches = []
            raw = response.matches if hasattr(response, "matches") else response.get("matches", [])
            for m in (raw or []):
                entry: Dict[str, Any] = {
                    "id":    m.id    if hasattr(m, "id")    else m.get("id", ""),
                    "score": m.score if hasattr(m, "score") else m.get("score", 0),
                }
                if include_metadata:
                    meta = m.metadata if hasattr(m, "metadata") else m.get("metadata", {})
                    entry["metadata"] = dict(meta) if meta else {}
                matches.append(entry)
            return {"matches": matches}
        except Exception as e:
            print(f"Pinecone query error: {e}")
            return {"matches": []}

    def delete_namespace(self, namespace: str) -> bool:
        """Delete all vectors in a namespace."""
        try:
            self.index.delete(delete_all=True, namespace=namespace)
            print(f"🗑️ Deleted all vectors in namespace: {namespace}")
            return True
        except Exception as e:
            print(f"Error deleting namespace {namespace}: {e}")
            return False


class EmbeddingService:
    """Wrapper for Sentence Transformers embedding model."""
    
    def __init__(self, model_name: str = None):
        self.model_name = model_name or EMBEDDING_MODEL
        print(f"Loading embedding model: {self.model_name}...")
        self.model = SentenceTransformer(self.model_name)
        self.dimension = self.model.get_sentence_embedding_dimension()
        print(f"✅ Embedding model loaded! Dimension: {self.dimension}")
    
    def embed(self, texts: List[str], batch_size: int = 32) -> List[List[float]]:
        """
        Generate embeddings for a list of texts.
        
        Args:
            texts: List of text strings to embed
            batch_size: Batch size for encoding
            
        Returns:
            List of embedding vectors
        """
        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=True,
            convert_to_numpy=True
        )
        return embeddings.tolist()
    
    def embed_single(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()


# Singleton instances (initialized on first import when keys are available)
_llm_instance: Optional[GroqLLM] = None
_tavily_instance: Optional[TavilyService] = None
_pinecone_instance: Optional[PineconeService] = None
_embedding_instance: Optional[EmbeddingService] = None


def get_llm() -> Optional[GroqLLM]:
    """Get the global LLM instance."""
    global _llm_instance
    if _llm_instance is None and GROQ_API_KEY:
        _llm_instance = GroqLLM()
    return _llm_instance


def get_tavily() -> Optional[TavilyService]:
    """Get the global Tavily instance."""
    global _tavily_instance
    if _tavily_instance is None and TAVILY_API_KEY:
        _tavily_instance = TavilyService()
    return _tavily_instance


def get_pinecone() -> Optional[PineconeService]:
    """Get the global Pinecone instance."""
    global _pinecone_instance
    if _pinecone_instance is None and PINECONE_API_KEY:
        _pinecone_instance = PineconeService()
        _pinecone_instance.create_or_connect_index()
    return _pinecone_instance


def get_embedding_service() -> Optional[EmbeddingService]:
    """Get the global embedding service instance."""
    global _embedding_instance
    if _embedding_instance is None:
        _embedding_instance = EmbeddingService()
    return _embedding_instance
