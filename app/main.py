"""FastAPI application entrypoint for AegisQuery."""

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import create_engine, text

from app.agents.coordinator import get_coordinator
from app.auth.jwt import AuthenticatedUser, get_current_user
from app.config import get_settings
from app.routers import admin, auth
from app.schemas import QueryRequest, QueryResponse

settings = get_settings()

limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])

app = FastAPI(
    title="AegisQuery API",
    description=(
        "Enterprise-grade, secure multi-agent generative AI service with "
        "multi-layered data governance, role-based access control, Text-to-SQL, "
        "and pgvector RAG."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Cross-Origin Resource Sharing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Sub-Routers
app.include_router(auth.router)
app.include_router(admin.router)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    """Attach unique request ID and measure request latency."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    start_time = time.perf_counter()

    response: Response = await call_next(request)

    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = str(latency_ms)
    return response


@app.post("/query", response_model=QueryResponse, tags=["Query Pipeline"])
def execute_query(
    request: QueryRequest,
    req: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> QueryResponse:
    """Execute end-to-end multi-agent governance and query pipeline under authenticated role.

    Rule 7: Role comes strictly from the verified JWT token (or dev header).
    """
    request_id = getattr(req.state, "request_id", str(uuid.uuid4()))
    coordinator = get_coordinator()
    return coordinator.process_query(
        request=request,
        user_id=current_user.user_id,
        role=current_user.role,
        request_id=request_id,
    )


@app.get("/health", tags=["System"])
def health_check() -> Dict[str, Any]:
    """Liveness probe and dependency connectivity status check."""
    db_status = "unconfigured"
    db_error = None

    try:
        engine = create_engine(settings.db_url, connect_args={"connect_timeout": 3})
        with engine.connect() as conn:
            # Check basic query connectivity
            result = conn.execute(text("SELECT 1")).scalar()
            if result == 1:
                # Check pgvector extension status
                has_vector = conn.execute(
                    text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
                ).scalar()
                db_status = (
                    "connected (pgvector active)" if has_vector else "connected (no pgvector)"
                )
    except Exception as exc:
        db_status = "disconnected"
        db_error = str(exc)

    return {
        "status": "healthy" if db_status.startswith("connected") else "operational",
        "app": settings.app_name,
        "environment": settings.app_env,
        "database": {
            "status": db_status,
            "error": db_error,
        },
        "llm_provider": settings.llm_provider,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/", tags=["System"])
def root() -> Dict[str, str]:
    """Root welcome message and documentation link."""
    return {
        "message": "Welcome to AegisQuery API",
        "docs": "/docs",
        "health": "/health",
    }
