"""Command generation agent using Groq API."""

import logging
from typing import Dict, Any, List, Optional
try:
    from langchain_groq import ChatGroq
except ImportError:
    ChatGroq = None
from config.settings import settings
from utils.prompts import COMMAND_GENERATION_PROMPT, get_system_context

logger = logging.getLogger(__name__)

class CommandGenerator:
    """Generates shell commands from natural language using Groq API."""
    
    def __init__(self):
        """Initialize the command generator."""
        if not ChatGroq:
            raise ImportError("langchain-groq is required for command generation")
        
        if not settings.GROQ_API_KEY or settings.GROQ_API_KEY == "gsk_your_groq_api_key_here":
            raise ValueError("Valid Groq API key is required")
        
        # Try to initialize with different models in order of preference
        models_to_try = [
            "llama-3.1-8b-instant",
            "llama-3.2-1b-preview", 
            "llama-3.2-3b-preview",
            "gemma-7b-it",
            settings.GROQ_MODEL  # fallback to configured model
        ]
        
        self.llm = None
        last_error = None
        
        for model in models_to_try:
            try:
                self.llm = ChatGroq(
                    groq_api_key=settings.GROQ_API_KEY,
                    model_name=model,
                    temperature=0.1,
                    max_tokens=1000
                )
                logger.info(f"Successfully initialized with model: {model}")
                break
            except Exception as e:
                last_error = e
                logger.warning(f"Failed to initialize model {model}: {e}")
                continue
        
        if not self.llm:
            raise ValueError(f"Failed to initialize any Groq model. Last error: {last_error}")
    
    def generate_command(self, user_input: str) -> Dict[str, Any]:
        """Generate shell command from natural language input."""
        try:
            system_context = get_system_context()
            prompt = COMMAND_GENERATION_PROMPT.format(
                system_context=system_context,
                user_input=user_input
            )
            
            response = self.llm.invoke(prompt)
            
            if hasattr(response, 'content'):
                content = response.content
            else:
                content = str(response)
            
            return self._parse_llm_response(content, user_input)
            
        except Exception as e:
            logger.error(f"Command generation failed: {e}")
            return {
                "command": None,
                "explanation": f"Failed to generate command: {str(e)}",
                "alternatives": [],
                "confidence": 0.0
            }
    
    def _parse_llm_response(self, response: str, user_input: str) -> Dict[str, Any]:
        """Parse the LLM response to extract command and explanation."""
        try:
            lines = response.strip().split('\n')
            
            command = None
            explanation = ""
            notes = ""
            
            for line in lines:
                line = line.strip()
                if line.startswith('COMMAND:'):
                    command = line.replace('COMMAND:', '').strip()
                elif line.startswith('EXPLANATION:'):
                    explanation = line.replace('EXPLANATION:', '').strip()
                elif line.startswith('NOTES:'):
                    notes = line.replace('NOTES:', '').strip()
            
            if not command:
                for line in lines:
                    line = line.strip()
                    if line and not line.startswith(('EXPLANATION:', 'NOTES:', 'COMMAND:')):
                        if any(cmd in line for cmd in settings.ALLOWED_COMMANDS):
                            command = line
                            break
            
            if not explanation:
                explanation = f"Command to {user_input.lower()}"
            
            confidence = 0.8 if command else 0.0
            
            alternatives = self._generate_alternatives(user_input, command)
            
            return {
                "command": command,
                "explanation": explanation,
                "notes": notes,
                "alternatives": alternatives,
                "confidence": confidence
            }
            
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            return {
                "command": None,
                "explanation": f"Failed to parse response: {str(e)}",
                "alternatives": [],
                "confidence": 0.0
            }
    
    def _generate_alternatives(self, user_input: str, primary_command: str) -> List[Dict[str, str]]:
        """Generate alternative commands for the user request."""
        alternatives = []
        
        if not primary_command:
            return alternatives
        
        keywords = user_input.lower().split()
        
        # Get OS preference to generate appropriate alternatives
        from config.settings import settings
        target_os = settings.get_effective_os()
        
        if any(word in keywords for word in ['list', 'show', 'display']):
            if 'file' in keywords:
                if target_os == 'windows':
                    alternatives.extend([
                        {"command": "Get-ChildItem", "explanation": "List files (PowerShell)"},
                        {"command": "dir", "explanation": "List files (CMD)"},
                    ])
                else:
                    alternatives.extend([
                        {"command": "ls -la", "explanation": "List files with details"},
                        {"command": "find . -type f", "explanation": "Find all files"},
                    ])
        
        if any(word in keywords for word in ['find', 'search']):
            if target_os == 'windows':
                alternatives.extend([
                    {"command": "Get-ChildItem -Recurse -Filter '*.*'", "explanation": "Find all files"},
                    {"command": "Select-String -Pattern 'text' -Path '*'", "explanation": "Search in files"},
                ])
            else:
                alternatives.extend([
                    {"command": "find . -name '*.*'", "explanation": "Find all files"},
                    {"command": "grep -r 'pattern' .", "explanation": "Search in files"},
                ])
        
        if any(word in keywords for word in ['disk', 'space', 'usage', 'size']):
            if target_os == 'windows':
                alternatives.extend([
                    {"command": "Get-PSDrive", "explanation": "Show disk usage"},
                    {"command": "Get-ChildItem | Measure-Object -Property Length -Sum", "explanation": "Calculate folder size"},
                ])
            else:
                alternatives.extend([
                    {"command": "df -h", "explanation": "Show disk usage"},
                    {"command": "du -sh *", "explanation": "Show directory sizes"},
                ])
        
        return alternatives[:3]
