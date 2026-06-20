"""
Table Processing Module for RAG Pipeline.
Converts markdown tables into semantic sentences + summaries.
"""

import re
from typing import List, Dict, Tuple

from app.pipeline.state import PipelineState
from app.pipeline.services import get_llm
from app.pipeline.nodes.sprint1 import log_agent_action
from app.config import LARGE_TABLE_THRESHOLD


class TableProcessor:
    """
    Converts markdown tables into semantic sentences + summaries.
    """
    
    def __init__(self, llm):
        """
        Args:
            llm: GroqLLM instance for generating summaries
        """
        self.llm = llm
        self.large_table_threshold = LARGE_TABLE_THRESHOLD
    
    def extract_tables(self, markdown_text: str) -> List[Dict]:
        """
        Extract all markdown tables from text.
        
        Returns:
            List of {table_text: str, start_pos: int, end_pos: int}
        """
        tables = []
        lines = markdown_text.split('\n')
        
        i = 0
        while i < len(lines):
            line = lines[i]
            
            # Detect table start (line with |)
            if line.strip().startswith('|') or '|' in line:
                table_lines = []
                start_pos = sum(len(l) + 1 for l in lines[:i])  # +1 for \n
                
                # Collect all table lines
                while i < len(lines) and ('|' in lines[i] or lines[i].strip() == ''):
                    if '|' in lines[i]:
                        table_lines.append(lines[i])
                    i += 1
                
                if len(table_lines) >= 2:  # Valid table needs at least header + separator
                    table_text = '\n'.join(table_lines)
                    end_pos = start_pos + len(table_text)
                    
                    tables.append({
                        'table_text': table_text,
                        'start_pos': start_pos,
                        'end_pos': end_pos
                    })
                continue
            
            i += 1
        
        return tables
    
    def parse_markdown_table(self, table_text: str) -> Tuple[List[str], List[List[str]]]:
        """
        Parse markdown table into headers and rows.
        
        Returns:
            (headers, rows) where rows is list of lists
        """
        lines = [l.strip() for l in table_text.strip().split('\n') if l.strip()]
        
        if len(lines) < 2:
            return [], []
        
        # Parse header
        header_line = lines[0]
        headers = [h.strip() for h in header_line.split('|') if h.strip()]
        
        # Skip separator line (line with ---)
        data_lines = lines[2:] if len(lines) > 2 else []
        
        # Parse rows
        rows = []
        for line in data_lines:
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if cells:
                rows.append(cells)
        
        return headers, rows
    
    def row_to_sentence(self, headers: List[str], row: List[str], table_context: str = "") -> str:
        """
        Convert a table row into a natural language sentence.
        
        Args:
            headers: Column headers
            row: Row values
            table_context: Optional context about what the table represents
            
        Returns:
            Natural language sentence
        """
        # Pad row to match headers length
        while len(row) < len(headers):
            row.append('')
        
        # Create key-value pairs
        pairs = []
        for header, value in zip(headers, row):
            if value and value != '-' and value.lower() not in ['n/a', 'na', 'null']:
                pairs.append(f"{header}: {value}")
        
        if not pairs:
            return ""
        
        # Construct sentence
        if len(pairs) == 1:
            sentence = f"The {pairs[0]}."
        elif len(pairs) == 2:
            sentence = f"The {pairs[0]} and {pairs[1]}."
        else:
            # For 3+ pairs, use comma-separated format
            sentence = "The " + ", ".join(pairs[:-1]) + f", and {pairs[-1]}."
        
        return sentence
    
    def generate_table_summary(self, headers: List[str], rows: List[List[str]], 
                               context: str = "") -> str:
        """
        Generate a high-level summary of the table using LLM.
        
        Args:
            headers: Column headers
            rows: All rows
            context: Optional context (heading above table)
            
        Returns:
            Summary text
        """
        # Reconstruct table for LLM
        table_text = "| " + " | ".join(headers) + " |\n"
        table_text += "|" + "|".join(["---" for _ in headers]) + "|\n"
        for row in rows[:10]:  # Only send first 10 rows to LLM to save tokens
            table_text += "| " + " | ".join(row[:len(headers)]) + " |\n"
        
        if len(rows) > 10:
            table_text += f"\n... ({len(rows) - 10} more rows)"
        
        system_prompt = """You are a data summarizer. Given a table, provide a concise 2-3 sentence 
        summary that captures the key insights, patterns, or trends in the data. Focus on what 
        the data shows, not how it's structured."""
        
        user_prompt = f"""Summarize this table in 2-3 sentences:

{table_text}

Context: {context if context else "No additional context"}

Provide a high-level summary focusing on the main takeaways."""
        
        try:
            summary = self.llm.generate(user_prompt, system_prompt)
            return summary.strip()
        except Exception as e:
            # Fallback summary
            return f"This table contains {len(rows)} rows with columns: {', '.join(headers)}."
    
    def table_to_text(self, table_text: str, context: str = "") -> str:
        """
        Convert entire table to text representation.
        
        Strategy:
        - Small tables (<= 15 rows): Convert each row to sentence
        - Large tables (> 15 rows): Convert rows to sentences + add summary
        
        Args:
            table_text: Raw markdown table
            context: Optional heading/context above the table
            
        Returns:
            Text representation with sentences and optional summary
        """
        headers, rows = self.parse_markdown_table(table_text)
        
        if not headers or not rows:
            return ""
        
        # Infer table context from headers if not provided
        if not context:
            context = f"Information about {headers[0]}"
        
        output_parts = []
        
        # Add context header
        output_parts.append(f"**{context}:**\n")
        
        # Convert rows to sentences
        sentences = []
        for row in rows:
            sentence = self.row_to_sentence(headers, row, context)
            if sentence:
                sentences.append(sentence)
        
        if sentences:
            output_parts.append('\n'.join(sentences))
        
        # Add summary for large tables
        if len(rows) > self.large_table_threshold:
            summary = self.generate_table_summary(headers, rows, context)
            output_parts.append(f"\n\n**Table Summary ({len(rows)} rows):** {summary}")
        
        return '\n'.join(output_parts)
    
    def process_markdown(self, markdown_text: str) -> str:
        """
        Process all tables in markdown text.
        
        Replaces each table with semantic sentence representation.
        
        Args:
            markdown_text: Full markdown document
            
        Returns:
            Markdown with tables replaced by sentences
        """
        tables = self.extract_tables(markdown_text)
        
        if not tables:
            return markdown_text
        
        # Process tables in reverse order to preserve positions
        result = markdown_text
        for table in reversed(tables):
            # Extract context (heading above table if any)
            context = self._extract_context_before_table(result, table['start_pos'])
            
            # Convert table to text
            table_replacement = self.table_to_text(table['table_text'], context)
            
            # Replace in original text
            result = (
                result[:table['start_pos']] +
                table_replacement +
                result[table['end_pos']:]
            )
        
        return result
    
    def _extract_context_before_table(self, text: str, table_start_pos: int) -> str:
        """
        Extract the heading or context immediately before a table.
        
        Looks for the closest heading (###) before the table.
        """
        # Get text before table
        before_table = text[:table_start_pos]
        
        # Find last heading
        heading_pattern = r'(#{1,6})\s+(.+?)(?:\n|$)'
        matches = list(re.finditer(heading_pattern, before_table))
        
        if matches:
            last_heading = matches[-1].group(2).strip()
            return last_heading
        
        return ""


def process_tables(state: PipelineState) -> dict:
    """
    Process tables in cleaned content by converting to semantic sentences.
    
    For each table:
    - Convert each row into a natural language sentence
    - If table is large (>15 rows), add LLM-generated summary
    - Replace markdown table with text representation
    
    Input: state.cleaning_results
    Output: Updated cleaning_results with tables processed
    """
    cleaning_results = state.get("cleaning_results", {})
    llm = get_llm()
    
    log_entry = log_agent_action(state, "process_tables", "started",
                                  "Processing tables in cleaned content")
    
    table_count = 0
    large_table_count = 0
    
    # Initialize processor with LLM
    processor = TableProcessor(llm)
    
    for url, result in cleaning_results.items():
        if result["status"] != "success":
            continue
        
        content = result["cleaned_content"]
        
        # Count tables before processing
        tables_found = processor.extract_tables(content)
        table_count += len(tables_found)
        
        # Count large tables
        for table in tables_found:
            headers, rows = processor.parse_markdown_table(table['table_text'])
            if len(rows) > processor.large_table_threshold:
                large_table_count += 1
        
        # Process all tables in content
        processed_content = processor.process_markdown(content)
        
        # Update the result
        result["cleaned_content"] = processed_content
        result["tables_processed"] = len(tables_found)
    
    complete_log = log_agent_action(
        state, 
        "process_tables", 
        "completed",
        f"Processed {table_count} tables ({large_table_count} large tables with summaries)"
    )
    
    return {
        "cleaning_results": cleaning_results,
        "agent_log": state.get("agent_log", []) + [log_entry, complete_log],
        "pipeline_status": "processing"
    }
