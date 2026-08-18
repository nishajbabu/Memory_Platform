import pytest
from fastapi.testclient import TestClient
from app.main import app

# Create a fake client to simulate API requests without needing a browser
client = TestClient(app)

# We use the fake token you set up in your security.py file
HEADERS = {
    "Authorization": "Bearer super-secret-dev-token",
    "Content-Type": "application/json"
}

def test_health_check():
    """Test if the microservice is alive."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    # FIX: Only check the specific 'status' key so extra metadata doesn't break the test
    assert response.json().get("status") == "healthy"

def test_unauthorized_access():
    """Test if the API correctly blocks requests without a security token."""
    response = client.post("/api/v1/memory/add", json={"raw_text": "I love Python."})
    # FIX: Expect 403 Forbidden, matching FastAPI's default HTTPBearer rejection behavior
    assert response.status_code == 403

def test_add_memory_accepted():
    """Test if the async memory ingestion route returns the correct 202 Accepted status."""
    payload = {
        "raw_text": "I am a computer science student and my project is an IoT railway system."
    }
    response = client.post(
        "/api/v1/memory/add", 
        json=payload, 
        headers=HEADERS
    )
    assert response.status_code == 202
    assert response.json()["status"] == "queued"