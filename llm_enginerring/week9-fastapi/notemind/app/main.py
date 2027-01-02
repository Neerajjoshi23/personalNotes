import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import get_engine
from app.errors import install_error_handlers
from app.llm import LLMClient
from app.logging_setup import setup_logging
from app.middleware import request_id_middleware
from app.routers.auth import router as auth_route
from app.routers.demo import router as demo_route
from app.routers.notes import router as notes_route
from app.routers.tags import router as tags_route

log= logging.getLogger("NOTEMIND")

@asynccontextmanager
async def lifespan(app:FastAPI)-> AsyncIterator[None]: 
    #Here we do stuff before setting the server up
    log.warning("Starting the server setup")
    setting = get_settings()
    app.state.llm = LLMClient(setting)
    log.warning(f"setting has been fetched : {setting}")
    yield
    db_engine = get_engine()
    db_engine.dispose()# close all connections in the pool
    await app.state.llm.aclose()
    log.warning("Stoping the server")
    
    
    
#App factory pattern
def create_app() -> FastAPI:
    app = FastAPI(title="NoteMind API", version="0.1.0",lifespan=lifespan)
    # Middleware: the LAST added is the OUTERMOST.
    settings = get_settings()
    setup_logging(settings.logging_level)
    app.middleware("http")(request_id_middleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allow_origins,   # exact origins, never "*" (section 7)
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-Id", "If-Match"],
        expose_headers=["Location", "X-Request-Id", "Idempotent-Replayed", "Retry-After", "ETag"],
    )
    app.include_router(notes_route) 
    app.include_router(demo_route)
    app.include_router(tags_route)
    app.include_router(auth_route)
    @app.get("/health")
    def health() -> dict[str,str]:
        return {"status":"ok"}
    install_error_handlers(app)
    return app
    
app=create_app()