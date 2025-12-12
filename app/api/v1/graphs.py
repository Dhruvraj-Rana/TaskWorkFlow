"""Graph management API endpoints."""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from app.api.deps import get_storage, get_engine
from app.core.engine import WorkflowEngine
from app.models.execution import ExecutionConfig, ExecutionStatus, RunResponse
from app.models.graph import GraphCreate, GraphDefinition, GraphResponse, NodeDefinition, EdgeDefinition
from app.storage.base import StorageBackend


router = APIRouter()


@router.post("", response_model=GraphResponse, status_code=201)
async def create_graph(
    graph_input: GraphCreate,
) -> GraphResponse:
    """
    Create a new workflow graph.
    
    The graph definition includes nodes, edges, and an entry point.
    Each node references a registered tool by name.
    """
    storage = await get_storage()
    
    # Validate node IDs are unique
    node_ids = [n.id for n in graph_input.nodes]
    if len(node_ids) != len(set(node_ids)):
        raise HTTPException(status_code=400, detail="Node IDs must be unique")
    
    # Validate entry point exists
    if graph_input.entry_point not in node_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Entry point '{graph_input.entry_point}' not found in nodes"
        )
    
    # Validate edge references
    for edge in graph_input.edges:
        if edge.from_node not in node_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Edge source '{edge.from_node}' not found in nodes"
            )
        if edge.to and edge.to not in node_ids and edge.to != "END":
            raise HTTPException(
                status_code=400,
                detail=f"Edge target '{edge.to}' not found in nodes"
            )
    
    # Create graph definition
    graph_id = str(uuid.uuid4())
    now = datetime.utcnow()
    
    graph = GraphDefinition(
        id=graph_id,
        name=graph_input.name,
        nodes=graph_input.nodes,
        edges=graph_input.edges,
        entry_point=graph_input.entry_point,
        created_at=now,
        updated_at=now,
    )
    
    await storage.create_graph(graph)
    
    return GraphResponse(
        graph_id=graph_id,
        name=graph.name,
        status="created",
        nodes_count=len(graph.nodes),
        entry_point=graph.entry_point,
        created_at=now,
    )


@router.get("", response_model=list[GraphResponse])
async def list_graphs(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> list[GraphResponse]:
    """List all workflow graphs with pagination."""
    storage = await get_storage()
    
    graphs = await storage.list_graphs(limit=limit, offset=offset)
    
    return [
        GraphResponse(
            graph_id=g.id,
            name=g.name,
            status="active",
            nodes_count=len(g.nodes),
            entry_point=g.entry_point,
            created_at=g.created_at,
        )
        for g in graphs
    ]


@router.get("/{graph_id}", response_model=GraphDefinition)
async def get_graph(graph_id: str) -> GraphDefinition:
    """Retrieve a specific graph by ID."""
    storage = await get_storage()
    
    graph = await storage.get_graph(graph_id)
    if not graph:
        raise HTTPException(status_code=404, detail="Graph not found")
    
    return graph


@router.delete("/{graph_id}", status_code=204)
async def delete_graph(graph_id: str) -> None:
    """Delete a workflow graph."""
    storage = await get_storage()
    
    deleted = await storage.delete_graph(graph_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Graph not found")


class RunInput(GraphCreate):
    """Extended input that can include initial state and config."""
    pass


class RunCreateInput(GraphCreate.__pydantic_model__ if hasattr(GraphCreate, '__pydantic_model__') else object):
    """Input for creating a run."""
    pass


from pydantic import BaseModel, Field


class GraphRunInput(BaseModel):
    """Input for running a graph."""
    initial_state: dict[str, Any] = Field(default_factory=dict)
    config: ExecutionConfig = Field(default_factory=ExecutionConfig)

    model_config = {"extra": "forbid"}


@router.post("/{graph_id}/run", response_model=RunResponse, status_code=201)
async def run_graph(
    graph_id: str,
    run_input: GraphRunInput,
    background_tasks: BackgroundTasks,
) -> RunResponse:
    """
    Execute a workflow graph.
    
    This creates a new run and starts executing the graph asynchronously.
    The initial state is passed to the first node and flows through the graph.
    """
    storage = await get_storage()
    engine = get_engine()
    
    # Verify graph exists
    graph = await storage.get_graph(graph_id)
    if not graph:
        raise HTTPException(status_code=404, detail="Graph not found")
    
    # Create run record
    run_id = str(uuid.uuid4())
    await storage.create_run(
        run_id=run_id,
        graph_id=graph_id,
        initial_state=run_input.initial_state,
    )
    
    # Execute in background
    background_tasks.add_task(
        execute_workflow,
        storage,
        engine,
        run_id,
        graph,
        run_input.initial_state,
        run_input.config.max_iterations,
    )
    
    # Return initial run status
    run = await storage.get_run(run_id)
    if not run:
        raise HTTPException(status_code=500, detail="Failed to create run")
    
    # Update status to running
    await storage.update_run_status(run_id, ExecutionStatus.RUNNING)
    run = await storage.get_run(run_id)
    
    return run  # type: ignore


async def execute_workflow(
    storage: StorageBackend,
    engine: WorkflowEngine,
    run_id: str,
    graph: GraphDefinition,
    initial_state: dict[str, Any],
    max_iterations: int,
) -> None:
    """
    Execute a workflow and update the run record.
    
    This is run as a background task.
    """
    try:
        result = engine.execute(
            graph_def=graph,
            initial_state=initial_state,
            max_iterations=max_iterations,
        )
        
        # Update run with results
        await storage.update_run_status(
            run_id=run_id,
            status=result.status,
            current_state=result.final_state,
            final_state=result.final_state,
            error=result.error,
        )
        
        # Add execution logs
        for log in result.execution_log:
            await storage.add_execution_log(run_id, log.model_dump())
        
    except Exception as e:
        await storage.update_run_status(
            run_id=run_id,
            status=ExecutionStatus.FAILED,
            error=str(e),
        )

