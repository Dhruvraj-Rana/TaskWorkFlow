"""Run management API endpoints."""

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import get_storage
from app.models.execution import ExecutionStatus, RunResponse


router = APIRouter()


@router.get("/{run_id}", response_model=RunResponse)
async def get_run(run_id: str) -> RunResponse:
    """
    Get execution status and results for a run.
    
    Returns the current status, state, execution log, and any errors.
    """
    storage = await get_storage()
    
    run = await storage.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    
    return run


@router.get("/{run_id}/state", response_model=dict[str, Any])
async def get_run_state(run_id: str) -> dict[str, Any]:
    """
    Get current state only (lighter endpoint).
    
    Returns just the current workflow state without execution logs.
    """
    storage = await get_storage()
    
    run = await storage.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    
    return {
        "run_id": run.run_id,
        "status": run.status.value,
        "current_state": run.current_state,
    }


@router.get("", response_model=list[RunResponse])
async def list_runs(
    graph_id: str | None = Query(default=None, description="Filter by graph ID"),
    status: ExecutionStatus | None = Query(default=None, description="Filter by status"),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> list[RunResponse]:
    """
    List runs with optional filtering.
    
    Can filter by graph_id and/or status. Returns paginated results.
    """
    storage = await get_storage()
    
    runs = await storage.list_runs(
        graph_id=graph_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    
    return runs


@router.post("/{run_id}/cancel", response_model=RunResponse)
async def cancel_run(run_id: str) -> RunResponse:
    """
    Cancel a running workflow.
    
    Note: Currently only marks the run as cancelled.
    Full cancellation of in-progress nodes is not implemented.
    """
    storage = await get_storage()
    
    run = await storage.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    
    if run.status not in (ExecutionStatus.PENDING, ExecutionStatus.RUNNING):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel run with status '{run.status.value}'"
        )
    
    await storage.update_run_status(run_id, ExecutionStatus.CANCELLED)
    
    run = await storage.get_run(run_id)
    return run  # type: ignore

