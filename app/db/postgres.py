import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# 1. We grab the database URL from our Docker environment variables
# If running outside Docker for testing, it defaults to localhost
DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql://admin:secretpassword@localhost:5432/memory_db"
)

# 2. Create the SQLAlchemy Engine (The bridge to PostgreSQL)
engine = create_engine(DATABASE_URL)

# 3. Create a Session factory (How we talk to the database)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 4. Base class that all our database tables will inherit from
Base = declarative_base()

# 5. Dependency injection to get a database session for our API routes
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()