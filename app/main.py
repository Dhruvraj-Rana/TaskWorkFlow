"""FastAPI application entry point."""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import v1_router
from app.api.deps import close_storage, set_storage
from app.storage.memory import InMemoryStorage
from app.storage.sqlite import SQLiteStorage
from app.utils.logging import setup_logging

# Import workflows to register tools
from app.workflows.code_review import tools as _  # noqa: F401


# Setup logging
setup_logging(level=os.getenv("LOG_LEVEL", "INFO").upper())  # type: ignore


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler for startup/shutdown."""
    # Startup
    storage_type = os.getenv("STORAGE_TYPE", "memory").lower()
    
    if storage_type == "sqlite":
        db_path = os.getenv("DATABASE_PATH", "workflow_engine.db")
        storage = SQLiteStorage(db_path=db_path)
    else:
        storage = InMemoryStorage()
    
    await set_storage(storage)
    
    yield
    
    # Shutdown
    await close_storage()


# Create FastAPI application
app = FastAPI(
    title="Workflow Engine",
    description="""
A minimal yet robust workflow orchestration engine similar to LangGraph.

## Features

- **Graph-based Workflows**: Define workflows as directed graphs with nodes and edges
- **State Management**: Immutable state pattern for easy debugging and history tracking
- **Conditional Routing**: Branch execution based on state conditions
- **Loop Support**: Execute nodes in loops with configurable iteration limits
- **Tool Registry**: Centralized registry for reusable workflow functions
- **Persistent Storage**: SQLite backend for production, in-memory for development

## Getting Started

1. Register your tools (functions that transform state)
2. Create a graph with nodes referencing those tools
3. Define edges for routing between nodes
4. Execute the graph with initial state
5. Monitor execution and retrieve results
    """,
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(v1_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy"}


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint with API info."""
    return {
        "name": "Workflow Engine",
        "version": "0.1.0",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "true").lower() == "true",
    )

