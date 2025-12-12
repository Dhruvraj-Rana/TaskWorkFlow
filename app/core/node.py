"""Node abstraction for workflow execution."""

import time
from typing import Any, Callable

from app.core.state import StateManager


class Node:
    """
    Represents a single node in the workflow graph.
    
    A node wraps a callable (tool function) that transforms state.
    Nodes are responsible for executing their associated function
    and handling any configuration or timeout requirements.
    """

    def __init__(
        self,
        node_id: str,
        function: Callable[[dict[str, Any]], dict[str, Any]],
        config: dict[str, Any] | None = None,
        timeout: float | None = None,
    ):
        """
        Initialize a workflow node.
        
        Args:
            node_id: Unique identifier for this node
            function: Callable that receives and returns state
            config: Optional configuration dictionary
            timeout: Optional execution timeout in seconds
        """
        self.id = node_id
        self.function = function
        self.config = config or {}
        self.timeout = timeout

    def execute(self, state: dict[str, Any]) -> tuple[dict[str, Any], float]:
        """
        Execute the node's function with the given state.
        
        Uses the functional/immutable pattern: receives state, returns new state.
        The node function receives a flattened state for convenience.
        
        Args:
            state: Current workflow state
            
        Returns:
            Tuple of (new_state, execution_duration_ms)
            
        Raises:
            NodeExecutionError: If execution fails
        """
        # Flatten state for node consumption
        flat_state = StateManager.flatten_for_node(state)
        
        # Add node config to state for access within function
        flat_state["_config"] = self.config
        
        start_time = time.perf_counter()
        
        try:
            # Execute the node function
            result = self.function(flat_state)
            
            end_time = time.perf_counter()
            duration_ms = (end_time - start_time) * 1000
            
            # Unflatten the result back to structured state
            new_state = StateManager.unflatten_from_node(state, result)
            
            return new_state, duration_ms
            
        except Exception as e:
            end_time = time.perf_counter()
            duration_ms = (end_time - start_time) * 1000
            raise NodeExecutionError(
                node_id=self.id,
                message=str(e),
                duration_ms=duration_ms,
                original_error=e,
            ) from e

    def __repr__(self) -> str:
        return f"Node(id={self.id!r}, function={self.function.__name__})"


class NodeExecutionError(Exception):
    """Exception raised when a node execution fails."""

    def __init__(
        self,
        node_id: str,
        message: str,
        duration_ms: float,
        original_error: Exception | None = None,
    ):
        self.node_id = node_id
        self.message = message
        self.duration_ms = duration_ms
        self.original_error = original_error
        super().__init__(f"Node '{node_id}' failed: {message}")

