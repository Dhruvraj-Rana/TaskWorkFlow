"""Tool registry for managing workflow functions."""

from typing import Any, Callable

from app.models.tool import ToolDefinition, ToolParameter


class ToolRegistry:
    """
    Centralized registry for workflow tools (functions).
    
    Tools are callable functions that nodes can invoke. The registry
    provides registration, retrieval, and validation of tools.
    """

    def __init__(self):
        """Initialize an empty tool registry."""
        self._tools: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {}
        self._metadata: dict[str, ToolDefinition] = {}
        self._conditions: dict[str, Callable[[dict[str, Any]], str]] = {}

    def register(
        self,
        name: str,
        function: Callable[[dict[str, Any]], dict[str, Any]],
        description: str = "",
        parameters: list[ToolParameter] | None = None,
    ) -> None:
        """
        Register a new tool in the registry.
        
        Args:
            name: Unique identifier for the tool
            function: Callable that transforms state
            description: Human-readable description
            parameters: Optional parameter definitions
        """
        self._tools[name] = function
        self._metadata[name] = ToolDefinition(
            name=name,
            description=description or function.__doc__ or "",
            parameters=parameters or [],
        )

    def register_condition(
        self,
        name: str,
        function: Callable[[dict[str, Any]], str],
        description: str = "",
    ) -> None:
        """
        Register a condition function for routing.
        
        Args:
            name: Unique identifier for the condition
            function: Callable that takes state and returns next node ID
            description: Human-readable description
        """
        self._conditions[name] = function

    def get(self, name: str) -> Callable[[dict[str, Any]], dict[str, Any]] | None:
        """Get a tool by name."""
        return self._tools.get(name)

    def get_condition(self, name: str) -> Callable[[dict[str, Any]], str] | None:
        """Get a condition function by name."""
        return self._conditions.get(name)

    def get_metadata(self, name: str) -> ToolDefinition | None:
        """Get tool metadata by name."""
        return self._metadata.get(name)

    def list_tools(self) -> list[ToolDefinition]:
        """List all registered tools with their metadata."""
        return list(self._metadata.values())

    def list_conditions(self) -> list[str]:
        """List all registered condition function names."""
        return list(self._conditions.keys())

    def has_tool(self, name: str) -> bool:
        """Check if a tool is registered."""
        return name in self._tools

    def has_condition(self, name: str) -> bool:
        """Check if a condition is registered."""
        return name in self._conditions

    def validate_tool_exists(self, name: str) -> None:
        """Raise an error if tool doesn't exist."""
        if not self.has_tool(name):
            raise ToolNotFoundError(name, list(self._tools.keys()))

    def unregister(self, name: str) -> bool:
        """
        Remove a tool from the registry.
        
        Returns True if tool was removed, False if it didn't exist.
        """
        if name in self._tools:
            del self._tools[name]
            del self._metadata[name]
            return True
        return False

    def clear(self) -> None:
        """Clear all registered tools."""
        self._tools.clear()
        self._metadata.clear()
        self._conditions.clear()


class ToolNotFoundError(Exception):
    """Exception raised when a tool is not found in the registry."""

    def __init__(self, tool_name: str, available_tools: list[str]):
        self.tool_name = tool_name
        self.available_tools = available_tools
        super().__init__(
            f"Tool '{tool_name}' not found. Available tools: {available_tools}"
        )


# Global tool registry instance
tool_registry = ToolRegistry()


def register_tool(
    name: str | None = None,
    description: str = "",
    parameters: list[ToolParameter] | None = None,
):
    """
    Decorator to register a function as a tool.
    
    Usage:
        @register_tool(name="my_tool", description="Does something")
        def my_function(state: dict) -> dict:
            ...
    """
    def decorator(func: Callable[[dict[str, Any]], dict[str, Any]]):
        tool_name = name or func.__name__
        tool_registry.register(
            name=tool_name,
            function=func,
            description=description,
            parameters=parameters,
        )
        return func
    return decorator


def register_condition(name: str | None = None, description: str = ""):
    """
    Decorator to register a function as a routing condition.
    
    Usage:
        @register_condition(name="should_continue")
        def my_condition(state: dict) -> str:
            return "next_node" if state["value"] > 0 else "END"
    """
    def decorator(func: Callable[[dict[str, Any]], str]):
        condition_name = name or func.__name__
        tool_registry.register_condition(
            name=condition_name,
            function=func,
            description=description,
        )
        return func
    return decorator

