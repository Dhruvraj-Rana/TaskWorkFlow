"""Dependency injection for API endpoints."""

from app.core.engine import WorkflowEngine
from app.core.registry import tool_registry
from app.storage.base import StorageBackend
from app.storage.memory import InMemoryStorage


# Global storage instance (configured at startup)
_storage: StorageBackend | None = None
_engine: WorkflowEngine | None = None


async def get_storage() -> StorageBackend:
    """Get the configured storage backend."""
    global _storage
    
    if _storage is None:
        # Default to in-memory storage
        _storage = InMemoryStorage()
        await _storage.initialize()
    
    return _storage


def get_engine() -> WorkflowEngine:
    """Get the workflow engine instance."""
    global _engine
    
    if _engine is None:
        _engine = WorkflowEngine(registry=tool_registry)
    
    return _engine


async def set_storage(storage: StorageBackend) -> None:
    """Set the storage backend (for configuration/testing)."""
    global _storage
    _storage = storage
    await _storage.initialize()


def set_engine(engine: WorkflowEngine) -> None:
    """Set the workflow engine (for configuration/testing)."""
    global _engine
    _engine = engine


async def close_storage() -> None:
    """Close the storage connection."""
    global _storage
    if _storage:
        await _storage.close()
        _storage = None

