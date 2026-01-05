from src.db import engine
from src.models import Base

def run_migrations():
    print("Running database migrations...")
    Base.metadata.create_all(bind=engine)
    print("Migrations complete.")

if __name__ == "__main__":
    run_migrations()
