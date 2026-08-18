from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.api.deps import get_db_session, get_current_user_id
from app.core.memory_engine import MemoryEngine
from app.core.extractor import process_memory_task
from app.models.sql_models import User

import logging

logger = logging.getLogger(__name__)

router = APIRouter()

# Request schema for context retrieval
class RetrieveContextRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Search query string")
    top_k: int = Field(default=3, ge=1, le=20)

# Request schema for async extraction
class ExtractMemoryRequest(BaseModel):
    raw_text: str = Field(..., min_length=2, description="Unstructured user text or conversation transcript")

# Request schema for creating a new user in PostgreSQL
class UserCreate(BaseModel):
    external_user_id: str = Field(..., description="The unique ID from your frontend/auth system")
    tenant_id: str = Field(default="default", description="For multi-tenant data isolation")

# ----------------------------------------------------
# 1. Asynchronous Fact Extraction Route
# ----------------------------------------------------
@router.post("/memory/add", status_code=status.HTTP_202_ACCEPTED)
def add_memory(
    payload: ExtractMemoryRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Accepts raw user text and queues an asynchronous background job 
    (via Redis + Celery) to extract facts with Gemini and store in ChromaDB.
    """
    process_memory_task.delay(raw_text=payload.raw_text, user_id=user_id)
    
    return {
        "status": "queued",
        "message": "Memory extraction job submitted successfully.",
        "user_id": user_id
    }

# ----------------------------------------------------
# 2. Context Retrieval & Prompt Formatting Route
# ----------------------------------------------------
@router.post("/retrieve-context", status_code=status.HTTP_200_OK)
def retrieve_context(
    payload: RetrieveContextRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Retrieves top relevant memories for a user query and returns 
    ranked results alongside a pre-formatted LLM system prompt block.
    """
    try:
        ranked_memories = MemoryEngine.retrieve_and_rank(
            query=payload.query,
            user_id=user_id,
            top_k=payload.top_k
        )
    except Exception as e:
        # Catch ChromaDB missing collection or connection errors gracefully
        logger.error(f"Graceful fallback during retrieval (Lazy Init likely): {str(e)}")
        ranked_memories = [] # Default to empty memories instead of crashing
    
    context_prompt = MemoryEngine.format_context_prompt(ranked_memories)
    
    return {
        "user_id": user_id,
        "query": payload.query,
        "count": len(ranked_memories),
        "memories": ranked_memories,
        "context_prompt": context_prompt
    }

# ----------------------------------------------------
# 3. User Details Route (Relational DB Lookup)
# ----------------------------------------------------
@router.get("/users/{user_id}", status_code=status.HTTP_200_OK)
def get_user_details(
    user_id: str,
    db: Session = Depends(get_db_session),
    auth_user: str = Depends(get_current_user_id)
):
    """
    Fetches user account metadata from the PostgreSQL relational store.
    """
    try:
        user = db.query(User).filter(User.external_user_id == user_id).first()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User '{user_id}' not found in the relational database."
            )
            
        return {
            "id": str(user.id),
            "external_user_id": user.external_user_id,
            "tenant_id": user.tenant_id,
            "created_at": user.created_at
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Database Error in get_user_details: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database connection error or tables not initialized."
        )

# ----------------------------------------------------
# 4. User Registration Route (Relational DB Insert)
# ----------------------------------------------------
@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db_session),
    auth_user: str = Depends(get_current_user_id)
):
    """
    Registers a new user profile in the PostgreSQL database.
    """
    try:
        existing_user = db.query(User).filter(User.external_user_id == payload.external_user_id).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"User '{payload.external_user_id}' already exists."
            )
            
        # Removed the email field to match your SQL schema exactly
        new_user = User(
            external_user_id=payload.external_user_id,
            tenant_id=payload.tenant_id
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        
        return {
            "status": "success",
            "message": "User registered successfully in PostgreSQL",
            "id": str(new_user.id),
            "external_user_id": new_user.external_user_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create user: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register user in the database."
        )