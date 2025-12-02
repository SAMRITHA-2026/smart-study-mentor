"""
Base Agent Class - Foundation for all specialized agents
Provides common functionality, logging, and observability features.
"""

import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class AgentTrace:
    """Trace object for agent execution observability"""
    agent_name: str
    start_time: datetime
    end_time: Optional[datetime] = None
    status: str = "running"
    input_data: Dict[str, Any] = field(default_factory=dict)
    output_data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    execution_steps: list = field(default_factory=list)
    
    def add_step(self, step_name: str, details: str = ""):
        self.execution_steps.append({
            "step": step_name,
            "details": details,
            "timestamp": datetime.now().isoformat()
        })
    
    def complete(self, output: Dict[str, Any]):
        self.end_time = datetime.now()
        self.status = "completed"
        self.output_data = output
    
    def fail(self, error: str):
        self.end_time = datetime.now()
        self.status = "failed"
        self.error = error
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_name": self.agent_name,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "status": self.status,
            "duration_seconds": (self.end_time - self.start_time).total_seconds() if self.end_time else None,
            "execution_steps": self.execution_steps,
            "error": self.error
        }


class BaseAgent(ABC):
    """
    Abstract base class for all agents in the Smart Study Mentor system.
    Provides common functionality for logging, tracing, and execution.
    """
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self.traces: list[AgentTrace] = []
        self.logger = logging.getLogger(f"Agent.{name}")
        
    @abstractmethod
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's main task"""
        pass
    
    def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run the agent with full observability and error handling.
        Wraps the execute method with tracing and logging.
        """
        trace = AgentTrace(
            agent_name=self.name,
            start_time=datetime.now(),
            input_data=input_data
        )
        
        self.logger.info(f"Starting execution of {self.name}")
        trace.add_step("initialization", "Agent initialized with input data")
        
        try:
            result = self.execute(input_data)
            trace.complete(result)
            self.logger.info(f"Successfully completed {self.name}")
            
        except Exception as e:
            error_msg = str(e)
            trace.fail(error_msg)
            self.logger.error(f"Agent {self.name} failed: {error_msg}")
            result = {"error": error_msg, "status": "failed"}
        
        self.traces.append(trace)
        return result
    
    def get_latest_trace(self) -> Optional[AgentTrace]:
        """Get the most recent execution trace"""
        return self.traces[-1] if self.traces else None
    
    def get_all_traces(self) -> list[Dict[str, Any]]:
        """Get all execution traces as dictionaries"""
        return [trace.to_dict() for trace in self.traces]


class SequentialAgent(BaseAgent):
    """Agent that processes tasks in sequence, one step at a time"""
    
    def __init__(self, name: str, description: str = ""):
        super().__init__(name, description)
        self.steps: list[callable] = []
    
    def add_step(self, step_func: callable):
        """Add a processing step to the sequence"""
        self.steps.append(step_func)
    
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute all steps in sequence"""
        current_data = input_data
        trace = self.get_latest_trace()
        
        for i, step in enumerate(self.steps):
            step_name = f"step_{i+1}_{step.__name__}"
            if trace:
                trace.add_step(step_name, f"Executing {step.__name__}")
            current_data = step(current_data)
            
        return current_data


class ParallelAgent(BaseAgent):
    """Agent that can process multiple tasks in parallel"""
    
    def __init__(self, name: str, description: str = ""):
        super().__init__(name, description)
        self.tasks: list[callable] = []
    
    def add_task(self, task_func: callable):
        """Add a task to run in parallel"""
        self.tasks.append(task_func)
    
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute all tasks (simulated parallel for simplicity)"""
        results = {}
        trace = self.get_latest_trace()
        
        for task in self.tasks:
            task_name = task.__name__
            if trace:
                trace.add_step(f"parallel_task_{task_name}", f"Running {task_name}")
            results[task_name] = task(input_data)
            
        return {"parallel_results": results}


class LoopAgent(BaseAgent):
    """Agent with loop capability for iterative refinement with pause/resume"""
    
    def __init__(self, name: str, description: str = "", max_iterations: int = 10):
        super().__init__(name, description)
        self.max_iterations = max_iterations
        self.current_iteration = 0
        self.is_paused = False
        self.state: Dict[str, Any] = {}
    
    def pause(self):
        """Pause the agent's execution"""
        self.is_paused = True
        self.logger.info(f"{self.name} paused at iteration {self.current_iteration}")
    
    def resume(self):
        """Resume the agent's execution"""
        self.is_paused = False
        self.logger.info(f"{self.name} resumed from iteration {self.current_iteration}")
    
    def save_state(self, state: Dict[str, Any]):
        """Save current state for resume capability"""
        self.state = state
    
    def load_state(self) -> Dict[str, Any]:
        """Load saved state"""
        return self.state
    
    @abstractmethod
    def iterate(self, input_data: Dict[str, Any], iteration: int) -> tuple[Dict[str, Any], bool]:
        """
        Single iteration of the loop.
        Returns (result, should_continue)
        """
        pass
    
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the loop agent"""
        current_data = input_data
        trace = self.get_latest_trace()
        
        while self.current_iteration < self.max_iterations and not self.is_paused:
            if trace:
                trace.add_step(
                    f"iteration_{self.current_iteration}",
                    f"Loop iteration {self.current_iteration}"
                )
            
            current_data, should_continue = self.iterate(current_data, self.current_iteration)
            self.current_iteration += 1
            
            if not should_continue:
                break
        
        return current_data
