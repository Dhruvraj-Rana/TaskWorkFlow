"""Abstract storage interface."""

from abc import ABC, abstractmethod
from typing import Any

from app.models.graph import GraphDefinition
from app.models.execution import ExecutionStatus, RunResponse


class StorageBackend(ABC):
    """
    Abstract base class for storage backends.
    
    Defines the interface that all storage implementations must follow.
    This allows for easy swapping between in-memory, SQLite, or other backends.
    """

    # Graph operations
    
    @abstractmethod
    async def create_graph(self, graph: GraphDefinition) -> str:
        """
        Store a new graph definition.
        
        Args:
            graph: Graph definition to store
            
        Returns:
            The graph ID
        """
        pass

    @abstractmethod
    async def get_graph(self, graph_id: str) -> GraphDefinition | None:
        """
        Retrieve a graph by ID.
        
        Args:
            graph_id: Unique graph identifier
            
        Returns:
            Graph definition or None if not found
        """
        pass

    @abstractmethod
    async def list_graphs(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> list[GraphDefinition]:
        """
        List all graphs with pagination.
        
        Args:
            limit: Maximum number of graphs to return
            offset: Number of graphs to skip
            
        Returns:
            List of graph definitions
        """
        pass

    @abstractmethod
    async def update_graph(self, graph_id: str, graph: GraphDefinition) -> bool:
        """
        Update an existing graph.
        
        Args:
            graph_id: Graph to update
            graph: New graph definition
            
        Returns:
            True if updated, False if not found
        """
        pass

    @abstractmethod
    async def delete_graph(self, graph_id: str) -> bool:
        """
        Delete a graph.
        
        Args:
            graph_id: Graph to delete
            
        Returns:
            True if deleted, False if not found
        """
        pass

    # Run operations

    @abstractmethod
    async def create_run(
        self,
        run_id: str,
        graph_id: str,
        initial_state: dict[str, Any],
    ) -> str:
        """
        Create a new workflow run.
        
        Args:
            run_id: Unique run identifier
            graph_id: Associated graph ID
            initial_state: Initial workflow state
            
        Returns:
            The run ID
        """
        pass

    @abstractmethod
    async def get_run(self, run_id: str) -> RunResponse | None:
        """
        Retrieve a run by ID.
        
        Args:
            run_id: Unique run identifier
            
        Returns:
            Run response or None if not found
        """
        pass

    @abstractmethod
    async def update_run_status(
        self,
        run_id: str,
        status: ExecutionStatus,
        current_state: dict[str, Any] | None = None,
        final_state: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> bool:
        """
        Update the status of a run.
        
        Args:
            run_id: Run to update
            status: New status
            current_state: Current workflow state
            final_state: Final state if completed
            error: Error message if failed
            
        Returns:
            True if updated, False if not found
        """
        pass

    @abstractmethod
    async def add_execution_log(
        self,
        run_id: str,
        log_entry: dict[str, Any],
    ) -> bool:
        """
        Add an execution log entry to a run.
        
        Args:
            run_id: Run to update
            log_entry: Log entry to append
            
        Returns:
            True if added, False if run not found
        """
        pass

    @abstractmethod
    async def list_runs(
        self,
        graph_id: str | None = None,
        status: ExecutionStatus | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[RunResponse]:
        """
        List runs with optional filtering.
        
        Args:
            graph_id: Filter by graph ID
            status: Filter by status
            limit: Maximum number of runs to return
            offset: Number of runs to skip
            
        Returns:
            List of run responses
        """
        pass

    # Utility methods

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the storage backend (create tables, etc.)."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Close any open connections."""
        pass

