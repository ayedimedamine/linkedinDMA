from fastapi import FastAPI
from contextlib import asynccontextmanager
import logging
import time
import json
from pathlib import Path

# Configure logging before importing routers so they inherit the configuration
from .core.logging import configure_logging
configure_logging()
logger = logging.getLogger("app")
access_logger = logging.getLogger("app.access")

from .api import auth, data
from .api.exception_handlers import register_exception_handlers
from .storage.mongodb import get_client
from fastapi import Request


def load_openapi_schema():
    """Load custom OpenAPI schema from JSON file."""
    openapi_file = Path(__file__).parent / "openapi.json"
    if openapi_file.exists():
        with open(openapi_file, "r") as f:
            return json.load(f)
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("linkedin-service starting")
    # Initialize MongoDB connection on startup
    try:
        get_client()
        logger.info("MongoDB connection established")
    except Exception as e:
        logger.error("Failed to initialize MongoDB: %s", e)
        raise
    
    try:
        yield
    finally:
        logger.info("linkedin-service shutting down")
        # Close MongoDB connection on shutdown
        try:
            get_client().close()
            logger.info("MongoDB connection closed")
        except Exception as e:
            logger.warning("Error closing MongoDB connection: %s", e)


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

# Mount the auth router at the path expected by the Postman collection
app.include_router(auth.router, prefix="/api/auth/linkedin", tags=["auth"])
app.include_router(data.router, prefix="/api/data", tags=["data"])


@app.get("/")
def root():
    return {"service": "linkedin-service", "status": "ok", "version": "1.0.0"}


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}
