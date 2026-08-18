import random
from locust import HttpUser, task, between

class MemoryAPIUser(HttpUser):
    # Simulate a realistic user waiting 1 to 3 seconds between actions
    wait_time = between(1, 3) 
    
    def on_start(self):
        """
        Runs automatically when a simulated user spawns.
        Sets up the authentication headers for all subsequent requests.
        """
        self.client.headers.update({
            "Authorization": "Bearer super-secret-dev-token",
            "Content-Type": "application/json"
        })

    @task(3)
    def test_add_memory_async(self):
        """
        Simulates the user sending a chat message. 
        Weight of 3 means this executes 3x more often than other tasks.
        """
        facts = [
            "I love programming in Python.",
            "My favorite framework is FastAPI.",
            "I am building a high-concurrency memory engine.",
            "I prefer dark mode on my IDE."
        ]
        payload = {
            "raw_text": random.choice(facts)
        }
        
        # We expect a rapid 202 Accepted response here due to Celery
        with self.client.post("/api/v1/memory/add", json=payload, name="POST /memory/add", catch_response=True) as response:
            if response.status_code == 202:
                response.success()
            else:
                response.failure(f"Expected 202, got {response.status_code}")

    @task(1)
    def test_retrieve_context(self):
        """
        Simulates the AI querying the memory engine before responding.
        """
        payload = {
            "query": "What programming languages do I like?",
            "top_k": 3
        }
        
        # We expect a 200 OK response with the formatted context
        with self.client.post("/api/v1/retrieve-context", json=payload, name="POST /retrieve-context", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Expected 200, got {response.status_code}")

    @task(1)
    def test_get_user(self):
        """
        Simulates a relational database lookup for the user profile.
        """
        with self.client.get("/api/v1/users/mock_user_12345", name="GET /users/{id}", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Expected 200, got {response.status_code}")