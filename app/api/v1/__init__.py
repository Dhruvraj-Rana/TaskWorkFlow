"""Version 1 of the API."""

from fastapi import APIRouter

from app.api.v1.graphs import router as graphs_router
from app.api.v1.runs import router as runs_router
from app.api.v1.tools import router as tools_router

router = APIRouter(prefix="/api/v1")

router.include_router(graphs_router, prefix="/graphs", tags=["Graphs"])
router.include_router(runs_router, prefix="/runs", tags=["Runs"])
router.include_router(tools_router, prefix="/tools", tags=["Tools"])

