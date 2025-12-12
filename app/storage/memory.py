"""In-memory storage implementation."""

from copy import deepcopy
from datetime import datetime
from typing import Any

from app.models.execution import ExecutionLog, ExecutionStatus, RunResponse
from app.models.graph import GraphDefinition
from app.storage.base import StorageBackend


class InMemoryStorage(StorageBackend):
    """
    In-memory storage backend for development and testing.
    
    Data is stored in Python dictionaries and will be lost when
    the process terminates.
    """

    def __init__(self):
        """Initialize empty storage."""
        self._graphs: dict[str, GraphDefinition] = {}
        self._runs: dict[str, dict[str, Any]] = {}

    async def initialize(self) -> None:
        """No initialization needed for in-memory storage."""
        pass

    async def close(self) -> None:
        """No cleanup needed for in-memory storage."""
        pass

    # Graph operations

    async def create_graph(self, graph: GraphDefinition) -> str:
        """Store a new graph."""
        self._graphs[graph.id] = deepcopy(graph)
        return graph.id

    async def get_graph(self, graph_id: str) -> GraphDefinition | None:
        """Retrieve a graph by ID."""
        graph = self._graphs.get(graph_id)
        return deepcopy(graph) if graph else None

    async def list_graphs(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> list[GraphDefinition]:
        """List all graphs with pagination."""
        all_graphs = list(self._graphs.values())
        # Sort by created_at descending
        all_graphs.sort(key=lambda g: g.created_at, reverse=True)
        return [deepcopy(g) for g in all_graphs[offset:offset + limit]]

    async def update_graph(self, graph_id: str, graph: GraphDefinition) -> bool:
        """Update an existing graph."""
        if graph_id not in self._graphs:
            return False
        
        updated = deepcopy(graph)
        updated.updated_at = datetime.utcnow()
        self._graphs[graph_id] = updated
        return True

    async def delete_graph(self, graph_id: str) -> bool:
        """Delete a graph."""
        if graph_id in self._graphs:
            del self._graphs[graph_id]
            return True
        return False

    # Run operations

    async def create_run(
        self,
        run_id: str,
        graph_id: str,
        initial_state: dict[str, Any],
    ) -> str:
        """Create a new workflow run."""
        now = datetime.utcnow()
        self._runs[run_id] = {
            "run_id": run_id,
            "graph_id": graph_id,
            "status": ExecutionStatus.PENDING,
            "initial_state": deepcopy(initial_state),
            "current_state": deepcopy(initial_state),
            "final_state": None,
            "execution_log": [],
            "error": None,
            "created_at": now,
            "started_at": None,
            "completed_at": None,
        }
        return run_id

    async def get_run(self, run_id: str) -> RunResponse | None:
        """Retrieve a run by ID."""
        run_data = self._runs.get(run_id)
        if not run_data:
            return None
        
        return RunResponse(
            run_id=run_data["run_id"],
            graph_id=run_data["graph_id"],
            status=run_data["status"],
            current_state=run_data["current_state"],
            final_state=run_data["final_state"],
            execution_log=[
                ExecutionLog(**log) for log in run_data["execution_log"]
            ],
            error=run_data["error"],
            created_at=run_data["created_at"],
            started_at=run_data["started_at"],
            completed_at=run_data["completed_at"],
        )

    async def update_run_status(
        self,
        run_id: str,
        status: ExecutionStatus,
        current_state: dict[str, Any] | None = None,
        final_state: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> bool:
        """Update the status of a run."""
        if run_id not in self._runs:
            return False
        
        run = self._runs[run_id]
        run["status"] = status
        
        if current_state is not None:
            run["current_state"] = deepcopy(current_state)
        
        if final_state is not None:
            run["final_state"] = deepcopy(final_state)
        
        if error is not None:
            run["error"] = error
        
        # Update timestamps
        if status == ExecutionStatus.RUNNING and run["started_at"] is None:
            run["started_at"] = datetime.utcnow()
        
        if status in (ExecutionStatus.COMPLETED, ExecutionStatus.FAILED, ExecutionStatus.CANCELLED):
            run["completed_at"] = datetime.utcnow()
        
        return True

    async def add_execution_log(
        self,
        run_id: str,
        log_entry: dict[str, Any],
    ) -> bool:
        """Add an execution log entry."""
        if run_id not in self._runs:
            return False
        
        self._runs[run_id]["execution_log"].append(deepcopy(log_entry))
        return True

    async def list_runs(
        self,
        graph_id: str | None = None,
        status: ExecutionStatus | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[RunResponse]:
        """List runs with optional filtering."""
        runs = list(self._runs.values())
        
        # Apply filters
        if graph_id:
            runs = [r for r in runs if r["graph_id"] == graph_id]
        
        if status:
            runs = [r for r in runs if r["status"] == status]
        
        # Sort by created_at descending
        runs.sort(key=lambda r: r["created_at"], reverse=True)
        
        # Apply pagination
        paginated = runs[offset:offset + limit]
        
        return [
            RunResponse(
                run_id=r["run_id"],
                graph_id=r["graph_id"],
                status=r["status"],
                current_state=r["current_state"],
                final_state=r["final_state"],
                execution_log=[ExecutionLog(**log) for log in r["execution_log"]],
                error=r["error"],
                created_at=r["created_at"],
                started_at=r["started_at"],
                completed_at=r["completed_at"],
            )
            for r in paginated
        ]

    def clear(self) -> None:
        """Clear all stored data (useful for testing)."""
        self._graphs.clear()
        self._runs.clear()

