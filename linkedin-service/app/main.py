from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager
import logging
import time
import json
from pathlib import Path
import asyncio

from fastapi import Request, Depends, HTTPException, status, WebSocket
from .core.logging import configure_logging
from .core.security import verify_dashboard_access, verify_dashboard_access_ws
import os

from fastapi.staticfiles import StaticFiles

# Configure logging
configure_logging()
logger = logging.getLogger("app")
access_logger = logging.getLogger("app.access")

# API Routers
from .api import auth, data, dashboard, webhooks
from .api.exception_handlers import register_exception_handlers

# Core Services
from .clients.mongodb import db
from .clients.redis import redis_client
from .clients.minio import minio_client

# Worker Services
from .services.controller import collection_manager
from .services.webhook_dispatcher import webhook_dispatcher
from .services.websocket_manager import websocket_manager
from .workers.fetcher import fetcher_worker
from .workers.transformer import transformer_worker
from .workers.archiver import archiver_worker
from .workers.state_updater import state_updater_worker
from .workers.scheduler import scheduler_worker
from .workers.merger import merger_worker


def load_openapi_schema():
    """Load custom OpenAPI schema from JSON file."""
    openapi_file = Path(__file__).parent / "openapi.json"
    if openapi_file.exists():
        with open(openapi_file, "r") as f:
            return json.load(f)
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("linkedin-service starting (production mode)")
    
    # 1. Infrastructure Connections
    db.connect()
    await redis_client.connect()
    minio_client.connect()
    
    # 2. Start Background Workers
    # In a real microservices deployment, these would run in separate containers.
    # For this setup, we run them as background tasks in the API event loop.
    asyncio.create_task(collection_manager.start())
    asyncio.create_task(webhook_dispatcher.start())
    asyncio.create_task(fetcher_worker.start())
    asyncio.create_task(transformer_worker.start())
    asyncio.create_task(merger_worker.start())
    asyncio.create_task(archiver_worker.start())
    asyncio.create_task(state_updater_worker.start())
    asyncio.create_task(websocket_manager.start_broadcasting())
    asyncio.create_task(scheduler_worker.start())
    
    try:
        yield
    finally:
        # 3. Cleanup
        db.close()
        await redis_client.close()
        logger.info("linkedin-service shutting down")


app = FastAPI(
    title="LinkedIn Data Management API",
    description="LinkedIn profile data collection and management service",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Load and set custom OpenAPI schema
custom_openapi = load_openapi_schema()
if custom_openapi:
    app.openapi_schema = custom_openapi
    logger.info("Custom OpenAPI schema loaded from openapi.json")


# CORS middleware - allow frontend origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Middleware to log all HTTP requests with timing information."""
    start_time = time.time()
    
    # Get client info
    client_host = request.client.host if request.client else "unknown"
    
    # Log request
    access_logger.info(
        f"Request started: {request.method} {request.url.path} from {client_host}"
    )
    
    try:
        response = await call_next(request)
        
        # Calculate request duration
        duration = time.time() - start_time
        
        # Log response
        access_logger.info(
            f"Request completed: {request.method} {request.url.path} "
            f"status={response.status_code} duration={duration:.3f}s"
        )
        
        # Add custom headers for observability
        response.headers["X-Request-Duration"] = f"{duration:.3f}"
        
        return response
    except Exception as e:
        duration = time.time() - start_time
        access_logger.error(
            f"Request failed: {request.method} {request.url.path} "
            f"error={str(e)} duration={duration:.3f}s"
        )
        raise


# Register exception handlers
register_exception_handlers(app)

# Mount Routers
# All API endpoints are now protected by Basic Auth
protected_deps = [Depends(verify_dashboard_access)]

# Auth router remains public to allow OAuth flow / Callbacks
app.include_router(auth.router, prefix="/api/auth/linkedin", tags=["auth"])

app.include_router(data.router, prefix="/api/data", tags=["data"], dependencies=protected_deps)
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["dashboard"], dependencies=protected_deps)
app.include_router(webhooks.router, prefix="/api/webhooks", tags=["webhooks"], dependencies=protected_deps)

# WebSocket Endpoint
@app.websocket("/ws/dashboard")
async def websocket_endpoint(websocket: WebSocket, user: str = Depends(verify_dashboard_access_ws)):
    """Secure WebSocket Endpoint"""
    await websocket_manager.connect(websocket)


# Mount Static Files
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/dashboard", response_class=HTMLResponse, dependencies=[Depends(verify_dashboard_access)])
@app.get("/", response_class=HTMLResponse, dependencies=[Depends(verify_dashboard_access)])
async def dashboard_view():
    """Serve the dashboard HTML and set WS auth cookie"""
    dashboard_path = Path("app/static/index.html")
    if dashboard_path.exists():
        with open(dashboard_path, "r") as f:
            content = f.read()
        
        response = HTMLResponse(content=content)
        # Set a simple token cookie for WS auth
        # In a real app, use a proper signed session token
        response.set_cookie(
            key="ws_token", 
            value="authorized", 
            max_age=3600 * 24, # 24 hours
            httponly=True, 
            samesite="lax"
        )
        return response
        
    return "Dashboard file not found. Ensure app/static/index.html exists."


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}
