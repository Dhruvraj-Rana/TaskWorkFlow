"""Graph-related Pydantic models."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class NodeDefinition(BaseModel):
    """Definition of a workflow node."""

    id: str = Field(..., description="Unique identifier for the node")
    tool: str = Field(..., description="Name of the tool to execute")
    config: dict[str, Any] = Field(default_factory=dict, description="Node configuration")

    model_config = {"extra": "forbid"}


class EdgeDefinition(BaseModel):
    """Definition of an edge between nodes."""

    from_node: str = Field(..., alias="from", description="Source node ID")
    to: str | None = Field(None, description="Target node ID (None for conditional edges)")
    condition: str | None = Field(None, description="Name of condition function for routing")

    model_config = {"extra": "forbid", "populate_by_name": True}


class GraphCreate(BaseModel):
    """Request model for creating a graph."""

    name: str = Field(..., description="Human-readable name for the graph")
    nodes: list[NodeDefinition] = Field(..., description="List of node definitions")
    edges: list[EdgeDefinition] = Field(..., description="List of edge definitions")
    entry_point: str = Field(..., description="ID of the starting node")

    model_config = {"extra": "forbid"}


class GraphDefinition(BaseModel):
    """Complete graph definition stored in the system."""

    id: str = Field(..., description="Unique graph identifier (UUID)")
    name: str = Field(..., description="Human-readable name")
    nodes: list[NodeDefinition] = Field(..., description="List of node definitions")
    edges: list[EdgeDefinition] = Field(..., description="List of edge definitions")
    entry_point: str = Field(..., description="ID of the starting node")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = {"extra": "forbid"}


class GraphResponse(BaseModel):
    """API response for graph operations."""

    graph_id: str = Field(..., description="Unique graph identifier")
    name: str = Field(..., description="Graph name")
    status: str = Field(default="created", description="Operation status")
    nodes_count: int = Field(..., description="Number of nodes in the graph")
    entry_point: str = Field(..., description="Entry point node ID")
    created_at: datetime = Field(..., description="Creation timestamp")

