"""LangGraph workflow for AI Shell Agent."""

from typing import Dict, Any, List
import logging
try:
    from langchain.schema import BaseMessage
    from langgraph.graph import StateGraph, END
    from langgraph.graph.message import add_messages
    from typing_extensions import TypedDict, Annotated
except ImportError:
    BaseMessage = object
    StateGraph = object
    END = "END"
    def add_messages(x): return x
    from typing import Dict as TypedDict
    from typing import Any as Annotated
from agents import CommandGenerator, SafetyChecker, CommandExecutor

logger = logging.getLogger(__name__)

class ShellAgentState(TypedDict):
    """State definition for the shell agent workflow."""
    user_input: str
    generated_command: str
    explanation: str
    safety_check: Dict[str, Any]
    execution_result: Dict[str, Any]
    alternatives: List[Dict[str, Any]]
    messages: Annotated[List[BaseMessage], add_messages]
    current_step: str
    errors: List[str]
    warnings: List[str]
    require_confirmation: bool
    user_confirmed: bool

class ShellAgentGraph:
    """LangGraph workflow for processing shell commands."""
    
    def __init__(self):
        """Initialize the shell agent workflow."""
        self.command_generator = CommandGenerator()
        self.safety_checker = SafetyChecker()
        self.executor = CommandExecutor()
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(ShellAgentState)
        
        workflow.add_node("validate_input", self.validate_input)
        workflow.add_node("generate_command", self.generate_command)
        workflow.add_node("check_safety", self.check_safety)
        workflow.add_node("explain_command", self.explain_command)
        workflow.add_node("request_confirmation", self.request_confirmation)
        workflow.add_node("execute_command", self.execute_command)
        workflow.add_node("handle_error", self.handle_error)
        workflow.add_node("format_result", self.format_result)
        
        workflow.set_entry_point("validate_input")
        
        workflow.add_conditional_edges(
            "validate_input",
            self.should_continue_after_validation,
            {"generate": "generate_command", "error": "handle_error"}
        )
        
        workflow.add_conditional_edges(
            "generate_command",
            self.should_continue_after_generation,
            {"safety_check": "check_safety", "error": "handle_error"}
        )
        
        workflow.add_conditional_edges(
            "check_safety",
            self.should_continue_after_safety,
            {"explain": "explain_command", "confirm": "request_confirmation", "error": "handle_error"}
        )
        
        workflow.add_conditional_edges(
            "explain_command",
            self.should_continue_after_explanation,
            {"execute": "execute_command", "confirm": "request_confirmation"}
        )
        
        workflow.add_conditional_edges(
            "request_confirmation",
            self.should_continue_after_confirmation,
            {"execute": "execute_command", "denied": "format_result"}
        )
        
        workflow.add_edge("execute_command", "format_result")
        workflow.add_edge("handle_error", "format_result")
        workflow.add_edge("format_result", END)
        
        return workflow.compile()
    
    def validate_input(self, state: ShellAgentState) -> ShellAgentState:
        """Validate user input for safety and format."""
        state["current_step"] = "validation"
        state["errors"] = []
        state["warnings"] = []
        
        is_safe, error_msg = self.safety_checker.validate_user_input(state["user_input"])
        
        if not is_safe:
            state["errors"].append(f"Input validation failed: {error_msg}")
        
        return state
    
    def generate_command(self, state: ShellAgentState) -> ShellAgentState:
        """Generate shell command from user input."""
        state["current_step"] = "generation"
        
        try:
            generation_result = self.command_generator.generate_command(state["user_input"])
            
            if generation_result.get("command"):
                state["generated_command"] = generation_result["command"]
                state["explanation"] = generation_result.get("explanation", "")
                state["alternatives"] = generation_result.get("alternatives", [])
            else:
                state["errors"].append("Failed to generate command")
                
        except Exception as e:
            state["errors"].append(f"Command generation error: {str(e)}")
        
        return state
    
    def check_safety(self, state: ShellAgentState) -> ShellAgentState:
        """Check command safety."""
        state["current_step"] = "safety_check"
        
        try:
            safety_result = self.safety_checker.check_command_safety(state["generated_command"])
            state["safety_check"] = safety_result
            
            if not safety_result.get("allow_execution"):
                state["errors"].append("Command failed safety check")
            
            if safety_result.get("warnings"):
                state["warnings"].extend(safety_result["warnings"])
                
        except Exception as e:
            state["errors"].append(f"Safety check error: {str(e)}")
        
        return state
    
    def explain_command(self, state: ShellAgentState) -> ShellAgentState:
        """Generate detailed explanation of the command."""
        state["current_step"] = "explanation"
        
        if not state.get("explanation"):
            state["explanation"] = f"This command will: {state['generated_command']}"
        
        return state
    
    def request_confirmation(self, state: ShellAgentState) -> ShellAgentState:
        """Request user confirmation for command execution."""
        state["current_step"] = "confirmation"
        state["require_confirmation"] = True
        return state
    
    def execute_command(self, state: ShellAgentState) -> ShellAgentState:
        """Execute the validated command."""
        state["current_step"] = "execution"
        
        try:
            result = self.executor.execute_command(state["generated_command"])
            state["execution_result"] = result
            
            if result.get("warnings"):
                state["warnings"].extend(result["warnings"])
                
        except Exception as e:
            state["errors"].append(f"Execution error: {str(e)}")
        
        return state
    
    def handle_error(self, state: ShellAgentState) -> ShellAgentState:
        """Handle errors in the workflow."""
        state["current_step"] = "error_handling"
        return state
    
    def format_result(self, state: ShellAgentState) -> ShellAgentState:
        """Format the final result."""
        state["current_step"] = "complete"
        return state
    
    def should_continue_after_validation(self, state: ShellAgentState) -> str:
        """Decide next step after input validation."""
        return "error" if state.get("errors") else "generate"
    
    def should_continue_after_generation(self, state: ShellAgentState) -> str:
        """Decide next step after command generation."""
        return "error" if state.get("errors") else "safety_check"
    
    def should_continue_after_safety(self, state: ShellAgentState) -> str:
        """Decide next step after safety check."""
        if state.get("errors"):
            return "error"
        
        safety_check = state.get("safety_check", {})
        if safety_check.get("require_confirmation"):
            return "confirm"
        elif safety_check.get("allow_execution"):
            return "explain"
        else:
            return "error"
    
    def should_continue_after_explanation(self, state: ShellAgentState) -> str:
        """Decide next step after explanation."""
        safety_check = state.get("safety_check", {})
        return "confirm" if safety_check.get("require_confirmation") else "execute"
    
    def should_continue_after_confirmation(self, state: ShellAgentState) -> str:
        """Decide next step after user confirmation."""
        return "execute" if state.get("user_confirmed") else "denied"
    
    def run(self, user_input: str, user_confirmed: bool = False) -> Dict[str, Any]:
        """Run the shell agent workflow."""
        initial_state = {
            "user_input": user_input,
            "generated_command": "",
            "explanation": "",
            "safety_check": {},
            "execution_result": {},
            "alternatives": [],
            "messages": [],
            "current_step": "",
            "errors": [],
            "warnings": [],
            "require_confirmation": False,
            "user_confirmed": user_confirmed
        }
        
        try:
            final_state = self.graph.invoke(initial_state)
            return final_state
        except Exception as e:
            logger.error(f"Workflow execution failed: {e}")
            return {
                **initial_state,
                "errors": [f"Workflow error: {str(e)}"],
                "current_step": "error"
            }

shell_agent = ShellAgentGraph()
