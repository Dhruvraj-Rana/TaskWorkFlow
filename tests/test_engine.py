"""Tests for the core workflow engine."""

import pytest
from typing import Any

from app.core.engine import WorkflowEngine, GraphValidationError
from app.core.state import StateManager
from app.core.node import Node, NodeExecutionError
from app.core.edge import Edge, ConditionalEdge
from app.core.registry import ToolRegistry
from app.models.execution import ExecutionStatus
from app.models.graph import GraphDefinition, NodeDefinition, EdgeDefinition


class TestStateManager:
    """Tests for the StateManager class."""
    
    def test_create_initial_state(self):
        """Test creating initial state with user data."""
        state = StateManager.create_initial_state(
            user_data={"value": 42},
            entry_point="start"
        )
        
        assert state["data"]["value"] == 42
        assert state["metadata"]["current_node"] == "start"
        assert state["metadata"]["iteration_count"] == 0
        assert state["metadata"]["history"] == []
    
    def test_update_state_immutability(self):
        """Test that update_state doesn't mutate original state."""
        original = StateManager.create_initial_state({"value": 1})
        updated = StateManager.update_state(original, {"value": 2, "new_key": "test"})
        
        assert original["data"]["value"] == 1
        assert "new_key" not in original["data"]
        assert updated["data"]["value"] == 2
        assert updated["data"]["new_key"] == "test"
    
    def test_increment_iteration(self):
        """Test incrementing iteration counter."""
        state = StateManager.create_initial_state()
        assert state["metadata"]["iteration_count"] == 0
        
        state = StateManager.increment_iteration(state)
        assert state["metadata"]["iteration_count"] == 1
        
        state = StateManager.increment_iteration(state)
        assert state["metadata"]["iteration_count"] == 2
    
    def test_add_to_history(self):
        """Test adding entries to history."""
        state = StateManager.create_initial_state()
        state = StateManager.add_to_history(state, "node_1", 100.0, "success")
        
        assert len(state["metadata"]["history"]) == 1
        assert state["metadata"]["history"][0]["node_id"] == "node_1"
        assert state["metadata"]["history"][0]["status"] == "success"
    
    def test_flatten_and_unflatten(self):
        """Test state flattening for nodes."""
        state = StateManager.create_initial_state(
            user_data={"value": 42, "name": "test"},
            entry_point="start"
        )
        state = StateManager.increment_iteration(state)
        
        flat = StateManager.flatten_for_node(state)
        assert flat["value"] == 42
        assert flat["name"] == "test"
        assert flat["_iteration_count"] == 1
        
        # Modify and unflatten
        flat["value"] = 100
        flat["new_field"] = "added"
        
        new_state = StateManager.unflatten_from_node(state, flat)
        assert new_state["data"]["value"] == 100
        assert new_state["data"]["new_field"] == "added"
        assert "_iteration_count" not in new_state["data"]


class TestNode:
    """Tests for the Node class."""
    
    def test_node_execution(self):
        """Test basic node execution."""
        def add_one(state: dict[str, Any]) -> dict[str, Any]:
            state["value"] = state.get("value", 0) + 1
            return state
        
        node = Node("add_one", add_one)
        state = StateManager.create_initial_state({"value": 5})
        
        new_state, duration = node.execute(state)
        
        assert new_state["data"]["value"] == 6
        assert duration > 0
    
    def test_node_execution_error(self):
        """Test that node errors are properly wrapped."""
        def failing_node(state: dict[str, Any]) -> dict[str, Any]:
            raise ValueError("Something went wrong")
        
        node = Node("failing", failing_node)
        state = StateManager.create_initial_state()
        
        with pytest.raises(NodeExecutionError) as exc_info:
            node.execute(state)
        
        assert exc_info.value.node_id == "failing"
        assert "Something went wrong" in str(exc_info.value)


class TestEdge:
    """Tests for Edge and ConditionalEdge classes."""
    
    def test_simple_edge(self):
        """Test simple edge routing."""
        edge = Edge("node_a", "node_b")
        state = StateManager.create_initial_state()
        
        next_node = edge.get_next_node(state)
        assert next_node == "node_b"
    
    def test_conditional_edge(self):
        """Test conditional edge routing."""
        def route_by_value(state: dict[str, Any]) -> str:
            if state.get("value", 0) > 10:
                return "high"
            return "low"
        
        edge = ConditionalEdge("decision", route_by_value, ["high", "low"])
        
        low_state = StateManager.create_initial_state({"value": 5})
        assert edge.get_next_node(low_state) == "low"
        
        high_state = StateManager.create_initial_state({"value": 20})
        assert edge.get_next_node(high_state) == "high"
    
    def test_conditional_edge_end(self):
        """Test conditional edge returning END."""
        def maybe_end(state: dict[str, Any]) -> str:
            if state.get("done", False):
                return "END"
            return "continue"
        
        edge = ConditionalEdge("check", maybe_end)
        
        state = StateManager.create_initial_state({"done": True})
        assert edge.get_next_node(state) == StateManager.END


class TestWorkflowEngine:
    """Tests for the WorkflowEngine class."""
    
    def test_build_graph(self, populated_registry: ToolRegistry, simple_graph: GraphDefinition):
        """Test building a graph from definition."""
        engine = WorkflowEngine(registry=populated_registry)
        nodes, edges = engine.build_graph(simple_graph)
        
        assert "start" in nodes
        assert "end" in nodes
        assert "start" in edges
        assert "end" in edges
    
    def test_execute_simple_graph(self, populated_registry: ToolRegistry, simple_graph: GraphDefinition):
        """Test executing a simple linear graph."""
        engine = WorkflowEngine(registry=populated_registry)
        
        result = engine.execute(simple_graph, initial_state={"value": 5})
        
        assert result.status == ExecutionStatus.COMPLETED
        assert result.final_state["value"] == 30  # (5 + 10) * 2
        assert len(result.execution_log) == 2
    
    def test_execute_with_loop(self, populated_registry: ToolRegistry, loop_graph: GraphDefinition):
        """Test executing a graph with a loop."""
        engine = WorkflowEngine(registry=populated_registry)
        
        result = engine.execute(
            loop_graph,
            initial_state={"value": 1, "threshold": 100},
            max_iterations=20
        )
        
        assert result.status == ExecutionStatus.COMPLETED
        # Value should be doubled until > 100
        assert result.final_state["value"] > 100
    
    def test_max_iterations_safety(self, populated_registry: ToolRegistry, loop_graph: GraphDefinition):
        """Test that max iterations prevents infinite loops."""
        engine = WorkflowEngine(registry=populated_registry)
        
        # Set threshold impossibly high
        result = engine.execute(
            loop_graph,
            initial_state={"value": 1, "threshold": 10**100},
            max_iterations=5
        )
        
        assert result.status == ExecutionStatus.FAILED
        assert "Maximum iterations" in result.error
    
    def test_invalid_tool_reference(self, populated_registry: ToolRegistry):
        """Test that referencing non-existent tool fails validation."""
        graph = GraphDefinition(
            id="bad-graph",
            name="Bad Graph",
            nodes=[
                NodeDefinition(id="start", tool="nonexistent_tool", config={}),
            ],
            edges=[],
            entry_point="start",
        )
        
        engine = WorkflowEngine(registry=populated_registry)
        
        with pytest.raises(GraphValidationError):
            engine.build_graph(graph)
    
    def test_invalid_entry_point(self, populated_registry: ToolRegistry):
        """Test that invalid entry point fails validation."""
        graph = GraphDefinition(
            id="bad-graph",
            name="Bad Graph",
            nodes=[
                NodeDefinition(id="start", tool="add_ten", config={}),
            ],
            edges=[],
            entry_point="nonexistent",
        )
        
        engine = WorkflowEngine(registry=populated_registry)
        
        with pytest.raises(GraphValidationError):
            engine.build_graph(graph)

