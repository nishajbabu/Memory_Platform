from typing import Generator
from fastapi import Depends
from sqlalchemy.orm import Session
from app.db.postgres import get_db
from app.core.security import verify_bearer_token

# Re-export get_db for cleaner API imports
def get_db_session() -> Generator[Session, None, None]:
    yield from get_db()

# Security dependency shortcut
def get_current_user_id(authenticated_user_id: str = Depends(verify_bearer_token)) -> str:
    return authenticated_user_id