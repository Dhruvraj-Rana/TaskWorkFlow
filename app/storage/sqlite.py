"""SQLite storage implementation."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import aiosqlite

from app.models.execution import ExecutionLog, ExecutionStatus, RunResponse
from app.models.graph import EdgeDefinition, GraphDefinition, NodeDefinition
from app.storage.base import StorageBackend


class SQLiteStorage(StorageBackend):
    """
    SQLite storage backend for persistent storage.
    
    Stores graphs and runs in a SQLite database file.
    """

    def __init__(self, db_path: str = "workflow_engine.db"):
        """
        Initialize SQLite storage.
        
        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = db_path
        self._connection: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        """Create database tables if they don't exist."""
        self._connection = await aiosqlite.connect(self.db_path)
        self._connection.row_factory = aiosqlite.Row
        
        # Create graphs table
        await self._connection.execute("""
            CREATE TABLE IF NOT EXISTS graphs (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                definition JSON NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create runs table
        await self._connection.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                graph_id TEXT NOT NULL,
                status TEXT NOT NULL,
                initial_state JSON,
                current_state JSON,
                final_state JSON,
                execution_log JSON,
                error TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                FOREIGN KEY (graph_id) REFERENCES graphs(id)
            )
        """)
        
        # Create indexes
        await self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_runs_graph_id ON runs(graph_id)"
        )
        await self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status)"
        )
        
        await self._connection.commit()

    async def close(self) -> None:
        """Close the database connection."""
        if self._connection:
            await self._connection.close()
            self._connection = None

    def _ensure_connection(self) -> aiosqlite.Connection:
        """Ensure we have an active connection."""
        if not self._connection:
            raise RuntimeError("Storage not initialized. Call initialize() first.")
        return self._connection

    # Graph operations

    async def create_graph(self, graph: GraphDefinition) -> str:
        """Store a new graph."""
        conn = self._ensure_connection()
        
        definition = {
            "nodes": [n.model_dump() for n in graph.nodes],
            "edges": [e.model_dump(by_alias=True) for e in graph.edges],
            "entry_point": graph.entry_point,
        }
        
        await conn.execute(
            """
            INSERT INTO graphs (id, name, definition, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                graph.id,
                graph.name,
                json.dumps(definition),
                graph.created_at.isoformat(),
                graph.updated_at.isoformat(),
            ),
        )
        await conn.commit()
        return graph.id

    async def get_graph(self, graph_id: str) -> GraphDefinition | None:
        """Retrieve a graph by ID."""
        conn = self._ensure_connection()
        
        async with conn.execute(
            "SELECT * FROM graphs WHERE id = ?", (graph_id,)
        ) as cursor:
            row = await cursor.fetchone()
        
        if not row:
            return None
        
        return self._row_to_graph(row)

    async def list_graphs(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> list[GraphDefinition]:
        """List all graphs with pagination."""
        conn = self._ensure_connection()
        
        async with conn.execute(
            """
            SELECT * FROM graphs
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ) as cursor:
            rows = await cursor.fetchall()
        
        return [self._row_to_graph(row) for row in rows]

    async def update_graph(self, graph_id: str, graph: GraphDefinition) -> bool:
        """Update an existing graph."""
        conn = self._ensure_connection()
        
        definition = {
            "nodes": [n.model_dump() for n in graph.nodes],
            "edges": [e.model_dump(by_alias=True) for e in graph.edges],
            "entry_point": graph.entry_point,
        }
        
        cursor = await conn.execute(
            """
            UPDATE graphs
            SET name = ?, definition = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                graph.name,
                json.dumps(definition),
                datetime.utcnow().isoformat(),
                graph_id,
            ),
        )
        await conn.commit()
        return cursor.rowcount > 0

    async def delete_graph(self, graph_id: str) -> bool:
        """Delete a graph."""
        conn = self._ensure_connection()
        
        cursor = await conn.execute(
            "DELETE FROM graphs WHERE id = ?", (graph_id,)
        )
        await conn.commit()
        return cursor.rowcount > 0

    def _row_to_graph(self, row: aiosqlite.Row) -> GraphDefinition:
        """Convert a database row to a GraphDefinition."""
        definition = json.loads(row["definition"])
        
        nodes = [NodeDefinition(**n) for n in definition["nodes"]]
        edges = [EdgeDefinition(**e) for e in definition["edges"]]
        
        return GraphDefinition(
            id=row["id"],
            name=row["name"],
            nodes=nodes,
            edges=edges,
            entry_point=definition["entry_point"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    # Run operations

    async def create_run(
        self,
        run_id: str,
        graph_id: str,
        initial_state: dict[str, Any],
    ) -> str:
        """Create a new workflow run."""
        conn = self._ensure_connection()
        
        now = datetime.utcnow()
        await conn.execute(
            """
            INSERT INTO runs (id, graph_id, status, initial_state, current_state, 
                            execution_log, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                graph_id,
                ExecutionStatus.PENDING.value,
                json.dumps(initial_state),
                json.dumps(initial_state),
                json.dumps([]),
                now.isoformat(),
            ),
        )
        await conn.commit()
        return run_id

    async def get_run(self, run_id: str) -> RunResponse | None:
        """Retrieve a run by ID."""
        conn = self._ensure_connection()
        
        async with conn.execute(
            "SELECT * FROM runs WHERE id = ?", (run_id,)
        ) as cursor:
            row = await cursor.fetchone()
        
        if not row:
            return None
        
        return self._row_to_run(row)

    async def update_run_status(
        self,
        run_id: str,
        status: ExecutionStatus,
        current_state: dict[str, Any] | None = None,
        final_state: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> bool:
        """Update the status of a run."""
        conn = self._ensure_connection()
        
        # Build update query dynamically
        updates = ["status = ?"]
        params: list[Any] = [status.value]
        
        if current_state is not None:
            updates.append("current_state = ?")
            params.append(json.dumps(current_state))
        
        if final_state is not None:
            updates.append("final_state = ?")
            params.append(json.dumps(final_state))
        
        if error is not None:
            updates.append("error = ?")
            params.append(error)
        
        # Update timestamps based on status
        if status == ExecutionStatus.RUNNING:
            updates.append("started_at = COALESCE(started_at, ?)")
            params.append(datetime.utcnow().isoformat())
        
        if status in (ExecutionStatus.COMPLETED, ExecutionStatus.FAILED, ExecutionStatus.CANCELLED):
            updates.append("completed_at = ?")
            params.append(datetime.utcnow().isoformat())
        
        params.append(run_id)
        
        query = f"UPDATE runs SET {', '.join(updates)} WHERE id = ?"
        cursor = await conn.execute(query, params)
        await conn.commit()
        return cursor.rowcount > 0

    async def add_execution_log(
        self,
        run_id: str,
        log_entry: dict[str, Any],
    ) -> bool:
        """Add an execution log entry."""
        conn = self._ensure_connection()
        
        # Get current log
        async with conn.execute(
            "SELECT execution_log FROM runs WHERE id = ?", (run_id,)
        ) as cursor:
            row = await cursor.fetchone()
        
        if not row:
            return False
        
        current_log = json.loads(row["execution_log"])
        current_log.append(log_entry)
        
        await conn.execute(
            "UPDATE runs SET execution_log = ? WHERE id = ?",
            (json.dumps(current_log), run_id),
        )
        await conn.commit()
        return True

    async def list_runs(
        self,
        graph_id: str | None = None,
        status: ExecutionStatus | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[RunResponse]:
        """List runs with optional filtering."""
        conn = self._ensure_connection()
        
        query = "SELECT * FROM runs WHERE 1=1"
        params: list[Any] = []
        
        if graph_id:
            query += " AND graph_id = ?"
            params.append(graph_id)
        
        if status:
            query += " AND status = ?"
            params.append(status.value)
        
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        async with conn.execute(query, params) as cursor:
            rows = await cursor.fetchall()
        
        return [self._row_to_run(row) for row in rows]

    def _row_to_run(self, row: aiosqlite.Row) -> RunResponse:
        """Convert a database row to a RunResponse."""
        execution_log = json.loads(row["execution_log"]) if row["execution_log"] else []
        
        return RunResponse(
            run_id=row["id"],
            graph_id=row["graph_id"],
            status=ExecutionStatus(row["status"]),
            current_state=json.loads(row["current_state"]) if row["current_state"] else None,
            final_state=json.loads(row["final_state"]) if row["final_state"] else None,
            execution_log=[self._parse_execution_log(log) for log in execution_log],
            error=row["error"],
            created_at=datetime.fromisoformat(row["created_at"]),
            started_at=datetime.fromisoformat(row["started_at"]) if row["started_at"] else None,
            completed_at=datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None,
        )

    def _parse_execution_log(self, log: dict[str, Any]) -> ExecutionLog:
        """Parse an execution log entry from JSON."""
        # Handle datetime fields
        started_at = log.get("started_at")
        if isinstance(started_at, str):
            started_at = datetime.fromisoformat(started_at)
        
        completed_at = log.get("completed_at")
        if isinstance(completed_at, str):
            completed_at = datetime.fromisoformat(completed_at)
        
        return ExecutionLog(
            node_id=log["node_id"],
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=log.get("duration_ms"),
            status=log.get("status", "success"),
            error=log.get("error"),
            state_before=log.get("state_before", {}),
            state_after=log.get("state_after", {}),
        )

