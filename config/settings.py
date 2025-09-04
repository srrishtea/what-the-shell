"""Configuration settings for AI Shell Agent."""

import os
import platform
from typing import List

class Settings:
    """Application settings and configuration."""
    
    # API Configuration
    GROQ_API_KEY: str = "gsk_your_groq_api_key_here"  # Replace with your actual API key
    API_PROVIDER: str = "groq"
    GROQ_MODEL: str = "llama3-8b-8192"  # Will use default if this fails
    
    # Application Settings
    DEBUG: bool = False
    COMMAND_TIMEOUT: int = 30
    
    # OS Configuration
    USER_OS: str = None  # Will be set by user input
    DETECTED_OS: str = platform.system()  # Windows, Linux, Darwin (macOS)
    
    def set_user_os(self, user_os: str):
        """Set the user's operating system preference."""
        self.USER_OS = user_os.lower()
    
    def get_effective_os(self) -> str:
        """Get the OS to use for command generation."""
        return self.USER_OS if self.USER_OS else self.DETECTED_OS.lower()
    
    # Security Configuration
    ALLOWED_COMMANDS: List[str] = [
        "ls", "dir", "pwd", "cd", "cat", "type", "head", "tail", "grep", "find", "locate",
        "echo", "whoami", "id", "date", "uptime", "df", "du", "free", "ps", "top",
        "history", "which", "where", "file", "stat", "wc", "sort", "uniq", "cut",
        "awk", "sed", "tr", "tee", "less", "more", "curl", "wget", "ping", "nslookup",
        "netstat", "ss", "lsof", "mount", "lsblk", "fdisk", "parted", "systemctl",
        "service", "journalctl", "dmesg", "uname", "hostname", "env", "printenv",
        "powershell", "cmd", "get-psdrive", "get-childitem"
    ]
    
    RESTRICTED_PATTERNS: List[str] = [
        r'\brm\s+.*-r',
        r'\bdd\b',
        r'\bformat\b',
        r'\bfdisk.*-l',
        r'\bmkfs\b',
        r'\bshred\b',
        r'\bchmod\s+777',
        r'\bsu\b',
        r'\bsudo\b',
        r'>\s*/dev/',
        r'\|.*sh\b',
        r';\s*sh\b',
        r'`.*`',
        r'\$\(',
        r'eval\s+',
        r'exec\s+',
        r'fork\(\)',
        r'system\(',
        r'::1',
        r'127\.0\.0\.1'
    ]

settings = Settings()
