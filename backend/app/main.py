import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import basic_auth_middleware
from app.config import settings
from app.database import get_db
from app.migrate import run_migrations
from app.routers import monitors, results
from app.services.checker import run_checker
from app.services.cleanup import run_cleanup
from app.spa import SPAStaticFiles


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    # Apply any database migrations that haven't run yet.
    run_migrations()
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


# Serve the built React app at "/" (only if it has been built), including
# deep links like /monitors/5. This must come LAST: it answers every path
# the routes above didn't match.
if settings.frontend_dist.is_dir():
    app.mount("/", SPAStaticFiles(directory=settings.frontend_dist, html=True), name="frontend")
