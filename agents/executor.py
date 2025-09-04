"""Command execution agent with security and monitoring."""

import subprocess
import threading
import time
import psutil
import logging
import os
from typing import Dict, Any, Optional, List
from config.settings import settings

logger = logging.getLogger(__name__)

class CommandExecutor:
    """Executes shell commands with security monitoring and resource limits."""
    
    def __init__(self):
        """Initialize the command executor."""
        self.active_processes: Dict[int, subprocess.Popen] = {}
        self.execution_history: List[Dict[str, Any]] = []
    
    def execute_command(self, command: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Execute a shell command with monitoring and security controls."""
        start_time = time.time()
        result = {
            "success": False,
            "exit_code": -1,
            "stdout": "",
            "stderr": "",
            "execution_time": 0.0,
            "resource_usage": {},
            "warnings": [],
            "command": command,
            "timestamp": start_time
        }
        
        if not command or not command.strip():
            result["stderr"] = "Empty command"
            return result
        
        # Clean up the command - remove backticks and extra formatting
        command = command.strip()
        if command.startswith('`') and command.endswith('`'):
            command = command[1:-1]  # Remove surrounding backticks
        
        # Remove any stray backticks that might cause issues
        command = command.replace('`', '')
        
        try:
            logger.info(f"Executing command: {command}")
            
            process_monitor = ProcessMonitor()
            
            if os.name == 'nt':
                shell_cmd = ["powershell", "-Command", command]
                shell = False
            else:
                shell_cmd = command
                shell = True
            
            process = subprocess.Popen(
                shell_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                shell=shell,
                cwd=settings.SAFE_WORKING_DIRECTORY if hasattr(settings, 'SAFE_WORKING_DIRECTORY') else None
            )
            
            self.active_processes[process.pid] = process
            
            monitor_thread = threading.Thread(
                target=process_monitor.monitor_process,
                args=(process, settings.COMMAND_TIMEOUT)
            )
            monitor_thread.start()
            
            try:
                stdout, stderr = process.communicate(timeout=settings.COMMAND_TIMEOUT)
                
                result.update({
                    "success": process.returncode == 0,
                    "exit_code": process.returncode,
                    "stdout": stdout.strip() if stdout else "",
                    "stderr": stderr.strip() if stderr else "",
                    "execution_time": time.time() - start_time
                })
                
                if process_monitor.resource_stats:
                    result["resource_usage"] = process_monitor.resource_stats
                
                if process_monitor.warnings:
                    result["warnings"].extend(process_monitor.warnings)
                
                if process.returncode != 0:
                    logger.warning(f"Command failed with exit code {process.returncode}: {command}")
                else:
                    logger.info(f"Command executed successfully: {command}")
                
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                result["stderr"] = f"Command timed out after {settings.COMMAND_TIMEOUT} seconds"
                result["warnings"].append("Command execution timed out")
                logger.warning(f"Command timed out: {command}")
            
            finally:
                if process.pid in self.active_processes:
                    del self.active_processes[process.pid]
                monitor_thread.join(timeout=1)
        
        except Exception as e:
            result["stderr"] = f"Execution error: {str(e)}"
            logger.error(f"Command execution failed: {e}")
        
        self.execution_history.append(result.copy())
        
        if len(self.execution_history) > 100:
            self.execution_history = self.execution_history[-50:]
        
        return result
    
    def get_active_processes(self) -> Dict[int, str]:
        """Get currently active processes."""
        active = {}
        for pid, process in self.active_processes.items():
            if process.poll() is None:
                try:
                    proc_info = psutil.Process(pid)
                    active[pid] = proc_info.cmdline()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        return active
    
    def terminate_process(self, pid: int) -> bool:
        """Terminate a specific process."""
        if pid in self.active_processes:
            try:
                process = self.active_processes[pid]
                process.terminate()
                process.wait(timeout=5)
                del self.active_processes[pid]
                return True
            except Exception as e:
                logger.error(f"Failed to terminate process {pid}: {e}")
        return False
    
    def get_execution_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent execution history."""
        return self.execution_history[-limit:] if self.execution_history else []

class ProcessMonitor:
    """Monitors process resource usage during execution."""
    
    def __init__(self):
        """Initialize the process monitor."""
        self.resource_stats = {}
        self.warnings = []
        self.monitoring = False
    
    def monitor_process(self, process: subprocess.Popen, timeout: int):
        """Monitor a process for resource usage and health."""
        self.monitoring = True
        start_time = time.time()
        max_memory = 0
        max_cpu = 0.0
        
        try:
            proc = psutil.Process(process.pid)
            
            while self.monitoring and process.poll() is None:
                try:
                    memory_info = proc.memory_info()
                    cpu_percent = proc.cpu_percent()
                    
                    current_memory = memory_info.rss / 1024 / 1024
                    max_memory = max(max_memory, current_memory)
                    max_cpu = max(max_cpu, cpu_percent)
                    
                    if current_memory > 500:
                        self.warnings.append(f"High memory usage: {current_memory:.1f} MB")
                    
                    if cpu_percent > 80:
                        self.warnings.append(f"High CPU usage: {cpu_percent:.1f}%")
                    
                    if time.time() - start_time > timeout * 0.9:
                        self.warnings.append("Command approaching timeout")
                    
                    time.sleep(0.1)
                
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    break
        
        except Exception as e:
            logger.debug(f"Process monitoring error: {e}")
        
        finally:
            self.monitoring = False
            self.resource_stats = {
                "max_memory_mb": round(max_memory, 2),
                "max_cpu_percent": round(max_cpu, 2),
                "monitoring_duration": round(time.time() - start_time, 2)
            }
