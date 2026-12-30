import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routes.connections import router as connections_router
from app.routes.projects import router as projects_router
from app.routes.comparisons import router as comparisons_router
from app.routes.migrations import router as migrations_router
from app.routes.reports import router as reports_router
from app.routes.dumps import router as dumps_router
from app.routes.jobs import router as jobs_router
from app.routes.project_members import router as project_members_router
from app.routes.profile import router as profile_router
from app.routes.chat import router as chat_router
from app.routes.notifications import router as notifications_router
from app.middleware.rate_limit import ApiRateLimitMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("dblens")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing DB-Lens database schema and default seeds...")
    init_db()
    logger.info("DB-Lens Suite ready.")
    yield


app = FastAPI(
    title="DB-Lens Suite API",
    description="Cross-Database Schema & Data Synchronization Engine (PostgreSQL, MySQL, Oracle, MSSQL)",
    version="2.0.0",
    lifespan=lifespan
)

# Rate Limiting & CORS Middleware
app.add_middleware(ApiRateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Routers
app.include_router(connections_router)
app.include_router(projects_router)
app.include_router(comparisons_router)
app.include_router(migrations_router)
app.include_router(reports_router)
app.include_router(dumps_router)
app.include_router(jobs_router)
app.include_router(project_members_router)
app.include_router(profile_router)
app.include_router(chat_router)
app.include_router(notifications_router)


@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": "DB-Lens Suite",
        "supported_engines": ["mysql", "postgresql", "oracle", "sqlserver"],
        "export_formats": ["html", "excel", "pdf"]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

