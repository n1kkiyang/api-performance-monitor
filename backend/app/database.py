from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings

# The engine manages the actual connections to PostgreSQL.
# pool_pre_ping: cloud databases sometimes close idle connections; this checks
# each connection still works before using it, and reconnects if not.
engine = create_engine(settings.database_url, pool_pre_ping=True)

# A "session" is one conversation with the database: run some queries, then close.
SessionLocal = sessionmaker(bind=engine)


def get_db():
    """Give an endpoint a database session, and always close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
