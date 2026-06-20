"""
Pipeline Runner and Session Manager.
Contains RAGPipelineRunner and SessionManager for FastAPI integration.
"""

import json
import threading
import time
from datetime import datetime
from queue import Queue, Empty
from typing import Dict, List, Optional, Any, Callable

from langgraph.types import Command

from .state import PipelineState, AgentLogEntry, create_initial_state
from .graph import get_compiled_pipeline
from .storage import get_storage, cleanup_storage


class RAGPipelineRunner:
    """
    Helper class to run the RAG pipeline with human-in-the-loop support.
    
    Usage:
        runner = RAGPipelineRunner("Machine Learning", project_id="42")
        runner.start()
        # Pipeline pauses at first interrupt
        print(runner.get_pending_selection())
        runner.resume(["Neural Networks", "Deep Learning"])
        # Continue until next interrupt or completion
    """
    
    def __init__(self, subject: str, session_id: str = None, project_id: str = "", on_state_update: Callable = None):
        self.subject = subject
        self.session_id = session_id or f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.project_id = project_id
        self.on_state_update = on_state_update  # callback(state_snapshot)
        self.config = {"configurable": {"thread_id": self.session_id}}
        self.current_state: Optional[PipelineState] = None
        self.interrupt_data: Optional[Dict] = None
        self.pipeline = get_compiled_pipeline()
        
        # Initialize storage for this session
        self.storage = get_storage(self.session_id)
        
    def start(self) -> dict:
        """Start the pipeline with the given subject."""
        initial_state = create_initial_state(self.subject, self.session_id, self.project_id)
        
        print(f"🚀 Starting RAG Pipeline")
        print(f"   Subject: {self.subject}")
        print(f"   Session ID: {self.session_id}")
        print(f"   Project ID: {self.project_id}")
        print("-" * 40)
        
        try:
            # Run until first interrupt
            for event in self.pipeline.stream(initial_state, self.config, stream_mode="values"):
                self.current_state = event
                if self.on_state_update:
                    self.on_state_update(event)
                
            # Check for interrupt
            state = self.pipeline.get_state(self.config)
            if state.next:
                self.interrupt_data = state.tasks[0].interrupts[0].value if state.tasks and state.tasks[0].interrupts else None
                print(f"\n⏸️ Pipeline paused - waiting for user input")
                if self.interrupt_data:
                    print(f"   Type: {self.interrupt_data.get('type', 'unknown')}")
                    print(f"   Message: {self.interrupt_data.get('message', '')}")
                return {"status": "interrupted", "data": self.interrupt_data, "state": self.current_state}
            else:
                print(f"\n✅ Pipeline completed!")
                return {"status": "completed", "state": self.current_state}
                
        except Exception as e:
            print(f"\n❌ Pipeline error: {e}")
            return {"status": "error", "error": str(e)}
    
    def get_pending_selection(self) -> Optional[Dict]:
        """Get the current pending selection details."""
        if self.interrupt_data:
            return self.interrupt_data
        
        state = self.pipeline.get_state(self.config)
        if state.tasks and state.tasks[0].interrupts:
            return state.tasks[0].interrupts[0].value
        return None
    
    def resume(self, selection) -> dict:
        """Resume the pipeline with user selection."""
        print(f"\n▶️ Resuming pipeline with selection: {selection if len(str(selection)) < 100 else str(selection)[:100] + '...'}")
        
        try:
            # Resume with the selection using Command
            for event in self.pipeline.stream(
                Command(resume=selection),
                self.config,
                stream_mode="values"
            ):
                self.current_state = event
                if self.on_state_update:
                    self.on_state_update(event)
            
            # Check for another interrupt
            state = self.pipeline.get_state(self.config)
            if state.next:
                self.interrupt_data = state.tasks[0].interrupts[0].value if state.tasks and state.tasks[0].interrupts else None
                print(f"\n⏸️ Pipeline paused again - waiting for user input")
                if self.interrupt_data:
                    print(f"   Type: {self.interrupt_data.get('type', 'unknown')}")
                    print(f"   Message: {self.interrupt_data.get('message', '')}")
                return {"status": "interrupted", "data": self.interrupt_data, "state": self.current_state}
            else:
                print(f"\n✅ Pipeline completed!")
                return {"status": "completed", "state": self.current_state}
                
        except Exception as e:
            print(f"\n❌ Pipeline error: {e}")
            return {"status": "error", "error": str(e)}
    
    def get_state(self) -> Optional[PipelineState]:
        """Get the current pipeline state."""
        return self.current_state
    
    def get_agent_log(self) -> List[AgentLogEntry]:
        """Get the agent monitoring log."""
        if self.current_state:
            return self.current_state.get("agent_log", [])
        return []
    
    def print_status(self):
        """Print current pipeline status."""
        if not self.current_state:
            print("Pipeline not started")
            return
            
        print("\n" + "=" * 50)
        print("📊 PIPELINE STATUS")
        print("=" * 50)
        print(f"Session ID: {self.current_state.get('session_id')}")
        print(f"Subject: {self.current_state.get('subject')}")
        print(f"Status: {self.current_state.get('pipeline_status')}")
        print(f"Sub-subjects: {len(self.current_state.get('sub_subjects', []))}")
        print(f"Selected sub-subjects: {len(self.current_state.get('selected_sub_subjects', []))}")
        print(f"Discovered domains: {sum(len(d) for d in self.current_state.get('discovered_domains', {}).values())}")
        print(f"Selected domains: {len(self.current_state.get('selected_domains', []))}")
        print(f"Sources to process: {len(self.current_state.get('sources_to_process', []))}")
        print(f"Agent log entries: {len(self.current_state.get('agent_log', []))}")
        print("=" * 50)


class SessionManager:
    """
    Manages all active pipeline sessions for FastAPI integration.
    
    Handles:
    - Session lifecycle (create, resume, cleanup)
    - Background thread execution
    - Inter-thread communication for human-in-the-loop
    - SSE event queues for real-time status streaming
    """
    
    def __init__(self):
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.lock = threading.Lock()
        
        # Start cleanup thread
        self._cleanup_thread = threading.Thread(target=self._cleanup_old_sessions, daemon=True)
        self._cleanup_thread.start()
    
    def create_session(self, subject: str, session_id: str = None, project_id: str = "") -> str:
        """Create a new pipeline session."""
        if session_id is None:
            session_id = f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Track how many log entries we've already pushed via SSE
        log_cursor = {"count": 0}
        _sid = session_id  # capture for closure
        
        def on_state_update(state):
            """Push new agent log entries as SSE events."""
            agent_log = state.get("agent_log", [])
            new_entries = agent_log[log_cursor["count"]:]
            for entry in new_entries:
                self._push_sse_event(_sid, "log", {
                    "node_name": entry.get("node_name", ""),
                    "status": entry.get("status", ""),
                    "message": entry.get("message", ""),
                })
            log_cursor["count"] = len(agent_log)
        
        runner = RAGPipelineRunner(subject, session_id, project_id, on_state_update=on_state_update)
        
        session_data = {
            "runner": runner,
            "thread": None,
            "status": "initializing",
            "interrupt_data": None,
            "selection_event": threading.Event(),
            "selection_queue": Queue(),
            "state_snapshot": None,
            "error": None,
            "created_at": datetime.now(),
            "last_activity": datetime.now(),
            "sse_queue": Queue(),  # SSE event queue for real-time streaming
        }
        
        with self.lock:
            self.sessions[session_id] = session_data
        
        return session_id
    
    def start_session(self, session_id: str) -> Dict[str, Any]:
        """Start the pipeline in a background thread."""
        with self.lock:
            if session_id not in self.sessions:
                return {"error": "Session not found"}
            
            session = self.sessions[session_id]
            if session["thread"] is not None:
                return {"error": "Session already started"}
        
        # Start the pipeline in a background thread
        thread = threading.Thread(
            target=self._run_pipeline_thread,
            args=(session_id,),
            daemon=True
        )
        
        with self.lock:
            session["thread"] = thread
            session["status"] = "starting"
        
        thread.start()
        
        return {"session_id": session_id, "status": "starting"}
    
    def _push_sse_event(self, session_id: str, event_type: str, data: dict):
        """Push an SSE event to the session's queue.
        
        NOTE: This method must NOT acquire self.lock because it is called
        from within `with self.lock:` blocks.  Queue.put() is thread-safe
        on its own, so no additional locking is needed.
        """
        session = self.sessions.get(session_id)
        if session and "sse_queue" in session:
            event = {"type": event_type, **data}
            session["sse_queue"].put(event)
    
    def _run_pipeline_thread(self, session_id: str):
        """Background thread that runs the pipeline."""
        with self.lock:
            session = self.sessions.get(session_id)
            if not session:
                return
            runner = session["runner"]
        
        try:
            # Start the pipeline
            self._push_sse_event(session_id, "status", {"step": "generate_sub_subjects", "status": "started", "message": "Generating sub-topics..."})
            result = runner.start()
            
            with self.lock:
                session["last_activity"] = datetime.now()
                
                if result["status"] == "interrupted":
                    session["status"] = "awaiting_input"
                    session["interrupt_data"] = result.get("data")
                    session["state_snapshot"] = result.get("state")
                elif result["status"] == "completed":
                    session["status"] = "done"
                    session["state_snapshot"] = result.get("state")
                else:
                    session["status"] = "failed"
                    session["error"] = result.get("error")
            
            # Push SSE events OUTSIDE the lock
            if result["status"] == "interrupted":
                self._push_sse_event(session_id, "interrupt", {"interrupt": result.get("data")})
            elif result["status"] == "completed":
                self._push_sse_event(session_id, "complete", {"message": "Pipeline completed!"})
            else:
                self._push_sse_event(session_id, "error", {"message": result.get("error", "Unknown error")})
            
            # If interrupted, wait for resume signals
            while True:
                with self.lock:
                    if session["status"] not in ["awaiting_input", "processing"]:
                        break
                
                # Wait for selection from FastAPI
                if session["status"] == "awaiting_input":
                    session["selection_event"].wait(timeout=3600)  # 1 hour timeout
                    session["selection_event"].clear()
                    
                    # Check if we got a selection
                    if not session["selection_queue"].empty():
                        selection = session["selection_queue"].get()
                        
                        with self.lock:
                            session["status"] = "processing"
                        
                        # Push SSE for processing step
                        self._push_sse_event(session_id, "status", {"step": "processing", "status": "started", "message": "Processing selection..."})
                        
                        # Resume pipeline
                        result = runner.resume(selection)
                        
                        with self.lock:
                            session["last_activity"] = datetime.now()
                            
                            if result["status"] == "interrupted":
                                session["status"] = "awaiting_input"
                                session["interrupt_data"] = result.get("data")
                                session["state_snapshot"] = result.get("state")
                            elif result["status"] == "completed":
                                session["status"] = "done"
                                session["state_snapshot"] = result.get("state")
                            else:
                                session["status"] = "failed"
                                session["error"] = result.get("error")
                        
                        # Push SSE events OUTSIDE the lock
                        if result["status"] == "interrupted":
                            self._push_sse_event(session_id, "interrupt", {"interrupt": result.get("data")})
                        elif result["status"] == "completed":
                            state = result.get("state", {})
                            report = state.get("completion_report")
                            self._push_sse_event(session_id, "complete", {
                                "message": "Pipeline completed!",
                                "completion_report": report
                            })
                            break
                        else:
                            self._push_sse_event(session_id, "error", {"message": result.get("error", "Unknown error")})
                            break
                    else:
                        # Timeout or spurious wakeup
                        with self.lock:
                            if session["status"] == "awaiting_input":
                                continue
                else:
                    time.sleep(0.1)
                    
        except Exception as e:
            with self.lock:
                session["status"] = "failed"
                session["error"] = str(e)
            self._push_sse_event(session_id, "error", {"message": str(e)})

    def _push_log_events(self, session_id: str, state: dict):
        """Push agent log entries as SSE events (for build step tracking)."""
        if not state:
            return
        agent_log = state.get("agent_log", [])
        for entry in agent_log[-2:]:  # Send the latest 2 log entries
            self._push_sse_event(session_id, "log", {
                "node_name": entry.get("node_name", ""),
                "status": entry.get("status", ""),
                "message": entry.get("message", ""),
            })
    
    def resume_session(self, session_id: str, selection: Any) -> Dict[str, Any]:
        """Resume a paused session with user selection."""
        with self.lock:
            if session_id not in self.sessions:
                return {"error": "Session not found"}
            
            session = self.sessions[session_id]
            
            if session["status"] != "awaiting_input":
                return {"error": f"Session not waiting for input, current status: {session['status']}"}
        
        # Put selection in queue and signal the thread
        session["selection_queue"].put(selection)
        session["selection_event"].set()
        
        return {"status": "resumed"}
    
    def get_session_status(self, session_id: str) -> Dict[str, Any]:
        """Get the current status of a session."""
        with self.lock:
            if session_id not in self.sessions:
                return {"error": "Session not found"}
            
            session = self.sessions[session_id]
            state = session.get("state_snapshot", {})
            
            # Build stats from state
            stats = {
                "sub_subjects_count": len(state.get("sub_subjects", [])) if state else 0,
                "selected_sub_subjects": state.get("selected_sub_subjects", []) if state else [],
                "discovered_domains_count": sum(len(d) for d in state.get("discovered_domains", {}).values()) if state else 0,
                "selected_domains": state.get("selected_domains", []) if state else [],
                "sources_to_process_count": len(state.get("sources_to_process", [])) if state else 0,
                "agent_log_count": len(state.get("agent_log", [])) if state else 0
            }
            
            result = {
                "session_id": session_id,
                "pipeline_status": session["status"],
                "interrupt": session.get("interrupt_data"),
                "current_node": None,
                "stats": stats,
                "completion_report": state.get("completion_report") if state else None,
                "error": session.get("error")
            }
            
            return result
    
    def get_session_logs(self, session_id: str) -> Dict[str, Any]:
        """Get agent logs for a session."""
        with self.lock:
            if session_id not in self.sessions:
                return {"error": "Session not found"}
            
            session = self.sessions[session_id]
            state = session.get("state_snapshot", {})
            
            logs = state.get("agent_log", []) if state else []
            
            return {"logs": logs}
    
    def get_sse_queue(self, session_id: str) -> Optional[Queue]:
        """Get the SSE event queue for a session."""
        with self.lock:
            session = self.sessions.get(session_id)
            if session:
                return session.get("sse_queue")
        return None
    
    def _cleanup_old_sessions(self):
        """Background thread to clean up old sessions."""
        from ..config import SESSION_TIMEOUT_HOURS
        
        while True:
            time.sleep(300)  # Check every 5 minutes
            
            now = datetime.now()
            sessions_to_remove = []
            
            with self.lock:
                for session_id, session in self.sessions.items():
                    age_hours = (now - session["created_at"]).total_seconds() / 3600
                    if age_hours > SESSION_TIMEOUT_HOURS:
                        sessions_to_remove.append(session_id)
            
            for session_id in sessions_to_remove:
                self.remove_session(session_id)
    
    def remove_session(self, session_id: str):
        """Remove a session and clean up resources."""
        with self.lock:
            if session_id in self.sessions:
                del self.sessions[session_id]
        
        cleanup_storage(session_id)


# Global session manager instance
_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """Get the global session manager instance."""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager
