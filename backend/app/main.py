import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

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

# Plug the endpoint groups into the app.
app.include_router(monitors.router)
app.include_router(results.router)


@app.get("/")
def root():
    return {"message": "Hello from the API Performance Monitor"}


@app.get("/health")
def health(db: Session = Depends(get_db)):
    # Run the simplest possible query to prove the database is reachable.
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}
