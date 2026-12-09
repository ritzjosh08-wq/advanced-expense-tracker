import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if DATABASE_URL is None:
    raise RuntimeError("DATABASE_URL is not set. Check backend/.env")

# Hosting providers (Neon, Render, Heroku...) give URLs like "postgresql://..." or
# "postgres://...". SQLAlchemy needs to be told to use the psycopg 3 driver.
for prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.removeprefix(prefix)
        break

# pool_pre_ping checks a connection still works before using it, and pool_recycle
# replaces connections before Neon's idle timeout closes them, so requests after a quiet
# spell don't fail or wait on a dead connection. Five kept open (plus five extra under
# load) suits one small server and stays well inside Neon's connection limit.
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=int(os.getenv("DB_POOL_RECYCLE") or 300),
    pool_size=int(os.getenv("DB_POOL_SIZE") or 5),
    max_overflow=int(os.getenv("DB_MAX_OVERFLOW") or 5),
)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
