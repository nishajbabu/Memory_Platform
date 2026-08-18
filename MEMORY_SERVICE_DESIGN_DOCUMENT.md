# Memory Service Design Document

**Document Title:** Enterprise Memory & RAG Platform Architecture  
**Author:** Nishaj Ahmed Babu  
**Assigned Module:** Memory & RAG Platform  
**Target System:** High-Concurrency, Multi-Tenant Memory API for Conversational & Enterprise AI  

---

## 1. Technology Research

### Core Concepts

Traditional Retrieval-Augmented Generation (RAG) is purely **static**—it pulls document chunks based on semantic similarity to a single query. A **Memory Service** introduces **statefulness** and **continuity** across multiple user sessions.

AI Memory is structured into three cognitive tiers:

1. **Short-Term / Episodic Memory:** Stores immediate conversation history within the current active session.
2. **Long-Term / Semantic Memory:** Stores extracted facts, user preferences, and business knowledge across weeks or months.
3. **Procedural Memory:** Stores rules, agent system instructions, and tool usage patterns.

### System Workflow

```text
[User Query] ──> [API Gateway] ──> [Memory Manager] ──> (1. Retrieve Episodes & Facts)
                                         │
                                         ├──> [Vector Search (ChromaDB)]
                                         └──> [Relational Metadata (PostgreSQL)]
                                         │
[LLM Response] <── [Augmented Prompt] <──┘ (2. Assemble Context)
       │
       └──> [Async Fact Extraction Pipeline] ──> (3. Write Back Verified Facts)

```

### Benefits & Limitations

* **Benefits:** Prevents repetitive user questions, enables deep personalization, cuts token costs by injecting only relevant historical facts instead of full chat histories.
* **Limitations:** Risk of "memory poisoning" (if an LLM hallucinates a fact and saves it to long-term memory), database latency, and multi-tenant security risks.

### Enterprise Use Cases

* **Customer Support AI:** Remembers past product issues across email, chat, and phone calls.
* **Financial & Legal Copilots:** Retains client portfolio preferences and compliance rules.
* **Multi-Agent Systems:** Serves as a shared state store where multiple AI agents pass context to one another.

### Open-Source Solutions

* **Mem0:** Lightweight, graph-aware vector memory layer.
* **Zep / Graphiti:** Temporal memory engine specializing in knowledge graphs.
* **ChromaDB / Qdrant:** High-performance open-source vector engines.

### Best Practices

* **Asynchronous Writes:** Never force the user to wait for memory extraction during a live chat response.
* **Strict Tenant Isolation:** Always filter vector searches with `user_id` and `tenant_id` at the database index level.
* **Promotion Gating:** Run a lightweight classifier to verify facts before promoting them to long-term memory.

---

## 2. Architecture & Design Diagrams

### 2.1 High-Level Architecture Diagram

```mermaid
graph TD
    User([User / Client App]) -->|HTTPS REST| Gateway[API Gateway / FastAPI]
    
    subgraph Core Platform
        Gateway --> Auth[Auth & Rate Limiter]
        Auth --> MM[Memory Manager Service]
        MM --> Router[Context Router]
        
        Router -->|Semantic Query| VDB[(ChromaDB Vector Store)]
        Router -->|Session / User Metadata| RDB[(PostgreSQL Relational DB)]
        
        MM -->|Construct Prompt| LLM[Google Gemini / LLM Engine]
    end
    
    LLM -->|Stream Response| User
    LLM -->|Raw Interaction| AsyncQueue[Redis Task Queue]
    
    subgraph Async Memory Processing
        AsyncQueue --> Extractor[Fact Extraction Worker]
        Extractor -->|Verified Facts| VDB
    end

```

### 2.2 Component Diagram

```mermaid
graph TB
    subgraph API Layer
        Endpoints[FastAPI Router\n/memory/add, /memory/search]
        Middleware[Bearer Auth & Pydantic Validation]
    end

    subgraph Service Layer
        Engine[Memory Engine]
        Ranker[Context Relevance Ranker]
        Summarizer[Session Summarizer]
    end

    subgraph Data Access Layer
        VectorDAO[Vector Storage Client]
        RelationalDAO[PostgreSQL ORM - SQLAlchemy]
    end

    subgraph External Dependencies
        Chroma[ChromaDB / Vector DB]
        Postgres[(PostgreSQL Database)]
        Gemini[Google Gemini API]
    end

    Endpoints --> Middleware
    Middleware --> Engine
    Engine --> Ranker
    Engine --> Summarizer
    Ranker --> VectorDAO
    Summarizer --> RelationalDAO
    VectorDAO --> Chroma
    RelationalDAO --> Postgres
    Engine --> Gemini

```

### 2.3 Sequence Diagram (Read & Async Write Path)

```mermaid
sequenceDiagram
    autonumber
    participant Client as User / Dashboard
    participant API as FastAPI Gateway
    participant MM as Memory Manager
    participant VDB as ChromaDB (Vector)
    participant LLM as Google Gemini
    participant Queue as Redis Queue / Worker

    Client->>API: POST /v1/memory/retrieve-context (user_id, query)
    API->>MM: Fetch Context
    MM->>VDB: Query Vectors (Filter: user_id, top_k=5)
    VDB-->>MM: Return Top Relevant Memory Chunks
    MM-->>API: Assembled Context String
    API-->>Client: Return Context Payload

    Note over Client, LLM: Conversation Turn Occurs

    Client->>API: POST /v1/memory/add (user_id, message)
    API->>Queue: Enqueue Async Fact Extraction Task
    API-->>Client: 202 Accepted (Immediate Response)
    
    Queue->>LLM: Extract Key Facts & Entities
    LLM-->>Queue: Extracted Fact JSON
    Queue->>VDB: Store Embeddings with Metadata Tagging

```

### 2.4 Data Flow Diagram (DFD - Level 1)

```mermaid
graph LR
    P1[User Input] --> D1((1.0 Authenticate & Validate))
    D1 --> D2((2.0 Context Retrieval))
    D2 --> DB1[(Vector Store)]
    DB1 --> D2
    D2 --> D3((3.0 Prompt Augmentation))
    D3 --> P2[LLM Engine]
    P2 --> D4((4.0 Response Generation))
    D4 --> Output[User Response]
    
    D4 --> D5((5.0 Background Fact Extraction))
    D5 --> DB1
    D5 --> DB2[(PostgreSQL Logs)]

```

### 2.5 Deployment Diagram

```mermaid
graph TB
    subgraph Host Machine / Cloud VM
        subgraph Docker Bridge Network
            Nginx[Container: Nginx Reverse Proxy]
            App[Container: FastAPI Application]
            Worker[Container: Celery / Redis Async Worker]
            Chroma[Container: ChromaDB Vector Engine]
            Postgres[Container: PostgreSQL Database]
        end
        
        Vol1[(Docker Volume: postgres_data)]
        Vol2[(Docker Volume: chroma_data)]
    end

    Nginx -->|Port 80/443| App
    App --> Worker
    App --> Chroma
    App --> Postgres
    Worker --> Chroma
    Worker --> Postgres

    Postgres --- Vol1
    Chroma --- Vol2

```

---

## 3. Technology Comparison

| Comparison Dimension | Mem0 (Vector-First) | Zep / Graphiti (Graph-First) | LangChain / LlamaIndex Memory |
| --- | --- | --- | --- |
| **Primary Architecture** | Hybrid Vector store with metadata-based entity graph. | Temporal Knowledge Graph (tracks *time-based* state changes). | In-memory / Buffer Window arrays appended to prompts. |
| **Search Latency** | **Low (< 50ms):** Direct ANN vector lookup. | **Medium (100–250ms):** Graph traversal query overhead. | **Very Low (< 10ms):** Pure array slicing. |
| **Temporal Awareness** | Basic timestamp filtering. | **Exceptional:** Understands "User *used to* like X, now likes Y". | Poor / None. |
| **Scalability** | **High:** Scales horizontally with standard Vector DBs. | **Medium:** Requires graph database cluster management. | **Low:** Bottlenecks context windows as history grows. |
| **Multi-Tenancy** | Native via metadata filtering (`user_id`, `tenant_id`). | Supported via isolated sub-graphs. | Manual application-level handling. |
| **Recommendation** | **SELECTED:** Best balance of speed, cost, and developer control. | Excellent for complex enterprise entity modeling. | Suitable only for basic prototypes. |

---

## 4. Project Structure

```text
memory_platform/
├── .env.example                 # Environment variable template
├── Dockerfile                   # Production container definition
├── docker-compose.yml           # Multi-container orchestration
├── requirements.txt             # Locked Python dependencies
├── README.md                    # Setup and API documentation
│
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI entry point & lifespan startup
│   ├── config.py                # Pydantic BaseSettings config
│   │
│   ├── api/                     # Route Handlers
│   │   ├── __init__.py
│   │   ├── deps.py              # Security & DB session dependencies
│   │   └── v1/
│   │       ├── endpoints.py     # REST endpoints (/memory/add, /search, etc.)
│   │       └── health.py        # Health check endpoint
│   │
│   ├── core/                    # Core Business Logic
│   │   ├── __init__.py
│   │   ├── memory_engine.py     # Main retrieval & context ranking logic
│   │   ├── extractor.py         # Async LLM fact-extraction pipeline
│   │   └── security.py          # API key & Bearer token validation
│   │
│   ├── db/                      # Persistence Layer
│   │   ├── __init__.py
│   │   ├── postgres.py          # SQLAlchemy session setup
│   │   └── vector_store.py      # ChromaDB client & collection management
│   │
│   ├── models/                  # Database Models
│   │   ├── sql_models.py        # SQLAlchemy relational ORM entities
│   │   └── schemas.py           # Pydantic request/response validation schemas
│   │
│   └── tests/                   # Automated Testing Suite
│       ├── test_api.py          # End-to-end endpoint tests
│       └── test_memory.py       # Unit tests for vector search & fact extraction
|       └── locustfile.py        # Concurrent user load & stress testing
```

---

## 5. API Design

### Authentication

All requests must include a valid HTTP Bearer token in the header:

`Authorization: Bearer <API_SECRET_KEY>`

---

### Endpoint 1: Ingest Memory (`POST /v1/memory/add`)

**Request Payload:**

```json
{
  "user_id": "usr_987654",
  "session_id": "sess_12345",
  "role": "user",
  "content": "I am allergic to peanuts and I prefer flying with Delta Airlines.",
  "metadata": {
    "channel": "web_chat",
    "location": "Chennai"
  }
}

```

**Response Payload (`202 Accepted`):**

```json
{
  "status": "success",
  "message": "Memory queued for background fact extraction",
  "job_id": "job_abc123456",
  "timestamp": "2026-08-04T18:00:00Z"
}

```

---

### Endpoint 2: Retrieve Context (`POST /v1/memory/retrieve-context`)

**Request Payload:**

```json
{
  "user_id": "usr_987654",
  "query": "Book me a flight to Chicago and order a snack.",
  "top_k": 3,
  "min_relevance_score": 0.65
}

```

**Response Payload (`200 OK`):**

```json
{
  "user_id": "usr_987654",
  "retrieved_memories": [
    {
      "memory_id": "mem_001",
      "fact": "User is allergic to peanuts.",
      "score": 0.89,
      "category": "health_preference"
    },
    {
      "memory_id": "mem_002",
      "fact": "User prefers flying with Delta Airlines.",
      "score": 0.84,
      "category": "travel_preference"
    }
  ],
  "augmented_context_string": "USER PREFERENCES:\n- User is allergic to peanuts.\n- User prefers flying with Delta Airlines."
}

```

---

### Endpoint 3: Delete User Memory (`DELETE /v1/memory/users/{user_id}`)

**Response Payload (`200 OK`):**

```json
{
  "status": "deleted",
  "user_id": "usr_987654",
  "records_removed": {
    "vector_embeddings": 14,
    "relational_sessions": 3
  }
}

```

---

### Standard Error Response Matrix

| HTTP Status | Error Type | JSON Response Structure |
| --- | --- | --- |
| **`400 Bad Request`** | Validation Error | `{"error": "Invalid Payload", "details": "Field 'user_id' is required"}` |
| **`401 Unauthorized`** | Auth Failure | `{"error": "Unauthorized", "details": "Invalid or missing Bearer token"}` |
| **`422 Unprocessable`** | Type Error | `{"error": "Type Mismatch", "details": "'top_k' must be an integer"}` |
| **`500 Internal Error`** | Server Error | `{"error": "Database Timeout", "details": "Vector store connection reset"}` |

---

## 6. Database Design

### 6.1 Relational Database ER Diagram (PostgreSQL)

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : owns
    SESSIONS ||--o{ CONVERSATION_LOGS : contains
    USERS ||--o{ MEMORY_FACTS : possesses

    USERS {
        uuid id PK
        string external_user_id UK
        string tenant_id
        timestamp created_at
    }

    SESSIONS {
        uuid id PK
        uuid user_id FK
        string session_token
        timestamp started_at
        timestamp ended_at
    }

    CONVERSATION_LOGS {
        uuid id PK
        uuid session_id FK
        string role
        text message_text
        timestamp created_at
    }

    MEMORY_FACTS {
        uuid id PK
        uuid user_id FK
        string vector_id UK
        text extracted_fact
        string category
        float confidence_score
        timestamp created_at
    }

```

---

### 6.2 Relational DDL Schema (PostgreSQL)

```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    external_user_id VARCHAR(128) UNIQUE NOT NULL,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'default',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    session_token VARCHAR(256) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE memory_facts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    vector_id VARCHAR(128) UNIQUE NOT NULL,
    extracted_fact TEXT NOT NULL,
    category VARCHAR(64) DEFAULT 'general',
    confidence_score FLOAT DEFAULT 1.0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Performance Indexes
CREATE INDEX idx_users_external_id ON users(external_user_id);
CREATE INDEX idx_facts_user_id ON memory_facts(user_id);

```

---

### 6.3 Vector Storage Schema (ChromaDB / Pinecone)

* **Collection Name:** `enterprise_memory_store`
* **Embedding Model:** `text-embedding-3-small` (1536 dimensions) or `all-MiniLM-L6-v2`
* **Distance Metric:** Cosine Distance (`1 - Cosine Similarity`)

**Vector Payload Metadata Structure:**

```json
{
  "vector_id": "vec_88776655",
  "embedding": [0.012, -0.045, 0.089, "... 1536 floats ..."],
  "metadata": {
    "user_id": "usr_987654",
    "tenant_id": "tenant_alpha",
    "fact_category": "preference",
    "timestamp": 1785866400,
    "source_session_id": "sess_12345"
  }
}

```

---

## 7. Risk Analysis Matrix

| Risk Category | Risk Description | Severity / Likelihood | Mitigation Strategy |
| --- | --- | --- | --- |
| **Technical Risk** | **Memory Poisoning:** LLM hallucinates a false fact and stores it permanently. | **High / Medium** | Implement a **Validation Gate**: A secondary LLM must score extracted facts for probability before writing to Vector DB. |
| **Security Risk** | **Cross-Tenant Data Leak:** User A retrieves memory belonging to User B. | **Critical / Low** | Enforce **Hard Database Predicates**: All vector queries *must* include `{"user_id": current_user}` in the metadata filter. |
| **Scalability Risk** | **Vector Search Degradation:** Search latency slows down as millions of facts accumulate. | **Medium / High** | Use **HNSW Indexing** in ChromaDB and run scheduled cron jobs to archive/summarize stale memories (>90 days old). |
| **Performance Risk** | **API Blocking:** Synchronous embedding generation delays user chat responses. | **High / High** | **Decouple Write Path:** Return HTTP `202 Accepted` immediately and process embedding writes asynchronously via Celery/Redis. |

---

## 8. Two-Week Implementation Plan

```text
WEEK 1: Foundation, Data Layer & Core Engine
├── Day 1: Finalize system design document, set up GitHub repo & Docker baseline.
├── Day 2: Implement PostgreSQL schema, SQLAlchemy models, and Alembic migrations.
├── Day 3: Set up ChromaDB container, build Vector Access Object (DAO), and write embedding pipelines.
├── Day 4: Build Pydantic validation schemas and Bearer Auth middleware.
├── Day 5: Develop unit tests for vector searching and tenant filtering logic.
├── Day 6: Build Memory Engine core (context retrieval, ranking, and prompt formatting).
└── Day 7: Implement background worker (Redis + LLM fact extraction pipeline).

WEEK 2: API Layer, Concurrency Testing & V1.0 Release
├── Day 8: Expose REST API routes (/memory/add, /retrieve-context, /users/{id}).
├── Day 9: Integrate LLM fallback mechanisms and retry handlers (Tenacity).
├── Day 10: Perform end-to-end integration testing and benchmark search latency.
├── Day 11: Write complete Docker Compose setup and environment documentation.
├── Day 12: Stress test API under concurrent user load (Locust / Pytest).
├── Day 13: Final bug fixes, logging polish, and architecture documentation finalization.
└── Day 14: V1.0 Code Freeze, Release Tagging, and Production Readiness.
```

---

## 9. Documentation & Assumptions

### Problem Statement

Modern generative AI applications struggle with multi-session continuity. Existing systems either pass entire conversation histories (causing token window overflow and high costs) or rely on static document RAG (which ignores user-specific state and preferences).

### Key System Requirements

1. Sub-150ms retrieval latency for memory context augmentation.
2. Strict multi-tenant isolation guaranteeing zero cross-user context leakage.
3. Fully asynchronous write path to ensure zero impact on chat response speed.
4. Compliance with GDPR "Right to be Forgotten" via complete data purging APIs.

### Architecture Assumptions

* The client application (e.g., frontend chat UI) handles user authentication and passes valid user tokens to this API.
* Third-party LLM APIs (Google Gemini / OpenAI) maintain at least 99.9% uptime.
* The initial vector storage deployment will operate on single-node SSD instances before scaling to distributed clusters.

---

## 10. Architectural Trade-offs & Key Design Decisions

During technical evaluation and production review, the following core architectural decisions and workflows define the platform's reliability:

* **Problem Framing & Core Architecture:** Moving beyond static RAG to a stateful AI memory system by decoupling relational state (PostgreSQL) from vector similarity retrieval (ChromaDB).
* **Asynchronous Write Paths:** Using a Redis task queue and Celery workers to prevent LLM fact-extraction from blocking main API response times.
* **Multi-Tenant Security & Compliance:** Enforcing hard vector metadata filters at the database index layer (`user_id`, `tenant_id`) to prevent cross-tenant data leaks and support compliance requirements.
* **Project Execution:** Structuring a clean 14-day agile sprint roadmap to transition from database schemas to load-tested production microservices.
* **Resilience & Risk Mitigation:** Implementing prompt-level temporal prioritization to resolve contradictory memories and graceful fallback logic for lazy database initialization.

---
