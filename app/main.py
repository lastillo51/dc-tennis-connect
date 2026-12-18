"""FastAPI application entry point for DC Tennis Connect."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes.auth import router as auth_router
from app.api.routes.bookings import router as bookings_router
from app.api.routes.courts import router as courts_router
from app.api.routes.schedules import router as schedules_router
from app.web.routes import router as web_router

from app.api.routes.players import (
    router as players_router,
)

from app.api.routes.matches import (
    router as matches_router,
)

BASE_DIR = Path(__file__).resolve().parent


app = FastAPI(
    title="DC Tennis Connect",
    description=(
        "Find public tennis courts and connect "
        "with players in Washington, D.C."
    ),
    version="0.1.0",
)


# Static frontend assets.
app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static",
)


# Application API routers.
app.include_router(courts_router)
app.include_router(schedules_router)
app.include_router(bookings_router)
app.include_router(auth_router)
app.include_router(players_router)
app.include_router(matches_router)

# Server-rendered frontend routes.
app.include_router(web_router)


@app.get("/")
def read_root():
    """Return the application welcome message."""

    return {
        "application": "DC Tennis Connect",
        "message": "Welcome to DC Tennis Connect!",
    }


@app.get("/health")
def health_check():
    """Return the application health status."""

    return {
        "status": "healthy",
    }