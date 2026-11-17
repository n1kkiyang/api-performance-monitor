from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings

# The engine manages the actual connections to PostgreSQL.
engine = create_engine(settings.database_url)

# A "session" is one conversation with the database: run some queries, then close.
SessionLocal = sessionmaker(bind=engine)


def get_db():
    """Give an endpoint a database session, and always close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
