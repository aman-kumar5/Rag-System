import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.config import settings
from app.api import routes_health, routes_query, routes_documents, routes_version
from app.db.session import init_db

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up LawLens backend...")
    init_db()
    yield
    logger.info("Shutting down LawLens backend...")

app = FastAPI(
    title="LawLens API",
    version="0.1.0",
    description="Explainable AI legal-intelligence platform for Indian Law",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_health.router, prefix="/api", tags=["Health"])
app.include_router(routes_query.router, prefix="/api", tags=["Query"])
app.include_router(routes_documents.router, prefix="/api", tags=["Documents"])
app.include_router(routes_version.router, prefix="/api", tags=["Version Checker"])

@app.get("/", include_in_schema=False)
async def root_redirect():
    return RedirectResponse(url="/docs")
