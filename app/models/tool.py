"""Tool-related Pydantic models."""

from typing import Any

from pydantic import BaseModel, Field


class ToolParameter(BaseModel):
    """Definition of a tool parameter."""

    name: str = Field(..., description="Parameter name")
    type: str = Field(..., description="Parameter type (string, integer, boolean, etc.)")
    description: str = Field(default="", description="Parameter description")
    required: bool = Field(default=True, description="Whether the parameter is required")
    default: Any = Field(default=None, description="Default value if not required")

    model_config = {"extra": "forbid"}


class ToolDefinition(BaseModel):
    """Definition of a registered tool."""

    name: str = Field(..., description="Unique tool name")
    description: str = Field(..., description="Human-readable description")
    parameters: list[ToolParameter] = Field(default_factory=list, description="Tool parameters")

    model_config = {"extra": "forbid"}


class ToolResponse(BaseModel):
    """API response for tool operations."""

    name: str = Field(..., description="Tool name")
    description: str = Field(..., description="Tool description")
    parameters: list[ToolParameter] = Field(default_factory=list, description="Tool parameters")
    registered: bool = Field(default=True, description="Whether tool is registered")

