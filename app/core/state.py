"""State management for workflow execution."""

from copy import deepcopy
from datetime import datetime
from typing import Any


class StateManager:
    """
    Manages workflow state with immutability pattern.
    
    Each operation returns a new state dictionary, preserving the original
    for debugging and history tracking.
    """

    END = "__END__"  # Special marker for workflow termination

    @staticmethod
    def create_initial_state(
        user_data: dict[str, Any] | None = None,
        entry_point: str | None = None,
    ) -> dict[str, Any]:
        """
        Create a new initial state with proper structure.
        
        Args:
            user_data: Initial user-provided data
            entry_point: ID of the starting node
            
        Returns:
            New state dictionary with data and metadata
        """
        return {
            "data": deepcopy(user_data) if user_data else {},
            "metadata": {
                "current_node": entry_point,
                "iteration_count": 0,
                "history": [],
                "started_at": datetime.utcnow().isoformat(),
            },
        }

    @staticmethod
    def update_state(
        current_state: dict[str, Any],
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Create a new state with updates applied (immutable pattern).
        
        Args:
            current_state: Current state dictionary
            updates: Dictionary of updates to apply to data
            
        Returns:
            New state dictionary with updates applied
        """
        new_state = deepcopy(current_state)
        
        # Merge updates into data
        for key, value in updates.items():
            if key not in ("data", "metadata"):
                new_state["data"][key] = value
            else:
                # Handle nested data/metadata updates
                if isinstance(value, dict):
                    new_state[key].update(value)
                else:
                    new_state[key] = value
        
        return new_state

    @staticmethod
    def set_current_node(state: dict[str, Any], node_id: str) -> dict[str, Any]:
        """Set the current node in state metadata."""
        new_state = deepcopy(state)
        new_state["metadata"]["current_node"] = node_id
        return new_state

    @staticmethod
    def increment_iteration(state: dict[str, Any]) -> dict[str, Any]:
        """Increment the iteration counter."""
        new_state = deepcopy(state)
        new_state["metadata"]["iteration_count"] += 1
        return new_state

    @staticmethod
    def add_to_history(
        state: dict[str, Any],
        node_id: str,
        duration_ms: float | None = None,
        status: str = "success",
    ) -> dict[str, Any]:
        """Add a node execution entry to history."""
        new_state = deepcopy(state)
        entry = {
            "node_id": node_id,
            "timestamp": datetime.utcnow().isoformat(),
            "status": status,
        }
        if duration_ms is not None:
            entry["duration_ms"] = duration_ms
        new_state["metadata"]["history"].append(entry)
        return new_state

    @staticmethod
    def get_data(state: dict[str, Any]) -> dict[str, Any]:
        """Get the user data portion of state."""
        return deepcopy(state.get("data", {}))

    @staticmethod
    def get_metadata(state: dict[str, Any]) -> dict[str, Any]:
        """Get the metadata portion of state."""
        return deepcopy(state.get("metadata", {}))

    @staticmethod
    def is_end_state(state: dict[str, Any]) -> bool:
        """Check if the workflow has reached an end state."""
        return state.get("metadata", {}).get("current_node") == StateManager.END

    @staticmethod
    def mark_completed(state: dict[str, Any]) -> dict[str, Any]:
        """Mark the workflow as completed."""
        new_state = deepcopy(state)
        new_state["metadata"]["current_node"] = StateManager.END
        new_state["metadata"]["completed_at"] = datetime.utcnow().isoformat()
        return new_state

    @staticmethod
    def flatten_for_node(state: dict[str, Any]) -> dict[str, Any]:
        """
        Flatten state for node function consumption.
        
        Nodes receive a flat dictionary combining data and select metadata
        for easier access.
        """
        flat = deepcopy(state.get("data", {}))
        flat["_iteration_count"] = state.get("metadata", {}).get("iteration_count", 0)
        flat["_current_node"] = state.get("metadata", {}).get("current_node")
        return flat

    @staticmethod
    def unflatten_from_node(
        original_state: dict[str, Any],
        node_output: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Convert flat node output back to structured state.
        
        Removes internal metadata keys and updates the data section.
        """
        new_state = deepcopy(original_state)
        
        # Filter out internal metadata keys
        filtered_output = {
            k: v for k, v in node_output.items() 
            if not k.startswith("_")
        }
        
        new_state["data"].update(filtered_output)
        return new_state

