"""Pytest configuration and fixtures."""

import pytest
import pytest_asyncio
from typing import Any

from app.core.registry import ToolRegistry, tool_registry
from app.storage.memory import InMemoryStorage
from app.models.graph import GraphDefinition, NodeDefinition, EdgeDefinition


@pytest.fixture
def sample_code() -> str:
    """Sample Python code for testing."""
    return '''
def hello_world():
    """Say hello."""
    print("Hello, World!")

def add(a, b):
    return a + b

def complex_function(x, y, z):
    result = 0
    for i in range(x):
        if i % 2 == 0:
            result += i
        else:
            result -= i
    if result > y:
        return result * z
    elif result < 0:
        return abs(result)
    else:
        return 0
'''


@pytest.fixture
def registry() -> ToolRegistry:
    """Create a fresh tool registry for testing."""
    return ToolRegistry()


@pytest.fixture
def populated_registry(registry: ToolRegistry) -> ToolRegistry:
    """Create a registry with some test tools."""
    
    def double_value(state: dict[str, Any]) -> dict[str, Any]:
        """Double the value in state."""
        state["value"] = state.get("value", 0) * 2
        return state
    
    def add_ten(state: dict[str, Any]) -> dict[str, Any]:
        """Add 10 to the value in state."""
        state["value"] = state.get("value", 0) + 10
        return state
    
    def check_threshold(state: dict[str, Any]) -> str:
        """Check if value exceeds threshold."""
        if state.get("value", 0) > state.get("threshold", 100):
            return "END"
        return "double_value"
    
    registry.register("double_value", double_value, "Doubles the value")
    registry.register("add_ten", add_ten, "Adds 10 to value")
    registry.register_condition("check_threshold", check_threshold)
    
    return registry


@pytest_asyncio.fixture
async def memory_storage() -> InMemoryStorage:
    """Create an in-memory storage instance."""
    storage = InMemoryStorage()
    await storage.initialize()
    return storage


@pytest.fixture
def simple_graph(populated_registry: ToolRegistry) -> GraphDefinition:
    """Create a simple test graph."""
    return GraphDefinition(
        id="test-graph-1",
        name="Simple Test Graph",
        nodes=[
            NodeDefinition(id="start", tool="add_ten", config={}),
            NodeDefinition(id="end", tool="double_value", config={}),
        ],
        edges=[
            EdgeDefinition(from_node="start", to="end"),
            EdgeDefinition(from_node="end", to="END"),
        ],
        entry_point="start",
    )


@pytest.fixture
def loop_graph(populated_registry: ToolRegistry) -> GraphDefinition:
    """Create a graph with a loop."""
    return GraphDefinition(
        id="test-graph-loop",
        name="Loop Test Graph",
        nodes=[
            NodeDefinition(id="double_value", tool="double_value", config={}),
        ],
        edges=[
            EdgeDefinition(from_node="double_value", to=None, condition="check_threshold"),
        ],
        entry_point="double_value",
    )

