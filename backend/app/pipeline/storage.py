"""
Session storage management for RAG Pipeline.
Handles local file storage for session data.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

from ..config import STORAGE_BASE_DIR


class SessionStorage:
    """Manages local storage for a pipeline session in the project folder."""
    
    def __init__(self, session_id: str = None, base_dir: str = None):
        self.session_id = session_id or f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        # Use configured base directory or current working directory
        self.base_dir = Path(base_dir) if base_dir else (Path(STORAGE_BASE_DIR) if STORAGE_BASE_DIR else Path.cwd())
        self.session_dir = self.base_dir / f"rag_session_{self.session_id}"
        
        # Define subdirectories
        self.dirs = {
            "raw_web": self.session_dir / "raw" / "web",
            "raw_pdf": self.session_dir / "raw" / "pdf",
            "cleaned_web": self.session_dir / "cleaned" / "web",
            "cleaned_pdf": self.session_dir / "cleaned" / "pdf",
            "chunks": self.session_dir / "chunks",
            "metadata": self.session_dir / "metadata"
        }
        
    def create_structure(self) -> Path:
        """Create all required directories."""
        for name, path in self.dirs.items():
            path.mkdir(parents=True, exist_ok=True)
        print(f"✅ Session storage created: {self.session_dir}")
        return self.session_dir
    
    def get_url_hash(self, url: str) -> str:
        """Generate a unique hash for a URL."""
        return hashlib.md5(url.encode()).hexdigest()[:12]
    
    def save_raw_content(self, url: str, content: str, source_type: str = "web") -> Path:
        """Save raw extracted content."""
        url_hash = self.get_url_hash(url)
        dir_key = f"raw_{source_type}"
        file_path = self.dirs[dir_key] / f"{url_hash}.md"
        file_path.write_text(content, encoding="utf-8")
        return file_path
    
    def save_cleaned_content(self, url: str, content: str, source_type: str = "web") -> Path:
        """Save cleaned content."""
        url_hash = self.get_url_hash(url)
        dir_key = f"cleaned_{source_type}"
        file_path = self.dirs[dir_key] / f"{url_hash}.md"
        file_path.write_text(content, encoding="utf-8")
        return file_path
    
    def save_chunks(self, url: str, chunks: List[Dict]) -> Path:
        """Save chunks as JSON."""
        url_hash = self.get_url_hash(url)
        file_path = self.dirs["chunks"] / f"{url_hash}_chunks.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(chunks, f, indent=2)
        return file_path
    
    def load_manifest(self) -> Dict:
        """Load the session manifest."""
        manifest_path = self.dirs["metadata"] / "session_manifest.json"
        if manifest_path.exists():
            with open(manifest_path, "r") as f:
                return json.load(f)
        return {"session_id": self.session_id, "sources": [], "created_at": datetime.now().isoformat()}
    
    def save_manifest(self, manifest: Dict) -> Path:
        """Save the session manifest."""
        manifest_path = self.dirs["metadata"] / "session_manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        return manifest_path


# Global storage instance (created per session)
_storage_instances: Dict[str, SessionStorage] = {}


def get_storage(session_id: str = None) -> SessionStorage:
    """Get or create a storage instance for a session."""
    global _storage_instances
    
    if session_id is None:
        session_id = f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    if session_id not in _storage_instances:
        storage = SessionStorage(session_id)
        storage.create_structure()
        _storage_instances[session_id] = storage
    
    return _storage_instances[session_id]


def cleanup_storage(session_id: str):
    """Remove storage instance from cache."""
    global _storage_instances
    if session_id in _storage_instances:
        del _storage_instances[session_id]
