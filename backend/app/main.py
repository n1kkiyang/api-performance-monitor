import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import basic_auth_middleware
from app.config import settings
from app.database import engine, get_db
from app.models import Base
from app.routers import monitors, results
from app.services.checker import run_checker
from app.services.cleanup import run_cleanup


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    # Create any tables that don't exist yet (never changes existing ones).
    Base.metadata.create_all(bind=engine)
    # Start the background loops; the server keeps going while they run.
    tasks = [
        asyncio.create_task(run_checker()),  # pings monitors
        asyncio.create_task(run_cleanup()),  # deletes old results
    ]

    yield  # the server runs and handles requests while we're paused here

    # --- Shutdown ---
    # Stop the background loops cleanly, so nothing is left half-done.
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="API Performance Monitor", lifespan=lifespan)

# Check the password before every request (turned off if none is set).
app.middleware("http")(basic_auth_middleware)

# All data endpoints live under /api, e.g. /api/monitors.
app.include_router(monitors.router, prefix="/api")
app.include_router(results.router, prefix="/api")


@app.get("/health")
def health(db: Session = Depends(get_db)):
    # Run the simplest possible query to prove the database is reachable.
    # Public (no password) so the wake-up service can call it.
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


# Serve the built React app at "/" (only if it has been built).
# This must come LAST: it answers every path the routes above didn't match.
if settings.frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="frontend")
