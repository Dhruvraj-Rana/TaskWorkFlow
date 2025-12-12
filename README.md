# Workflow Engine

A LangGraph-inspired workflow orchestration engine with graph-based execution, immutable state management, and a REST API.

---

## How to Run

```bash
cd workflow-engine

# Create & activate virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Run the server
python -m app.main
```

The API will be available at **http://localhost:8000**

| Endpoint | Description |
|----------|-------------|
| `/docs` | Swagger UI (interactive API docs) |
| `/health` | Health check |
| `/api/v1/graphs` | Graph CRUD operations |
| `/api/v1/runs` | Execution management |
| `/api/v1/tools` | List available tools |

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `8000` | Server port |
| `STORAGE_TYPE` | `memory` | Storage backend (`memory` or `sqlite`) |
| `DATABASE_PATH` | `workflow_engine.db` | SQLite database path |
| `LOG_LEVEL` | `INFO` | Logging level |

### Run Tests

```bash
pytest                              # All tests
pytest --cov=app --cov-report=html  # With coverage
```

---

## What the Workflow Engine Supports

| Feature | Description |
|---------|-------------|
| **Graph-based Workflows** | Directed graphs with nodes and edges |
| **Immutable State** | Each node execution creates a new state snapshot |
| **Conditional Routing** | Branch execution based on state via condition functions |
| **Loop Detection** | Configurable `max_iterations` prevents infinite loops |
| **Tool Registry** | Decorator-based registration of workflow functions |
| **Pluggable Storage** | In-memory or SQLite backends via abstract interface |
| **REST API** | Full CRUD + execution endpoints with OpenAPI docs |

---

## Code Structure Analysis

```
workflow-engine/
├── app/
│   ├── main.py              # FastAPI app, lifespan, CORS
│   ├── api/                  # HTTP layer
│   │   ├── deps.py          # DI: get_storage(), get_engine()
│   │   └── v1/
│   │       ├── graphs.py    # CRUD + /run endpoint
│   │       ├── runs.py      # Status, state, cancel
│   │       └── tools.py     # Registry introspection
│   ├── core/                 # Engine internals
│   │   ├── engine.py        # build_graph(), execute()
│   │   ├── state.py         # Immutable StateManager
│   │   ├── node.py          # Node wrapper, timing
│   │   ├── edge.py          # Simple & conditional routing
│   │   └── registry.py      # Tool + condition registration
│   ├── models/               # Pydantic schemas
│   │   ├── graph.py         # NodeDefinition, EdgeDefinition, etc.
│   │   ├── execution.py     # RunResponse, ExecutionLog, status enum
│   │   └── tool.py          # ToolDefinition, ToolParameter
│   ├── storage/              # Persistence layer
│   │   ├── base.py          # Abstract StorageBackend
│   │   ├── memory.py        # Dict-based (dev/test)
│   │   └── sqlite.py        # aiosqlite (production)
│   ├── workflows/            # Sample workflows
│   │   └── code_review/
│   │       ├── tools.py     # 6 tools + 2 conditions
│   │       └── workflow.py  # Graph definitions
│   └── utils/
│       └── logging.py       # Setup + noisy library suppression
└── tests/
    ├── conftest.py          # Fixtures (registry, graphs, storage)
    ├── test_engine.py       # Core engine tests
    ├── test_api.py          # HTTP endpoint tests
    └── test_workflows.py    # Code review workflow tests
```

### Layer Responsibilities

| Layer | Files | Responsibility |
|-------|-------|----------------|
| **HTTP** | `api/` | Request validation, routing, response shaping |
| **Core** | `core/` | Graph building, state transitions, node execution |
| **Models** | `models/` | Pydantic types for API + internal use |
| **Storage** | `storage/` | Persistence abstraction (async interface) |
| **Workflows** | `workflows/` | Domain-specific tools + graph definitions |

### Design Patterns Used

| Pattern | Where | Why |
|---------|-------|-----|
| **Immutability** | `StateManager` | Each operation returns new state → easy debugging, history |
| **Registry** | `ToolRegistry` | Decouple tool definitions from execution engine |
| **Abstract Factory** | `StorageBackend` | Swap memory ↔ SQLite without code changes |
| **Decorator** | `@register_tool` | Clean tool registration syntax |
| **Background Tasks** | `graphs.py` | Non-blocking workflow execution |

### Code Quality Observations

**Strengths:**

1. **Clear separation of concerns** — HTTP, core, storage layers don't leak into each other
2. **Consistent patterns** — All tools follow `state → state`, all storage methods are async
3. **Comprehensive tests** — Unit tests for each layer + integration tests for workflows
4. **Explicit error types** — `GraphValidationError`, `NodeExecutionError`, `ToolNotFoundError`
5. **Pydantic everywhere** — Type validation at API boundary, no stringly-typed dicts
6. **Docstrings on all public methods** — Easy to understand intent

**Minor Issues (not blockers):**

| File | Issue |
|------|-------|
| `graphs.py:127-134` | Dead code (`RunInput`, `RunCreateInput` unused) |
| `graphs.py:137` | Import inside function (style) |
| `deps.py` | Global mutable state; works but not ideal for testing |
| `sqlite.py:286` | f-string SQL query (safe here, but be careful) |

---

## What I Would Improve with More Time

### High Priority

| Improvement | Rationale |
|-------------|-----------|
| **Async node execution** | Current sync tools block the event loop |
| **Parallel nodes** | Support fan-out/fan-in for independent branches |
| **Real-time streaming** | WebSocket to push node progress to clients |
| **Persistent run state** | Checkpoint/resume for long-running jobs |

### Medium Priority

| Improvement | Rationale |
|-------------|-----------|
| **Deeper graph validation** | Cycle detection, unreachable nodes, type checking |
| **Per-node retry policies** | Exponential backoff, fallback nodes |
| **Subgraph composition** | Nest workflows for reuse |
| **Execution timeouts** | Per-node and per-workflow limits |

### Nice to Have

| Improvement | Rationale |
|-------------|-----------|
| **Visual graph editor** | React UI with drag-and-drop |
| **OpenTelemetry tracing** | Distributed tracing for debugging |
| **Multi-tenant isolation** | User scoping, RBAC |
| **LLM tool integration** | Structured outputs, token tracking |

---

## License

MIT
