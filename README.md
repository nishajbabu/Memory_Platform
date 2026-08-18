# Enterprise Memory & RAG Platform

**Author:** Nishaj Ahmed Babu  
**Target System:** High-Concurrency, Multi-Tenant Memory API for Conversational & Enterprise AI  

---

## Project Overview

Traditional Retrieval-Augmented Generation (RAG) is purely static. This project introduces a **stateful Memory Service** that provides continuity across multiple user sessions. It leverages a dual-database architecture to separate strict relational business logic from semantic vector math, ensuring high-performance context injection without blocking user chat responses.

### Key Features

* **Dual-Database Architecture:** Uses PostgreSQL for secure relational state (users, sessions) and ChromaDB for semantic vector retrieval.
* **Asynchronous Fact Extraction:** Utilizes Celery and Redis to process background embedding generation, ensuring sub-150ms retrieval latency on the main API thread.
* **Strict Multi-Tenant Security:** Enforces hard database predicates to guarantee zero cross-user context leakage.
* **Automated Latency Benchmarking:** Fully tested with Pytest for reliability and speed.

---

## Technology Stack

* **Framework:** FastAPI (Python 3.11)
* **Relational Database:** PostgreSQL & SQLAlchemy ORM
* **Vector Database:** ChromaDB
* **Background Worker:** Celery & Redis
* **LLM Engine:** Google Gemini (gemini-3.5-flash)
* **Infrastructure:** Docker & Docker Compose

---

## Setup & Installation

### 1. Prerequisites

Ensure you have the following installed on your host machine:

* Docker
* Docker Compose
* Git

### 2. Environment Variables

Create a `.env` file in the root directory and add the following configurations:

```env
# Application Settings
ENVIRONMENT=development
API_SECRET_TOKEN=super-secret-dev-token

# LLM Configuration
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL_NAME=gemini-3.6-flash

# Database Connections
DATABASE_URL=postgresql://postgres:postgres@postgres_db:5432/memory_db
REDIS_URL=redis://redis_db:6379/0
CHROMA_DB_DIR=./chroma_data

```

### 3. Build and Start the Containers

Launch the entire microservice architecture using Docker Compose:

```bash
docker compose up -d --build

```

### 4. Initialize the Database (Alembic Migrations)

Once the containers are running, you must build the relational tables inside PostgreSQL:

```bash
docker compose exec api alembic revision --autogenerate -m "Create initial tables"
docker compose exec api alembic upgrade head

```

---

## 📖 API Documentation & Usage

Once running, the interactive Swagger UI documentation is available at:

`http://localhost:8000/docs`

### Authentication

All requests require a Bearer Token in the headers:

`Authorization: Bearer super-secret-dev-token`

### Core Endpoints

### 1. Register a User (PostgreSQL)

* `POST /api/v1/users`
* Formally registers a user's external ID into the relational database.

### 2. Ingest Memory (Asynchronous)

* `POST /api/v1/memory/add`
* Accepts raw user text, returns a `202 Accepted` immediately, and queues a Redis background task for the LLM to extract facts and write to ChromaDB.

### 3. Retrieve Augmented Context

* `POST /api/v1/retrieve-context`
* Performs a semantic search in ChromaDB, applies metadata filtering for security, and returns a formatted system prompt injected with the user's historical facts.

---

## Automated Testing

This platform includes a robust suite of automated integration tests to verify database connectivity, security middleware, and endpoint health.

To execute the test suite, run:

```bash
docker compose exec api python -m pytest app/tests/test_api.py -v

```

---

## Enterprise Architectural Considerations

* **Memory Poisoning Mitigation:** Implements strict prompt instructions to prioritize recent timestamps, automatically resolving temporal contradictions.
* **Denial of Wallet Protection:** Exposes configurable `top_k` and `max_chars` parameters validated via Pydantic to prevent LLM context window overflow.
* **Extensibility:** The `tenant_id` implementation allows this microservice to be deployed in B2B SaaS environments natively.

---
