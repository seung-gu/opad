"""FastAPI application entry point."""

import logging
import os
from contextlib import asynccontextmanager, nullcontext

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Load environment variables from .env file
# Must be called before importing modules that read env vars (like the MongoDB connection)
load_dotenv()

from adapter.inbound.api.routes import articles, dictionary, health, jobs, stats, usage, vocabulary
from adapter.inbound.api.security import create_mcp_auth
from adapter.inbound.mcp.server import create_server
from adapter.outbound.mongodb.connection import DATABASE_NAME, get_mongodb_client
from adapter.outbound.mongodb.indexes import ensure_all_indexes
from bootstrap.api import (
    build_dictionary_service,
    build_publish_service,
    build_vocabulary_service,
    get_nlp,
    shared_job_queue,
)
from utils.logging import setup_structured_logging

# Set up structured JSON logging
setup_structured_logging()

logger = logging.getLogger(__name__)

# Release versions live in git tags and GitHub Releases, which the image cannot read (no .git).
# Show the deployed commit instead: Railway sets it, anywhere else it is "dev".
VERSION = os.getenv("RAILWAY_GIT_COMMIT_SHA", "dev")[:7]

SERVICE_NAME = "One Story A Day API"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown logic."""
    # Startup: ensure MongoDB indexes
    client = get_mongodb_client()
    if client:
        db = client[DATABASE_NAME]
        if ensure_all_indexes(db):
            logger.info("MongoDB indexes verified/created successfully")
        else:
            logger.warning("Failed to create some MongoDB indexes")
    else:
        logger.warning("MongoDB unavailable, skipping index creation")

    # Startup: create the one-per-process Redis queue before requests can race to create it
    shared_job_queue()

    # Startup: preload Stanza German pipeline (~349MB)
    try:
        adapter = get_nlp()
        if hasattr(adapter, "preload"):
            adapter.preload()
    except Exception as e:
        logger.warning("Failed to preload Stanza pipeline: %s", e)

    # Keep the MCP session manager open while the app runs. /mcp exists only with login
    async with mcp_app.lifespan(app) if mcp_app else nullcontext():
        yield  # App runs here


def create_mcp_app():
    """The MCP server at /mcp, for MCP clients such as claude.ai. None when login is not set up.

    It is not opened without login (AUTHKIT_DOMAIN): its tools read and write each user's data,
    and without a token they take the user id from the request's _meta, which the caller writes.
    WEB_URL, the web's address, is needed for the article links it returns.
    """
    auth = create_mcp_auth()
    if auth is None:
        logger.info("AUTHKIT_DOMAIN is not set, so /mcp is not opened")
        return None
    client = get_mongodb_client()
    if client is None:
        raise RuntimeError("MongoDB is unavailable, so /mcp cannot start")
    db = client[DATABASE_NAME]
    server = create_server(
        build_vocabulary_service(db),
        build_dictionary_service(db),
        build_publish_service(db),
        os.environ["WEB_URL"].rstrip("/"),
        auth=auth,
    )
    return server.http_app(path="/mcp")


mcp_app = create_mcp_app()

# Create FastAPI app
app = FastAPI(
    title=SERVICE_NAME,
    description="API service for One Story A Day - handles articles and job queue",
    version=VERSION,
    lifespan=lifespan,
)

# CORS configuration for cross-origin requests from Next.js
# The API reads the access token from the Authorization header:
# - If CORS_ORIGINS="*": allow_credentials must be False (browsers don't support credentials with wildcard)
# - If CORS_ORIGINS is a specific list: allow_credentials can be True
# For production, set CORS_ORIGINS env var with comma-separated list of allowed origins
cors_origins_env = os.getenv("CORS_ORIGINS", "*")

# Parse origins: handle wildcard separately from explicit origin list
# Wildcard "*" is a string, explicit origins become a list
if cors_origins_env == "*":
    cors_origins = "*"
    allow_credentials = False  # Browsers don't support credentials with wildcard
    logger.warning(
        "CORS configured with wildcard origin ('*'). "
        "For production, set CORS_ORIGINS to specific domains (e.g., 'https://app.example.com')"
    )
else:
    # Strip whitespace from each origin to handle "origin1, origin2" format
    cors_origins = [origin.strip() for origin in cors_origins_env.split(",")]
    allow_credentials = True  # Can enable credentials with specific origins
    logger.info(f"CORS configured with specific origins: {cors_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,  # "*" (string) or ["origin1", "origin2"] (list)
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(articles.router)
app.include_router(jobs.router)
app.include_router(health.router)
app.include_router(stats.router)
app.include_router(dictionary.router)
app.include_router(vocabulary.router)
app.include_router(usage.router)


@app.get("/")
async def root():
    """Root endpoint."""
    return {"service": SERVICE_NAME, "version": VERSION, "status": "running"}


if mcp_app:
    # Mounted at "/" so its address is /mcp. It takes every path, so routes go above this line
    app.mount("/", mcp_app)


if __name__ == "__main__":
    import uvicorn

    # Railway는 PORT 환경변수를 제공
    port = int(os.getenv("PORT", 8000))
    # Disable uvicorn access logs to reduce noise
    # Application logs (via our structured logging) will still be captured
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        access_log=False,  # Disable uvicorn's access log (reduces duplicate logs)
    )
