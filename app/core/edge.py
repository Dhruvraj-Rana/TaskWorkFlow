"""Edge and routing logic for workflow graphs."""

from typing import Any, Callable

from app.core.state import StateManager


class Edge:
    """
    Represents a simple directed edge between two nodes.
    
    A simple edge always routes from source to target unconditionally.
    """

    def __init__(self, from_node: str, to_node: str):
        """
        Initialize a simple edge.
        
        Args:
            from_node: Source node ID
            to_node: Target node ID
        """
        self.from_node = from_node
        self.to_node = to_node
        self.is_conditional = False

    def get_next_node(self, state: dict[str, Any]) -> str:
        """
        Get the next node ID to execute.
        
        For simple edges, this always returns the target node.
        
        Args:
            state: Current workflow state (unused for simple edges)
            
        Returns:
            Target node ID
        """
        # Normalize "END" to the internal END marker
        if self.to_node == "END":
            return StateManager.END
        return self.to_node

    def __repr__(self) -> str:
        return f"Edge({self.from_node!r} -> {self.to_node!r})"


class ConditionalEdge:
    """
    Represents a conditional edge that routes based on state.
    
    The condition function examines the current state and returns
    the ID of the next node to execute.
    """

    def __init__(
        self,
        from_node: str,
        condition: Callable[[dict[str, Any]], str],
        possible_targets: list[str] | None = None,
    ):
        """
        Initialize a conditional edge.
        
        Args:
            from_node: Source node ID
            condition: Function that takes state and returns next node ID
            possible_targets: Optional list of valid target node IDs for validation
        """
        self.from_node = from_node
        self.condition = condition
        self.possible_targets = possible_targets or []
        self.is_conditional = True

    def get_next_node(self, state: dict[str, Any]) -> str:
        """
        Evaluate the condition to determine the next node.
        
        Args:
            state: Current workflow state
            
        Returns:
            Next node ID based on condition evaluation
            
        Raises:
            InvalidRouteError: If condition returns invalid node ID
        """
        # Flatten state for condition function
        flat_state = StateManager.flatten_for_node(state)
        
        next_node = self.condition(flat_state)
        
        # Handle END marker
        if next_node == "END" or next_node == StateManager.END:
            return StateManager.END
        
        # Validate target if possible_targets specified
        if self.possible_targets and next_node not in self.possible_targets:
            if next_node != StateManager.END:
                raise InvalidRouteError(
                    from_node=self.from_node,
                    target=next_node,
                    valid_targets=self.possible_targets,
                )
        
        return next_node

    def __repr__(self) -> str:
        targets = ", ".join(self.possible_targets) if self.possible_targets else "dynamic"
        return f"ConditionalEdge({self.from_node!r} -> [{targets}])"


class InvalidRouteError(Exception):
    """Exception raised when routing produces an invalid target."""

    def __init__(self, from_node: str, target: str, valid_targets: list[str]):
        self.from_node = from_node
        self.target = target
        self.valid_targets = valid_targets
        super().__init__(
            f"Invalid route from '{from_node}': target '{target}' not in {valid_targets}"
        )


def create_edge_from_definition(
    edge_def: dict[str, Any],
    condition_registry: dict[str, Callable[[dict[str, Any]], str]] | None = None,
) -> Edge | ConditionalEdge:
    """
    Factory function to create an Edge from a definition dictionary.
    
    Args:
        edge_def: Dictionary with 'from', 'to', and optional 'condition' keys
        condition_registry: Optional mapping of condition names to functions
        
    Returns:
        Edge or ConditionalEdge instance
    """
    from_node = edge_def.get("from") or edge_def.get("from_node")
    to_node = edge_def.get("to")
    condition_name = edge_def.get("condition")
    
    if condition_name and condition_registry:
        # Conditional edge
        condition_func = condition_registry.get(condition_name)
        if not condition_func:
            raise ValueError(f"Unknown condition: {condition_name}")
        
        # Collect possible targets if to_node is a list
        targets = [to_node] if isinstance(to_node, str) and to_node else []
        
        return ConditionalEdge(
            from_node=from_node,
            condition=condition_func,
            possible_targets=targets,
        )
    else:
        # Simple edge
        return Edge(from_node=from_node, to_node=to_node)

