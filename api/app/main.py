"""Point d'entrée de l'application FastAPI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import init_db
from app.routers import account, applications, auth, jobs, matches, profile


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialise les répertoires et les tables en environnement de développement."""
    settings = get_settings()
    settings.ensure_directories()
    if settings.DATABASE_URL.startswith("sqlite"):
        init_db()
    yield


def create_app() -> FastAPI:
    """Construit et configure l'instance FastAPI."""
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        description="API REST de matching offre d'emploi (captures & PDF) / profil candidat avec VLM",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    prefix = "/api/v1"
    app.include_router(auth.router, prefix=prefix)
    app.include_router(profile.router, prefix=prefix)
    app.include_router(jobs.router, prefix=prefix)
    app.include_router(matches.router, prefix=prefix)
    app.include_router(applications.router, prefix=prefix)
    app.include_router(account.router, prefix=prefix)

    @app.get("/health", tags=["account"])
    def root_health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
