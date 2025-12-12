"""Tool registry API endpoints."""

from fastapi import APIRouter, HTTPException

from app.core.registry import tool_registry
from app.models.tool import ToolDefinition, ToolResponse


router = APIRouter()


@router.get("", response_model=list[ToolResponse])
async def list_tools() -> list[ToolResponse]:
    """
    List all available tools.
    
    Returns all registered tools with their metadata including
    name, description, and parameter definitions.
    """
    tools = tool_registry.list_tools()
    
    return [
        ToolResponse(
            name=tool.name,
            description=tool.description,
            parameters=tool.parameters,
            registered=True,
        )
        for tool in tools
    ]


@router.get("/{tool_name}", response_model=ToolResponse)
async def get_tool(tool_name: str) -> ToolResponse:
    """
    Get details for a specific tool.
    
    Returns the tool's metadata including description and parameters.
    """
    metadata = tool_registry.get_metadata(tool_name)
    
    if not metadata:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")
    
    return ToolResponse(
        name=metadata.name,
        description=metadata.description,
        parameters=metadata.parameters,
        registered=True,
    )


@router.post("", response_model=ToolResponse, status_code=201)
async def register_tool(tool: ToolDefinition) -> ToolResponse:
    """
    Register a new tool (placeholder).
    
    Note: Dynamic tool registration with arbitrary code is not supported
    for security reasons. This endpoint can be used to register metadata
    for pre-defined tools or as a future extension point.
    """
    # Check if tool already exists
    if tool_registry.has_tool(tool.name):
        raise HTTPException(
            status_code=409,
            detail=f"Tool '{tool.name}' already exists"
        )
    
    # For now, we only allow registering tools that have a pre-defined function
    # This is a security measure - we don't execute arbitrary code
    raise HTTPException(
        status_code=501,
        detail="Dynamic tool registration is not yet implemented. "
               "Tools must be registered via code."
    )


@router.get("/conditions/", response_model=list[str])
async def list_conditions() -> list[str]:
    """
    List all available condition functions.
    
    Condition functions are used for conditional routing in graphs.
    """
    return tool_registry.list_conditions()

