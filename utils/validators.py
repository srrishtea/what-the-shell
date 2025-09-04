"""Input validation utilities for the AI Shell Agent."""

import re
import os
import shlex
from typing import List, Tuple, Optional
from config.settings import settings

class InputValidator:
    """Validates user input and commands for safety and correctness."""
    
    @staticmethod
    def validate_user_input(user_input: str) -> Tuple[bool, str]:
        """Validate user input for basic safety and format."""
        if not user_input or not user_input.strip():
            return False, "Input cannot be empty"
        
        if len(user_input) > 1000:
            return False, "Input too long (max 1000 characters)"
        
        suspicious_patterns = [
            r'[;&|`$()]',
            r'\.\./',
            r'\\x[0-9a-fA-F]{2}',
            r'%[0-9a-fA-F]{2}',
        ]
        
        for pattern in suspicious_patterns:
            if re.search(pattern, user_input):
                return False, f"Input contains suspicious characters"
        
        return True, ""
    
    @staticmethod
    def validate_command(command: str) -> Tuple[bool, str, List[str]]:
        """Validate a generated command for safety."""
        if not command or not command.strip():
            return False, "Command cannot be empty", []
        
        if len(command) > 1000:  # Increased limit
            return False, "Command too long", []
        
        warnings = []
        
        try:
            parts = shlex.split(command)
        except ValueError as e:
            # Don't reject for parsing errors, just warn
            warnings.append(f"Command parsing warning: {e}")
            parts = command.split()  # Fallback to simple split
        
        if not parts:
            return False, "Empty command after parsing", []
        
        base_command = parts[0].lower()
        
        # Much more permissive - only block truly dangerous commands
        extremely_dangerous = ['rm', 'del', 'format', 'fdisk', 'mkfs', 'dd']
        
        if base_command in extremely_dangerous:
            # Check if it's actually dangerous (has destructive flags)
            if any(flag in command.lower() for flag in ['-rf', '-r', '/s', '/q', 'format', 'of=']):
                return False, f"Potentially destructive command '{parts[0]}' with dangerous flags", []
        
        # Check for obviously malicious patterns
        malicious_patterns = [
            r':\(\)\{.*\|.*&.*\};:',  # Fork bomb
            r'>\s*/dev/random',       # Random overwrite
            r'chmod\s+777\s+/',       # Recursive 777 on root
        ]
        
        for pattern in malicious_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                return False, f"Malicious pattern detected", []
        
        # Everything else gets warnings but is allowed
        dangerous_flags = ['-rf', '--force', '--delete', '/F', '/Q']
        for flag in dangerous_flags:
            if flag in command:
                warnings.append(f"Command contains potentially dangerous flag: {flag}")
        
        if any(char in command for char in ['>', '>>', '|', '&', ';']):
            warnings.append("Command contains redirection or chaining")
        
        return True, "", warnings
    
    @staticmethod
    def is_safe_path(path: str) -> bool:
        """Check if a path is safe to access."""
        if not path:
            return False
        
        dangerous_paths = [
            '/etc/', '/bin/', '/sbin/', '/usr/bin/', '/usr/sbin/',
            '/system/', '/boot/', '/proc/', '/dev/',
            'C:\\Windows\\', 'C:\\System32\\', 'C:\\Program Files\\'
        ]
        
        normalized_path = os.path.normpath(path)
        
        for dangerous in dangerous_paths:
            if normalized_path.startswith(dangerous):
                return False
        
        if '..' in normalized_path:
            return False
        
        return True
    
    @staticmethod
    def sanitize_output(output: str) -> str:
        """Sanitize command output for display."""
        if not output:
            return ""
        
        output = re.sub(r'\x1b\[[0-9;]*m', '', output)
        
        if len(output) > 10000:
            output = output[:5000] + "\n... (output truncated) ...\n" + output[-2500:]
        
        return output
