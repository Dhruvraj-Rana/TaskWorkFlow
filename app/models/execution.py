"""Execution-related Pydantic models."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ExecutionStatus(str, Enum):
    """Status of a workflow execution."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExecutionConfig(BaseModel):
    """Configuration for workflow execution."""

    max_iterations: int = Field(default=100, ge=1, le=1000, description="Maximum loop iterations")
    timeout: int = Field(default=300, ge=1, le=3600, description="Execution timeout in seconds")

    model_config = {"extra": "forbid"}


class ExecutionLog(BaseModel):
    """Log entry for a node execution."""

    node_id: str = Field(..., description="ID of the executed node")
    started_at: datetime = Field(..., description="Execution start time")
    completed_at: datetime | None = Field(None, description="Execution end time")
    duration_ms: float | None = Field(None, description="Execution duration in milliseconds")
    status: str = Field(default="success", description="Node execution status")
    error: str | None = Field(None, description="Error message if failed")
    state_before: dict[str, Any] = Field(default_factory=dict, description="State before execution")
    state_after: dict[str, Any] = Field(default_factory=dict, description="State after execution")


class RunState(BaseModel):
    """Current state of a workflow run."""

    data: dict[str, Any] = Field(default_factory=dict, description="User data")
    metadata: dict[str, Any] = Field(
        default_factory=lambda: {
            "current_node": None,
            "iteration_count": 0,
            "history": [],
        },
        description="Execution metadata",
    )


class RunCreate(BaseModel):
    """Request model for creating a new run."""

    initial_state: dict[str, Any] = Field(default_factory=dict, description="Initial workflow state")
    config: ExecutionConfig = Field(default_factory=ExecutionConfig, description="Execution config")

    model_config = {"extra": "forbid"}


class RunResponse(BaseModel):
    """API response for run operations."""

    run_id: str = Field(..., description="Unique run identifier")
    graph_id: str = Field(..., description="Associated graph ID")
    status: ExecutionStatus = Field(..., description="Current execution status")
    current_state: dict[str, Any] | None = Field(None, description="Current workflow state")
    final_state: dict[str, Any] | None = Field(None, description="Final state if completed")
    execution_log: list[ExecutionLog] = Field(default_factory=list, description="Execution history")
    error: str | None = Field(None, description="Error message if failed")
    created_at: datetime = Field(..., description="Run creation time")
    started_at: datetime | None = Field(None, description="Execution start time")
    completed_at: datetime | None = Field(None, description="Execution completion time")

