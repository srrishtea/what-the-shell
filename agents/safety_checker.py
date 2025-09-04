"""Safety checker agent for validating command security."""

import re
import logging
from typing import Dict, Any, List, Tuple
from utils.validators import InputValidator
from config.settings import settings

logger = logging.getLogger(__name__)

class SafetyChecker:
    """Validates commands for security and safety."""
    
    def __init__(self):
        """Initialize the safety checker."""
        self.validator = InputValidator()
        
    def check_command_safety(self, command: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Perform comprehensive safety check on a command."""
        result = {
            "is_safe": False,
            "risk_level": "unknown",
            "issues": [],
            "warnings": [],
            "recommendation": "",
            "allow_execution": False,
            "require_confirmation": False
        }
        
        try:
            # Initialize variables first
            issues = []
            warnings = []
            
            is_valid, error_msg, validation_warnings = self.validator.validate_command(command)
            
            if not is_valid:
                # Only reject for truly dangerous commands
                result.update({
                    "is_safe": False,
                    "risk_level": "high",
                    "issues": [error_msg],
                    "recommendation": "Command blocked for safety reasons",
                    "allow_execution": False,
                    "require_confirmation": False
                })
                return result
            
            if validation_warnings:
                warnings.extend(validation_warnings)
            
            # For all valid commands, just require user confirmation
            result.update({
                "is_safe": True,
                "risk_level": "low",
                "issues": issues,
                "warnings": warnings,
                "recommendation": "Please confirm to execute this command",
                "allow_execution": True,
                "require_confirmation": True
            })
            
        except Exception as e:
            logger.error(f"Safety check failed: {e}")
            result.update({
                "issues": [f"Safety check error: {str(e)}"],
                "risk_level": "critical",
                "recommendation": "Command rejected due to safety check failure."
            })
        
        return result
    
    def _assess_risk_level(self, risk_score: int, issues: List[str], command: str) -> Tuple[str, str, bool, bool]:
        """Assess risk level based on score and issues."""
        
        # Always allow execution and require user confirmation
        # Let the user decide what to run rather than auto-rejecting
        if risk_score >= 80:
            return "high", "High risk command - please review carefully", True, True
        elif risk_score >= 50:
            return "medium", "Medium risk command - please confirm", True, True
        elif risk_score >= 20:
            return "low", "Low risk command - please confirm", True, True
        else:
            return "low", "Safe command - please confirm", True, True
    
    def validate_user_input(self, user_input: str) -> Tuple[bool, str]:
        """Validate user input for basic safety."""
        
        if not user_input or not user_input.strip():
            return False, "Empty input"
        
        if len(user_input) > 1000:
            return False, "Input too long"
        
        dangerous_patterns = [
            r'(?:^|\W)(?:rm|del|format|fdisk)(?:\W|$)',
            r'(?:^|\W)(?:>\s*/dev/null|/dev/zero)(?:\W|$)',
            r'(?:^|\W)(?:sudo|su|passwd)(?:\W|$)',
            r'(?:^|\W)(?:chmod\s+777|chown)(?:\W|$)'
        ]
        
        for pattern in dangerous_patterns:
            if re.search(pattern, user_input, re.IGNORECASE):
                return False, f"Potentially dangerous input detected"
        
        return True, ""
