from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.config import Config

engine = create_engine(Config.DATABASE_URL, pool_size=5, max_overflow=10)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
