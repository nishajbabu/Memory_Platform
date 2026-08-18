import os
import chromadb
from chromadb.config import Settings
from google import genai
from google.genai import types

# ==========================================
# 1. Configuration Constants
# ==========================================
CHROMA_HOST = os.getenv("CHROMA_HOST", "chroma_db")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

genai_client = genai.Client(api_key=GEMINI_API_KEY)

# ==========================================
# 2. Lazy Initialization (The Fix)
# ==========================================
_chroma_client = None
_collection = None

def get_chroma_collection():
    """
    Connects to the database ONLY when needed, preventing startup crashes 
    if the database container is still booting up.
    """
    global _chroma_client, _collection
    if _collection is None:
        _chroma_client = chromadb.HttpClient(
            host=CHROMA_HOST, 
            port=CHROMA_PORT, 
            settings=Settings(allow_reset=True)
        )
        _collection = _chroma_client.get_or_create_collection(
            name="enterprise_memory_store",
            metadata={"hnsw:space": "cosine"}
        )
    return _collection

# ==========================================
# 3. Build the Vector Access Object (DAO)
# ==========================================
class VectorStoreDAO:
    """Data Access Object for interacting with ChromaDB."""
    
    @staticmethod
    def generate_embedding(text: str) -> list[float]:
        response = genai_client.models.embed_content(
            model='gemini-embedding-001',
            contents=text,
            config=types.EmbedContentConfig(
                output_dimensionality=768,
                task_type='RETRIEVAL_DOCUMENT'
            )
        )
        return response.embeddings[0].values

    @staticmethod
    def add_memory(vector_id: str, text: str, metadata: dict):
        embedding = VectorStoreDAO.generate_embedding(text)
        
        # Connect safely right before saving
        collection = get_chroma_collection()
        collection.add(
            ids=[vector_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[metadata]
        )

    @staticmethod
    def search_memories(query: str, user_id: str, top_k: int = 5):
        query_embedding = VectorStoreDAO.generate_embedding(query)
        
        # Connect safely right before searching
        collection = get_chroma_collection()
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where={"user_id": user_id}
        )
        return results