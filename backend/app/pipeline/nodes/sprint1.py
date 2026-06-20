"""
Sprint 1: Nodes 1-4 (Subject → Domain Selection)
- Node 1: generate_sub_subjects - LLM generates sub-topics from the main subject
- Node 2: wait_for_sub_subject_selection - Human-in-the-loop selection
- Node 3: discover_domains - Tavily Search finds relevant domains
- Node 4: wait_for_domain_selection - Human-in-the-loop selection
"""

from datetime import datetime
from langgraph.types import interrupt

from app.pipeline.state import PipelineState, AgentLogEntry
from app.pipeline.services import get_llm, get_tavily


def log_agent_action(state: PipelineState, node_name: str, status: str, message: str, 
                     source_url: str = None, token_usage: int = None) -> AgentLogEntry:
    """Create a log entry for the agent monitoring system."""
    return AgentLogEntry(
        timestamp=datetime.now().isoformat(),
        node_name=node_name,
        source_url=source_url,
        status=status,
        message=message,
        token_usage=token_usage
    )


def generate_sub_subjects(state: PipelineState) -> dict:
    """
    Generate sub-subjects from the main subject using LLM.
    
    Input: state.subject
    Output: state.sub_subjects, state.sub_subjects_by_category, state.agent_log
    """
    subject = state["subject"]
    llm = get_llm()
    
    # Log start
    log_entry = log_agent_action(state, "generate_sub_subjects", "started", 
                                  f"Generating sub-subjects for: {subject}")
    
    # Create prompt for LLM
    system_prompt = """You are a knowledge organization expert. When given a subject, first analyze it and then 
    normalize it into a clear, concise topic if necessary. Then, based on that topic,
    generate a comprehensive list of meaningful sub-topics categorized by difficulty level
    that would help someone build a thorough knowledge base about the subject.
    
    Organize the sub-topics into 3 categories:
    - basic: Foundational concepts for beginners (5-6 topics)
    - medium: Intermediate concepts building on basics (5-6 topics)
    - advanced: Complex topics for deep understanding (5-6 topics)
    
    Return ONLY a JSON object with this exact structure, no explanation:
    {
        "basic": ["Basic topic 1", "Basic topic 2", "Basic topic 3"],
        "medium": ["Medium topic 1", "Medium topic 2", "Medium topic 3"],
        "advanced": ["Advanced topic 1", "Advanced topic 2", "Advanced topic 3"]
    }"""
    
    user_prompt = f"Generate categorized sub-topics for the subject: {subject}"
    
    try:
        # Call LLM
        result = llm.generate_json(user_prompt, system_prompt)
        
        # Parse categorized response
        sub_subjects_by_category = {}
        sub_subjects = []
        
        if isinstance(result, dict):
            # Extract categories
            for category in ["basic", "medium", "advanced"]:
                topics = result.get(category, [])
                if isinstance(topics, list):
                    sub_subjects_by_category[category] = topics
                    sub_subjects.extend(topics)
        elif isinstance(result, list):
            # Fallback: If LLM returns a flat list, distribute evenly
            third = len(result) // 3
            sub_subjects_by_category = {
                "basic": result[:third] if third > 0 else result[:3],
                "medium": result[third:2*third] if third > 0 else result[3:6],
                "advanced": result[2*third:] if third > 0 else result[6:]
            }
            sub_subjects = result
            
        # Validate we got some results
        if not sub_subjects or len(sub_subjects) < 3:
            raise ValueError("LLM returned insufficient sub-subjects")
            
        # Log success
        success_log = log_agent_action(state, "generate_sub_subjects", "completed",
                                       f"Generated {len(sub_subjects)} sub-subjects in 3 categories")
        
        return {
            "sub_subjects": sub_subjects,
            "sub_subjects_by_category": sub_subjects_by_category,
            "agent_log": state.get("agent_log", []) + [log_entry, success_log],
            "pipeline_status": "awaiting_input"
        }
        
    except Exception as e:
        # Log failure
        error_log = log_agent_action(state, "generate_sub_subjects", "failed",
                                     f"Error: {str(e)}")
        return {
            "sub_subjects": [],
            "agent_log": state.get("agent_log", []) + [log_entry, error_log],
            "pipeline_status": "failed"
        }


def wait_for_sub_subject_selection(state: PipelineState) -> dict:
    """
    Human-in-the-loop node that pauses for user to select sub-subjects.
    
    Uses LangGraph's interrupt() mechanism to pause execution.
    """
    sub_subjects = state.get("sub_subjects", [])
    sub_subjects_by_category = state.get("sub_subjects_by_category", {})
    
    # Log the interrupt
    log_entry = log_agent_action(state, "wait_for_sub_subject_selection", "started",
                                  f"Waiting for user to select from {len(sub_subjects)} sub-subjects")
    
    # Use interrupt to pause and wait for user input
    user_selection = interrupt({
        "type": "sub_subject_selection",
        "message": "Please select the sub-subjects you want to explore:",
        "options": sub_subjects,
        "sub_subjects_by_category": sub_subjects_by_category,
        "multi_select": True
    })
    
    # When resumed, user_selection contains the selected indices or values
    selected = user_selection if isinstance(user_selection, list) else [user_selection]
    
    # Log completion
    complete_log = log_agent_action(state, "wait_for_sub_subject_selection", "completed",
                                     f"User selected {len(selected)} sub-subjects")
    
    return {
        "selected_sub_subjects": selected,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "processing"
    }


def discover_domains(state: PipelineState) -> dict:
    """
    Discover relevant domains for selected sub-subjects using Tavily Search.
    
    Input: state.selected_sub_subjects
    Output: state.discovered_domains
    """
    selected_sub_subjects = state.get("selected_sub_subjects", [])
    subject = state.get("subject", "")
    tavily = get_tavily()
    
    log_entry = log_agent_action(state, "discover_domains", "started",
                                  f"Searching domains for {len(selected_sub_subjects)} sub-subjects")
    
    discovered_domains = {}
    
    try:
        for sub_subject in selected_sub_subjects:
            # Search for resources on this sub-subject
            query = f"best open source resources tutorials documentation for {sub_subject} {subject}"
            
            results = tavily.search(query, max_results=10)
            
            # Extract unique domains
            domains = tavily.extract_domains(results)
            
            discovered_domains[sub_subject] = domains
            
        # Count total unique domains
        all_domains = set()
        for domains in discovered_domains.values():
            all_domains.update(domains)
        
        complete_log = log_agent_action(state, "discover_domains", "completed",
                                        f"Found {len(all_domains)} unique domains across all sub-subjects")
        
        return {
            "discovered_domains": discovered_domains,
            "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
            "pipeline_status": "awaiting_input"
        }
        
    except Exception as e:
        error_log = log_agent_action(state, "discover_domains", "failed",
                                     f"Error: {str(e)}")
        return {
            "discovered_domains": {},
            "agent_log": state.get("agent_log", []) + [log_entry, error_log],
            "pipeline_status": "failed"
        }


def wait_for_domain_selection(state: PipelineState) -> dict:
    """
    Human-in-the-loop node that pauses for user to select domains.
    """
    discovered_domains = state.get("discovered_domains", {})
    
    # Flatten all domains for selection
    all_domains = []
    for sub_subject, domains in discovered_domains.items():
        for domain in domains:
            if domain not in all_domains:
                all_domains.append(domain)
    
    log_entry = log_agent_action(state, "wait_for_domain_selection", "started",
                                  f"Waiting for user to select from {len(all_domains)} domains")
    
    # Use interrupt to pause and wait for user input
    user_selection = interrupt({
        "type": "domain_selection",
        "message": "Please select the domains you want to crawl:",
        "options": all_domains,
        "domains_by_subject": discovered_domains,
        "multi_select": True
    })
    
    selected = user_selection if isinstance(user_selection, list) else [user_selection]
    
    complete_log = log_agent_action(state, "wait_for_domain_selection", "completed",
                                     f"User selected {len(selected)} domains")
    
    return {
        "selected_domains": selected,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "processing"
    }
