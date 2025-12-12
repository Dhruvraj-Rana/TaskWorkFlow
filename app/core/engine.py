"""Main workflow execution engine."""

import logging
from datetime import datetime
from typing import Any

from app.core.edge import ConditionalEdge, Edge
from app.core.node import Node, NodeExecutionError
from app.core.registry import ToolRegistry, tool_registry
from app.core.state import StateManager
from app.models.execution import ExecutionLog, ExecutionStatus
from app.models.graph import EdgeDefinition, GraphDefinition, NodeDefinition


logger = logging.getLogger(__name__)


class WorkflowEngine:
    """
    Main workflow execution engine.
    
    Responsible for:
    - Building executable graphs from definitions
    - Executing nodes sequentially
    - Managing state transitions
    - Handling routing (simple and conditional edges)
    - Loop detection and iteration limits
    """

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        max_iterations: int = 100,
        default_timeout: float = 300.0,
    ):
        """
        Initialize the workflow engine.
        
        Args:
            registry: Tool registry (uses global if not provided)
            max_iterations: Default maximum iterations for loops
            default_timeout: Default execution timeout in seconds
        """
        self.registry = registry or tool_registry
        self.max_iterations = max_iterations
        self.default_timeout = default_timeout

    def build_graph(
        self,
        graph_def: GraphDefinition,
    ) -> tuple[dict[str, Node], dict[str, Edge | ConditionalEdge]]:
        """
        Build executable nodes and edges from a graph definition.
        
        Args:
            graph_def: Graph definition with nodes and edges
            
        Returns:
            Tuple of (nodes_dict, edges_dict)
            
        Raises:
            GraphValidationError: If graph definition is invalid
        """
        # Build nodes
        nodes: dict[str, Node] = {}
        for node_def in graph_def.nodes:
            tool_func = self.registry.get(node_def.tool)
            if not tool_func:
                raise GraphValidationError(
                    f"Tool '{node_def.tool}' not found for node '{node_def.id}'"
                )
            
            nodes[node_def.id] = Node(
                node_id=node_def.id,
                function=tool_func,
                config=node_def.config,
            )
        
        # Validate entry point
        if graph_def.entry_point not in nodes:
            raise GraphValidationError(
                f"Entry point '{graph_def.entry_point}' not found in nodes"
            )
        
        # Build edges (keyed by from_node)
        edges: dict[str, Edge | ConditionalEdge] = {}
        for edge_def in graph_def.edges:
            from_node = edge_def.from_node
            
            if from_node not in nodes:
                raise GraphValidationError(
                    f"Edge source '{from_node}' not found in nodes"
                )
            
            if edge_def.condition:
                # Conditional edge
                condition_func = self.registry.get_condition(edge_def.condition)
                if not condition_func:
                    raise GraphValidationError(
                        f"Condition '{edge_def.condition}' not found"
                    )
                
                edges[from_node] = ConditionalEdge(
                    from_node=from_node,
                    condition=condition_func,
                    possible_targets=[edge_def.to] if edge_def.to else [],
                )
            else:
                # Simple edge
                if edge_def.to and edge_def.to not in nodes and edge_def.to != "END":
                    raise GraphValidationError(
                        f"Edge target '{edge_def.to}' not found in nodes"
                    )
                
                edges[from_node] = Edge(
                    from_node=from_node,
                    to_node=edge_def.to or StateManager.END,
                )
        
        return nodes, edges

    def execute(
        self,
        graph_def: GraphDefinition,
        initial_state: dict[str, Any] | None = None,
        max_iterations: int | None = None,
    ) -> ExecutionResult:
        """
        Execute a workflow graph.
        
        Args:
            graph_def: Graph definition to execute
            initial_state: Initial user data for the workflow
            max_iterations: Override for maximum iterations
            
        Returns:
            ExecutionResult with final state and logs
        """
        max_iter = max_iterations or self.max_iterations
        
        # Build the graph
        try:
            nodes, edges = self.build_graph(graph_def)
        except GraphValidationError as e:
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error=str(e),
                execution_log=[],
                initial_state=initial_state or {},
                final_state=None,
            )
        
        # Initialize state
        state = StateManager.create_initial_state(
            user_data=initial_state,
            entry_point=graph_def.entry_point,
        )
        
        execution_log: list[ExecutionLog] = []
        current_node_id = graph_def.entry_point
        iteration = 0
        
        logger.info(f"Starting workflow execution: {graph_def.name}")
        
        try:
            while current_node_id != StateManager.END and iteration < max_iter:
                iteration += 1
                
                # Get the current node
                node = nodes.get(current_node_id)
                if not node:
                    raise GraphExecutionError(
                        f"Node '{current_node_id}' not found during execution"
                    )
                
                logger.debug(f"Executing node: {current_node_id} (iteration {iteration})")
                
                # Update state with current node
                state = StateManager.set_current_node(state, current_node_id)
                state = StateManager.increment_iteration(state)
                
                # Capture state before execution
                state_before = StateManager.get_data(state)
                started_at = datetime.utcnow()
                
                try:
                    # Execute the node
                    new_state, duration_ms = node.execute(state)
                    state = new_state
                    
                    # Log successful execution
                    log_entry = ExecutionLog(
                        node_id=current_node_id,
                        started_at=started_at,
                        completed_at=datetime.utcnow(),
                        duration_ms=duration_ms,
                        status="success",
                        state_before=state_before,
                        state_after=StateManager.get_data(state),
                    )
                    execution_log.append(log_entry)
                    
                    # Add to history
                    state = StateManager.add_to_history(
                        state, current_node_id, duration_ms, "success"
                    )
                    
                except NodeExecutionError as e:
                    # Log failed execution
                    log_entry = ExecutionLog(
                        node_id=current_node_id,
                        started_at=started_at,
                        completed_at=datetime.utcnow(),
                        duration_ms=e.duration_ms,
                        status="failed",
                        error=str(e),
                        state_before=state_before,
                        state_after=StateManager.get_data(state),
                    )
                    execution_log.append(log_entry)
                    raise
                
                # Determine next node via edge
                edge = edges.get(current_node_id)
                if edge:
                    current_node_id = edge.get_next_node(state)
                else:
                    # No outgoing edge means workflow ends
                    current_node_id = StateManager.END
            
            # Check if we hit max iterations
            if iteration >= max_iter and current_node_id != StateManager.END:
                logger.warning(f"Workflow hit max iterations ({max_iter})")
                return ExecutionResult(
                    status=ExecutionStatus.FAILED,
                    error=f"Maximum iterations ({max_iter}) exceeded",
                    execution_log=execution_log,
                    initial_state=initial_state or {},
                    final_state=StateManager.get_data(state),
                )
            
            # Mark state as completed
            state = StateManager.mark_completed(state)
            
            logger.info(f"Workflow completed successfully in {iteration} iterations")
            
            return ExecutionResult(
                status=ExecutionStatus.COMPLETED,
                execution_log=execution_log,
                initial_state=initial_state or {},
                final_state=StateManager.get_data(state),
                iterations=iteration,
            )
            
        except (NodeExecutionError, GraphExecutionError) as e:
            logger.error(f"Workflow execution failed: {e}")
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error=str(e),
                execution_log=execution_log,
                initial_state=initial_state or {},
                final_state=StateManager.get_data(state) if state else None,
            )


class ExecutionResult:
    """Result of a workflow execution."""

    def __init__(
        self,
        status: ExecutionStatus,
        execution_log: list[ExecutionLog],
        initial_state: dict[str, Any],
        final_state: dict[str, Any] | None = None,
        error: str | None = None,
        iterations: int = 0,
    ):
        self.status = status
        self.execution_log = execution_log
        self.initial_state = initial_state
        self.final_state = final_state
        self.error = error
        self.iterations = iterations

    def to_dict(self) -> dict[str, Any]:
        """Convert result to dictionary."""
        return {
            "status": self.status.value,
            "execution_log": [log.model_dump() for log in self.execution_log],
            "initial_state": self.initial_state,
            "final_state": self.final_state,
            "error": self.error,
            "iterations": self.iterations,
        }


class GraphValidationError(Exception):
    """Exception raised when graph validation fails."""
    pass


class GraphExecutionError(Exception):
    """Exception raised during graph execution."""
    pass

