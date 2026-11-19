import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.auth import basic_auth_middleware
from app.config import settings
from app.database import engine, get_db
from app.logging_config import setup_logging
from app.migrate import run_migrations
from app.routers import monitors, results
from app.services.checker import run_checker
from app.services.cleanup import run_cleanup
from app.spa import SPAStaticFiles


setup_logging(settings.log_level)
logger = logging.getLogger(__name__)

# The database address without the password, safe to print in logs.
SAFE_DB_URL = engine.url.render_as_string(hide_password=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    # Apply any database migrations that haven't run yet. This is also the
    # first time we talk to the database, so a clear message here saves a
    # lot of head-scratching over a 50-line traceback.
    try:
        run_migrations()
    except OperationalError as exc:
        logger.error(
            "Cannot connect to the database at %s. Is PostgreSQL running? "
            "(Try: brew services start postgresql@17) Details: %s",
            SAFE_DB_URL,
            exc.orig,
        )
        raise RuntimeError("Database unavailable at startup") from None
    logger.info("Database ready at %s", SAFE_DB_URL)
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

# ---------- Consistent error responses ----------
# Every error the API returns has the same shape: {"detail": "..."}
# (FastAPI already does this for 404/422). The frontend's client.js reads it.


@app.exception_handler(OperationalError)
async def database_unavailable(request: Request, exc: OperationalError):
    """The database went away while the server was running (e.g. PostgreSQL
    was stopped): answer 503 "try again later" instead of a vague 500."""
    logger.error("Database error on %s %s: %s", request.method, request.url.path, exc.orig)
    return JSONResponse(
        status_code=503, content={"detail": "Database unavailable. Is PostgreSQL running?"}
    )


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    """A bug: log the full details for us, but don't show internals
    (file paths, SQL, ...) to whoever made the request."""
    logger.exception("Unexpected error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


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
