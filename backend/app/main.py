from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.models import Base
from app.routers import monitors


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once when the server starts: create any tables that don't exist yet.
    # (It never changes or deletes existing tables.)
    Base.metadata.create_all(bind=engine)
    yield
    # Anything after "yield" would run when the server shuts down.


app = FastAPI(title="API Performance Monitor", lifespan=lifespan)

# Plug the /monitors endpoints into the app.
app.include_router(monitors.router)


@app.get("/")
def root():
    return {"message": "Hello from the API Performance Monitor"}


@app.get("/health")
def health(db: Session = Depends(get_db)):
    # Run the simplest possible query to prove the database is reachable.
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}
