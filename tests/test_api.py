"""Tests for the API endpoints."""

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport
import asyncio

from app.main import app
from app.api.deps import set_storage, close_storage
from app.storage.memory import InMemoryStorage


@pytest.fixture(scope="function")
def client():
    """Create a test client."""
    with TestClient(app) as client:
        yield client


@pytest.fixture
async def async_client():
    """Create an async test client."""
    storage = InMemoryStorage()
    await set_storage(storage)
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    
    await close_storage()


class TestHealthEndpoints:
    """Tests for health and info endpoints."""
    
    def test_health_check(self, client: TestClient):
        """Test the health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_root_endpoint(self, client: TestClient):
        """Test the root endpoint."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Workflow Engine"
        assert "version" in data


class TestGraphEndpoints:
    """Tests for graph management endpoints."""
    
    @pytest.mark.asyncio
    async def test_create_graph(self, async_client: AsyncClient):
        """Test creating a new graph."""
        graph_data = {
            "name": "test_graph",
            "nodes": [
                {"id": "start", "tool": "extract_functions", "config": {}},
                {"id": "end", "tool": "check_complexity", "config": {}},
            ],
            "edges": [
                {"from": "start", "to": "end"},
            ],
            "entry_point": "start"
        }
        
        response = await async_client.post("/api/v1/graphs", json=graph_data)
        assert response.status_code == 201
        
        data = response.json()
        assert "graph_id" in data
        assert data["name"] == "test_graph"
        assert data["nodes_count"] == 2
    
    @pytest.mark.asyncio
    async def test_create_graph_invalid_entry_point(self, async_client: AsyncClient):
        """Test that invalid entry point returns error."""
        graph_data = {
            "name": "bad_graph",
            "nodes": [
                {"id": "start", "tool": "extract_functions", "config": {}},
            ],
            "edges": [],
            "entry_point": "nonexistent"
        }
        
        response = await async_client.post("/api/v1/graphs", json=graph_data)
        assert response.status_code == 400
    
    @pytest.mark.asyncio
    async def test_list_graphs(self, async_client: AsyncClient):
        """Test listing graphs."""
        # Create a few graphs first
        for i in range(3):
            await async_client.post("/api/v1/graphs", json={
                "name": f"graph_{i}",
                "nodes": [{"id": "start", "tool": "extract_functions", "config": {}}],
                "edges": [],
                "entry_point": "start"
            })
        
        response = await async_client.get("/api/v1/graphs")
        assert response.status_code == 200
        
        data = response.json()
        assert len(data) >= 3
    
    @pytest.mark.asyncio
    async def test_get_graph(self, async_client: AsyncClient):
        """Test retrieving a specific graph."""
        # Create a graph
        create_response = await async_client.post("/api/v1/graphs", json={
            "name": "test_graph",
            "nodes": [{"id": "start", "tool": "extract_functions", "config": {}}],
            "edges": [],
            "entry_point": "start"
        })
        graph_id = create_response.json()["graph_id"]
        
        # Get the graph
        response = await async_client.get(f"/api/v1/graphs/{graph_id}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == graph_id
        assert data["name"] == "test_graph"
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_graph(self, async_client: AsyncClient):
        """Test that getting nonexistent graph returns 404."""
        response = await async_client.get("/api/v1/graphs/nonexistent-id")
        assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_delete_graph(self, async_client: AsyncClient):
        """Test deleting a graph."""
        # Create a graph
        create_response = await async_client.post("/api/v1/graphs", json={
            "name": "to_delete",
            "nodes": [{"id": "start", "tool": "extract_functions", "config": {}}],
            "edges": [],
            "entry_point": "start"
        })
        graph_id = create_response.json()["graph_id"]
        
        # Delete it
        delete_response = await async_client.delete(f"/api/v1/graphs/{graph_id}")
        assert delete_response.status_code == 204
        
        # Verify it's gone
        get_response = await async_client.get(f"/api/v1/graphs/{graph_id}")
        assert get_response.status_code == 404


class TestToolEndpoints:
    """Tests for tool registry endpoints."""
    
    @pytest.mark.asyncio
    async def test_list_tools(self, async_client: AsyncClient):
        """Test listing available tools."""
        response = await async_client.get("/api/v1/tools")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        
        # Check that code review tools are registered
        tool_names = [t["name"] for t in data]
        assert "extract_functions" in tool_names
        assert "check_complexity" in tool_names
    
    @pytest.mark.asyncio
    async def test_get_tool(self, async_client: AsyncClient):
        """Test getting a specific tool."""
        response = await async_client.get("/api/v1/tools/extract_functions")
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "extract_functions"
        assert "description" in data
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_tool(self, async_client: AsyncClient):
        """Test that getting nonexistent tool returns 404."""
        response = await async_client.get("/api/v1/tools/nonexistent_tool")
        assert response.status_code == 404


class TestRunEndpoints:
    """Tests for workflow execution endpoints."""
    
    @pytest.mark.asyncio
    async def test_run_simple_graph(self, async_client: AsyncClient):
        """Test running a simple graph."""
        # Create a simple linear graph
        create_response = await async_client.post("/api/v1/graphs", json={
            "name": "simple_analysis",
            "nodes": [
                {"id": "extract", "tool": "extract_functions", "config": {}},
                {"id": "complexity", "tool": "check_complexity", "config": {}},
            ],
            "edges": [
                {"from": "extract", "to": "complexity"},
                {"from": "complexity", "to": "END"},
            ],
            "entry_point": "extract"
        })
        graph_id = create_response.json()["graph_id"]
        
        # Run the graph
        run_response = await async_client.post(
            f"/api/v1/graphs/{graph_id}/run",
            json={
                "initial_state": {
                    "code": "def hello(): pass"
                }
            }
        )
        assert run_response.status_code == 201
        
        data = run_response.json()
        assert "run_id" in data
        assert data["graph_id"] == graph_id
    
    @pytest.mark.asyncio
    async def test_get_run(self, async_client: AsyncClient):
        """Test getting run status."""
        # Create and run a graph
        create_response = await async_client.post("/api/v1/graphs", json={
            "name": "test_graph",
            "nodes": [{"id": "start", "tool": "extract_functions", "config": {}}],
            "edges": [{"from": "start", "to": "END"}],
            "entry_point": "start"
        })
        graph_id = create_response.json()["graph_id"]
        
        run_response = await async_client.post(
            f"/api/v1/graphs/{graph_id}/run",
            json={"initial_state": {"code": "def test(): pass"}}
        )
        run_id = run_response.json()["run_id"]
        
        # Get run status
        # Wait a bit for background task
        await asyncio.sleep(0.5)
        
        status_response = await async_client.get(f"/api/v1/runs/{run_id}")
        assert status_response.status_code == 200
        
        data = status_response.json()
        assert data["run_id"] == run_id
    
    @pytest.mark.asyncio
    async def test_get_run_state(self, async_client: AsyncClient):
        """Test getting just the run state."""
        # Create and run a graph
        create_response = await async_client.post("/api/v1/graphs", json={
            "name": "test_graph",
            "nodes": [{"id": "start", "tool": "extract_functions", "config": {}}],
            "edges": [{"from": "start", "to": "END"}],
            "entry_point": "start"
        })
        graph_id = create_response.json()["graph_id"]
        
        run_response = await async_client.post(
            f"/api/v1/graphs/{graph_id}/run",
            json={"initial_state": {"code": "def test(): pass"}}
        )
        run_id = run_response.json()["run_id"]
        
        # Get state only
        await asyncio.sleep(0.5)
        state_response = await async_client.get(f"/api/v1/runs/{run_id}/state")
        assert state_response.status_code == 200
        
        data = state_response.json()
        assert "run_id" in data
        assert "status" in data
        assert "current_state" in data

