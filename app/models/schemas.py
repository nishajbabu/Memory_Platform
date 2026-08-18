from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime

# ==========================================
# 1. Incoming Data (What the user sends us)
# ==========================================
class MemoryCreate(BaseModel):
    extracted_fact: str = Field(..., min_length=2, description="The exact memory text to store")
    category: str = Field(default="general", description="Category of the memory")
    confidence_score: float = Field(default=1.0, ge=0.0, le=1.0, description="AI confidence score")

# ==========================================
# 2. Outgoing Data (What we send back)
# ==========================================
class MemoryResponse(BaseModel):
    id: UUID
    extracted_fact: str
    category: str
    confidence_score: float
    created_at: datetime

    class Config:
        from_attributes = True