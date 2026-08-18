import pytest
from unittest.mock import patch
from app.db.vector_store import VectorStoreDAO, collection

# ==========================================
# 1. The Setup: Mocking the AI
# ==========================================
# We create a fake embedding (a list of 768 floats) so we don't hit the real Gemini API
FAKE_EMBEDDING = [0.1] * 768  

@pytest.fixture(autouse=True)
def mock_gemini_embedding():
    """Intercepts any call to generate_embedding and returns our fake math instead."""
    with patch.object(VectorStoreDAO, 'generate_embedding', return_value=FAKE_EMBEDDING):
        yield

@pytest.fixture(autouse=True)
def clean_database():
    """Wipes the local test collection before every single test so we start fresh."""
    existing_docs = collection.get()
    if existing_docs["ids"]:
        collection.delete(ids=existing_docs["ids"])
    yield

# ==========================================
# 2. The Test: Tenant Isolation & Searching
# ==========================================
def test_tenant_isolation_in_vector_search():
    """
    PROVES: User A can only retrieve User A's memories, even if User B has identical data.
    """
    
    # 1. Insert memory for User A
    VectorStoreDAO.add_memory(
        vector_id="vec_user_A_001",
        text="I am allergic to peanuts.",
        metadata={"user_id": "user_A"}
    )
    
    # 2. Insert memory for User B
    VectorStoreDAO.add_memory(
        vector_id="vec_user_B_001",
        text="I love eating peanuts.",
        metadata={"user_id": "user_B"}
    )
    
    # 3. Perform a search AS User A
    results_for_a = VectorStoreDAO.search_memories(
        query="What do I think about peanuts?",
        user_id="user_A",
        top_k=5
    )
    
    # 4. Assertions (The actual proof)
    retrieved_ids = results_for_a["ids"][0]
    
    assert len(retrieved_ids) == 1, "User A should only get exactly 1 memory back"
    assert "vec_user_A_001" in retrieved_ids, "User A must retrieve their own memory"
    assert "vec_user_B_001" not in retrieved_ids, "CRITICAL FAILURE: User A saw User B's data!"