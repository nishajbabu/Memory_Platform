import os
import uuid
import datetime
from celery import Celery
from google import genai
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from app.db.vector_store import VectorStoreDAO
import logging

logger = logging.getLogger(__name__)

# ==========================================
# 1. Celery & Redis Setup
# ==========================================
REDIS_URL = os.getenv("REDIS_URL", "redis://redis_db:6379/0")
celery_app = Celery("memory_tasks", broker=REDIS_URL, backend=REDIS_URL)

# ==========================================
# 2. Pydantic Schema for Structured LLM Output
# ==========================================
class ExtractedFact(BaseModel):
    extracted_fact: str = Field(description="The exact memory text to store, written in first-person")
    category: str = Field(description="Category of the memory (e.g., preferences, health, family, work)")
    confidence_score: float = Field(description="AI confidence score between 0.0 and 1.0")

# ==========================================
# 3. LLM Network Call with Tenacity Retries
# ==========================================
@retry(
    stop=stop_after_attempt(3),  # Give up after 3 total attempts
    wait=wait_exponential(multiplier=1, min=2, max=10),  # Wait 2s, 4s, then 8s between retries
    retry=retry_if_exception_type(Exception),
    reraise=True
)
def call_gemini_with_retry(client: genai.Client, prompt: str):
    """
    Isolates the network call so Tenacity can automatically retry it upon failure.
    """
    logger.info("Attempting to contact Gemini API...")
    # Grab the model name from the environment, defaulting to 3.6-flash if missing
    target_model = os.getenv("GEMINI_MODEL_NAME", "gemini-3.6-flash")
    return client.models.generate_content(
        model=target_model,
        contents=prompt,
        config={
            'response_mime_type': 'application/json',
            'response_schema': list[ExtractedFact],
        },
    )

# ==========================================
# 4. The Asynchronous Worker Task
# ==========================================
@celery_app.task(name="extract_and_store_memory")
def process_memory_task(raw_text: str, user_id: str):
    """
    Intercepts raw user text, uses Gemini to extract structured facts, 
    and saves them directly into the vector database.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)
    
    prompt = f"""
    Analyze the following user input and extract any permanent or long-term factual memories.
    Format the output as a structured list.
    User Input: "{raw_text}"
    """
    
    try:
        # Call the heavily protected retry function
        response = call_gemini_with_retry(client, prompt)
        
        extracted_facts: list[ExtractedFact] = response.parsed
        
        if not extracted_facts:
            logger.info("No facts extracted by Gemini.")
            return "No facts extracted."
            
        for fact in extracted_facts:
            vector_id = f"mem_{uuid.uuid4().hex[:8]}"
            
            # --- TIMESTAMP GENERATION ---
            # Generate the current UTC time in standardized ISO format
            current_time = datetime.datetime.utcnow().isoformat()
            
            VectorStoreDAO.add_memory(
                vector_id=vector_id,
                text=fact.extracted_fact,
                metadata={
                    "user_id": user_id,
                    "category": fact.category,
                    "confidence": fact.confidence_score,
                    "timestamp": current_time  # Pass the generated timestamp to the database
                }
            )
            logger.info(f"Stored memory: {fact.extracted_fact} for user {user_id}")
            
        return f"Successfully processed {len(extracted_facts)} memories."
        
    except Exception as e:
        logger.error(f"FATAL: Failed to extract memory after 3 attempts. Error: {str(e)}")
        raise e