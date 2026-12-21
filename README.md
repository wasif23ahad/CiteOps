<div align="center">

# CiteOps

### Multi-Tenant Tier-2 Support & Security Compliance Knowledge Engine

**Deterministic, citation-locked Enterprise RAG with PostgreSQL 17 Row-Level Security, single-CTE hybrid retrieval, calibrated ONNX reranking, generation-versioned semantic caching, and automated DeepEval CI/CD quality gates.**

[![Live Demo](https://img.shields.io/badge/Live_Demo-citeops.vercel.app-10B981?style=flat-square&logo=vercel&logoColor=white)](https://citeops.vercel.app)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=next.js&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL + pgvector](https://img.shields.io/badge/PostgreSQL_17%2F18-pgvector_0.8.7-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Redis 8](https://img.shields.io/badge/Redis_8-Upstash_Free-DC382D?style=flat-square&logo=redis&logoColor=white)](https://redis.io/)
[![DeepEval](https://img.shields.io/badge/Evals-DeepEval_%2B_Pytest-7C3AED?style=flat-square)](https://docs.confident-ai.com/)
[![Langfuse OTel](https://img.shields.io/badge/Observability-Langfuse_OTel-0EA5E9?style=flat-square)](https://langfuse.com/)

**Live Production Deployment (`$0/month`):** [**https://citeops.vercel.app**](https://citeops.vercel.app) *(Vercel Services + Neon Free Postgres + Upstash Redis Free + Google AI Studio Free)*

[Architecture](#system-architecture) • [Engineering Deep Dive](#core-engineering-pillars) • [Benchmarks & Evals](#evaluation-framework--verified-benchmarks) • [Workbench UI](#evidence-workbench-frontend-appsweb) • [API Reference](#rest-api-reference) • [Quick Start](#getting-started) • [ADRs](#architecture-decision-records-adrs)

</div>

---

## Executive Summary

Most RAG demos look convincing on toy data and fail immediately in enterprise B2B support and compliance workflows:

- **Dense-only vector search misses exact identifiers** such as SDK error codes (`ERR_SIG_4092`), version strings (`v2.4.1`), and contract clauses (`Section 4.2`).
- **Standard LLM wrappers fabricate citations and metadata**, blending parametric memory with retrieved text without a reliable abstention mechanism when documentation is missing.
- **Application-layer `WHERE tenant_id = ?` filters are brittle**, exposing B2B platforms to catastrophic cross-tenant data leakage from a single missed predicate.
- **Repeat RFP and incident queries burn latency and LLM tokens**, while naive TTL caches serve stale answers after policy updates.
- **Prompt, chunker, or retrieval edits regress quality silently** without automated evaluation gates in CI/CD.

**CiteOps** solves all five failure modes as a cohesive, full-stack production system engineered around **Hexagonal Architecture (Ports & Adapters)**, **database-enforced tenant isolation**, **deterministic post-generation citation verification**, and **eval-driven CI/CD** — while remaining disciplined enough to run end-to-end on **`$0/month` free-tier cloud infrastructure** (`<= 400 MB` steady-state API RSS) or completely offline via local Ollama + FastEmbed.

### Verified Engineering Outcomes at a Glance

| Production Challenge | CiteOps Architectural Mechanism | Target SLO | Verified Result |
| :--- | :--- | :--- | :--- |
| **Zero Cross-Tenant Leakage** | Forced PostgreSQL 17 RLS (`NOSUPERUSER NOBYPASSRLS` role) + tenant- & version-scoped Redis keys | `0.0%` leakage | **`0.0%` (`0/50` golden probes + RLS integration suite)** |
| **Exact-Code + Semantic Recall** | Single-CTE `pgvector 0.8` iterative HNSW + dual-dictionary `tsvector` (`simple` + `english`) RRF + ONNX reranker with exact-code floor | Context Recall@5 `>= 0.85` | **`0.9750` across all 50 golden queries (`1.000` on 12-Q smoke suite)** |
| **Verifiable Grounding & Citations** | Strict Pydantic JSON schema (`temperature=0.0`) + deterministic `CitationVerifierAndHydrator` hydrating metadata exclusively from Postgres | Faithfulness `>= 0.90`, Citation Validity `100%` | **`1.000` Faithfulness, `1.000` Answer Relevancy, `100.0%` Citation Validity** *(smoke suite)* |
| **Zero-Hallucination Abstention** | Dual-gate abstention: Gate-1 pre-LLM reranker threshold (`0.35`, 0 LLM calls) + Gate-2 LLM & verifier fail-safe downgrade | Abstention Accuracy `100%` | **`100.0%` abstention on out-of-scope & cross-tenant probes** |
| **Sub-50 ms Repeat Query Latency** | Generation-versioned L1 exact SHA-256 + L2 vectorized NumPy semantic cache (`> 0.95` cosine) with `O(1)` `INCR` invalidation | Warm cache p95 `< 50 ms` | **`1.0 ms` p50 / `2.0 ms` p95 local; `5.0 ms` p50 / `5.4 ms` p95 live on Vercel + Upstash** |
| **Zero-Cost Idempotent Syncs** | SHA-256 `content_hash` fast-path lookup before parsing or embedding | `$0` re-embedding on unchanged docs | **`status: "skipped_unchanged"` (`6–10 ms` live on Vercel, `0` embedding calls)** |
| **Automated Regression Prevention** | Two-tier GitHub Actions CI: 51 unit/RLS/serverless tests + 50-Q deterministic Recall@5 + 12-Q PR / 50-Q nightly DeepEval gates | Automated PR block on SLO breach | **Enforced via `.github/workflows/ci.yml` & `eval_full.yml`** |

---

## Table of Contents

1. [Business Context & Target Workflows](#business-context--target-workflows)
2. [System Architecture](#system-architecture)
3. [Core Engineering Pillars](#core-engineering-pillars)
4. [Evidence Workbench Frontend (`apps/web`)](#evidence-workbench-frontend-appsweb)
5. [Technology Stack](#technology-stack)
6. [Database Schema & Multi-Tenant Security Model](#database-schema--multi-tenant-security-model)
7. [REST API Reference](#rest-api-reference)
8. [Evaluation Framework & Verified Benchmarks](#evaluation-framework--verified-benchmarks)
9. [Architecture Decision Records (ADRs)](#architecture-decision-records-adrs)
10. [Repository Structure](#repository-structure)
11. [Getting Started](#getting-started)
12. [Testing, Linting & Benchmarking](#testing-linting--benchmarking)
13. [Environment Configuration Reference](#environment-configuration-reference)
14. [Free-Tier Cloud Topology & Memory Budget](#free-tier-cloud-topology--memory-budget)
15. [Design Specifications](#design-specifications)

---

## Business Context & Target Workflows

CiteOps is modeled on a high-stakes B2B developer platform (**CloudPulse Infrastructure**, 150+ enterprise tenants) where Solutions Architects and Tier-2 Support Engineers resolve two mission-critical workflows across versioned technical and legal corpora:

1. **Enterprise Security & RFP Questionnaires (Pre-Sales & Compliance)**
   - *Example:* *"Under Section 4.2 of the Enterprise SLA, is AES-256 encryption enforced at rest, what is the Sev-1 RTO, and is a HIPAA BAA included by default?"*
   - *Requirement:* Every factual and conditional legal boundary (for example, that a HIPAA BAA is **not** included by default and requires an enterprise addendum) must be backed by verbatim, page-numbered citations — and unsupported questions (e.g., FedRAMP High authorization) must explicitly return `insufficient_evidence`.
2. **Tier-2 Production Incident Escalations (Post-Sales Engineering)**
   - *Example:* *"Why does webhook signature verification fail with `ERR_SIG_4092` on SDK `v2.4.1`, and what is the rollback procedure?"*
   - *Requirement:* Exact error-code and version lookup across API docs and runbooks in seconds, with zero leakage across tenant enclaves (`acme-corp` vs. `globex-io` sovereign contracts).
3. **AI Platform Operations & Unit Economics**
   - *Requirement:* Idempotent corpus syncing (`$0` re-embedding on unchanged uploads), instant cache invalidation upon policy updates, per-stage OpenTelemetry tracing in Langfuse, and automated CI regression gates before every merge.

---

## System Architecture

### 1. Full-Stack Container Topology

```mermaid
flowchart TB
    Browser["Web Browser — Obsidian / Vellum UI"] -->|"Same-Origin /api/citeops/v1/*"| Web["apps/web — Next.js 16 + React 19 + Hardened BFF Proxy"]
    Web -->|"JSON / Multipart + X-Internal-API-Key"| API["apps/api — FastAPI + Python 3.12 + Uvicorn"]

    subgraph DataPlane["Data & State Plane"]
        PG["PostgreSQL 17 + pgvector 0.8.6 — Forced RLS, HNSW, Dual tsvector, Audit Logs"]
        Redis["Redis 8 / Upstash — L1/L2 Versioned Cache, Lua Limiter, Corpus Versions"]
    end

    subgraph AIAndTelemetry["AI Inference & Observability Plane"]
        Gemini["Google Gemini API — gemini-3.8-flash, 3.5-flash-lite, gemini-embedding-001"]
        Failover["Failover & Privacy — Groq openai/gpt-oss-120b or Local Ollama qwen3:8b"]
        ONNX["In-Process ONNX Reranker — MiniLM-L-6-v2 or BGE-Reranker-Base"]
        Langfuse["Langfuse v3/v4 Cloud — Filtered OpenTelemetry Traces & Spans"]
    end

    API -->|"psycopg3 Async Pool — citeops_app NOBYPASSRLS"| PG
    API -->|"Async Redis Pipeline + Lua — Fail-Open"| Redis
    API -->|"Structured JSON + Asymmetric Embeddings"| Gemini
    API -.->|"Circuit-Breaker Failover / Privacy Mode"| Failover
    API -->|"asyncio.to_thread + Semaphore 2"| ONNX
    API -->|"Async OTel Batch Export"| Langfuse
```

### 2. Backend Hexagonal Architecture (`apps/api`)

Inside `apps/api`, all dependencies point strictly **inward** toward immutable domain models (`app/domain/models.py`) and 8 `@runtime_checkable` Python `Protocol` ports (`app/domain/ports.py`). Vendor SDKs (`google-genai`, `fastembed`, `pymupdf4llm`, `psycopg`, `redis`, `langfuse`) are isolated inside interchangeable adapters under `app/adapters/`.

```mermaid
flowchart LR
    subgraph Transport["API & Middleware — app/api/v1 & main.py"]
        Routes["REST Routers: /query, /ingest, /documents, /metrics/summary, /health"]
        MW["Middleware: X-Request-ID, Constant-Time API Key, Security Headers"]
    end

    subgraph Services["Application Orchestrators (app/services)"]
        QuerySvc["QueryOrchestrator"]
        IngestSvc["IngestionOrchestrator"]
        DocSvc["DocumentLifecycleService"]
        VerifySvc["CitationVerifierAndHydrator"]
        Chunker["StructureAwareChunker"]
    end

    subgraph Ports["Domain Ports (app/domain/ports.py)"]
        P1["DocumentParserPort"]
        P2["EmbeddingPort"]
        P3["DocumentRepoPort"]
        P4["HybridRetrieverPort"]
        P5["RerankerPort"]
        P6["SemanticCachePort"]
        P7["GroundedLLMPort"]
        P8["AuditRepoPort"]
    end

    subgraph Adapters["Infrastructure Adapters (app/adapters)"]
        A1["PyMuPDFDocumentParser"]
        A2["GeminiEmbeddingAdapter / FastEmbedEmbeddingAdapter"]
        A3["PostgresDocumentRepository"]
        A4["PostgresHybridRetriever"]
        A5["FastEmbedReranker"]
        A6["RedisSemanticCache + CorpusVersionStore"]
        A7["ResilientLLMRouter"]
        A8["PostgresAuditRepository"]
    end

    MW --> Routes
    Routes --> QuerySvc
    Routes --> IngestSvc
    Routes --> DocSvc
    IngestSvc --> Chunker
    QuerySvc --> VerifySvc

    IngestSvc --> P1 & P2 & P3 & P6
    DocSvc --> P3 & P6
    QuerySvc --> P2 & P4 & P5 & P6 & P7 & P8

    P1 -.-> A1
    P2 -.-> A2
    P3 -.-> A3
    P4 -.-> A4
    P5 -.-> A5
    P6 -.-> A6
    P7 -.-> A7
    P8 -.-> A8
```

### 3. End-to-End Citation-Locked Query Pipeline (`POST /v1/query`)

Every query executes an 11-stage deterministic pipeline with strict latency short-circuiting and dual abstention gates:

```mermaid
flowchart TD
    Req["POST /v1/query — tenant_id, query, doc_types, top_k"] --> RL1["1. Per-Tenant Lua Rate Limit — 20 req/min"]
    RL1 --> L1{"2. L1 Exact Normalized Cache — tenant + version + filter + sha256"}
    L1 -->|"HIT: 1-5 ms, 0 embeds, 0 LLM"| ReturnHit["Return Verified Cached Response + Record Audit"]
    L1 -->|"MISS"| Embed["3. Asymmetric Query Embedding — gemini-embedding-001 768d L2-norm"]
    Embed --> L2{"4. L2 Tenant Semantic Cache — NumPy cosine > 0.95"}
    L2 -->|"HIT: Paraphrase Match"| Promote["Backfill L1 Exact Key -> Return Cached Response"]
    L2 -->|"MISS"| RRF["5. Single-CTE Hybrid RRF under Forced RLS — Top-50 HNSW + Top-50 tsvector -> Top-25"]
    RRF --> Rerank["6. Calibrated ONNX Cross-Encoder — Sigmoid + Exact-Code Floor 0.78 -> Top-K"]
    Rerank --> Gate1{"7. Gate 1 Pre-LLM Confidence — max rerank_score >= 0.35?"}
    Gate1 -->|"NO: Low/No Evidence"| Abstain1["Return insufficient_evidence, 0 citations — 0 LLM calls, L1 cached 1h"]
    Gate1 -->|"YES"| RL2["8. Global LLM-Miss Budget — 12 req/min, bypassed on cache hits"]
    RL2 --> LLM["9. ResilientLLMRouter — gemini-3.8-flash -> 3.5-flash-lite -> Groq or Ollama"]
    LLM --> Gate2{"10. Gate 2 CitationVerifier — answered + bounds 1..k + >= 1 citation?"}
    Gate2 -->|"Abstained or Violation"| Abstain2["Return insufficient_evidence, 0 citations — Fail-safe downgrade"]
    Gate2 -->|"Verified"| Hydrate["11. Hydrate Metadata from Postgres + Verbatim Excerpt -> Write L1/L2 Cache & Audit"]
```

---

## Core Engineering Pillars

### 1. Defense-in-Depth Multi-Tenancy (Fail-Closed 5-Layer Isolation)

Cross-tenant isolation does not rely on developer discipline alone — if any tenant context is missing, database reads fail closed to **zero rows**:

| Layer | Enforcement Mechanism | Failure Behavior |
| :--- | :--- | :--- |
| **1. Next.js BFF Boundary** | `apps/web/src/app/api/citeops/[...path]/route.ts` enforces a strict HTTP method + route allowlist, UUID path regex validation, payload ceilings (`128 KB` JSON / `26 MB` ingest), `redirect: "error"`, and server-side `X-Internal-API-Key` injection. | Disallowed route → `404`; oversized body → `413`; missing key → `401` (constant-time `hmac.compare_digest`) |
| **2. API Schema Validation** | Strict regex `^[a-z0-9][a-z0-9_-]{1,62}$` enforced across all Pydantic request schemas, FastAPI form/query parameters, and `validate_tenant_id()`. | Malformed or SQL-injection slug → `422 Unprocessable Entity` before DB checkout |
| **3. Least-Privilege DB Role** | Runtime pool connects exclusively as `citeops_app` (`LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`). Admin migrations run separately under `DATABASE_ADMIN_URL`. | Application code physically cannot bypass RLS |
| **4. Forced PostgreSQL RLS** | `ENABLE ROW LEVEL SECURITY` + `FORCE ROW LEVEL SECURITY` on `documents`, `document_chunks`, and `query_audit_logs`, bound via transaction-local `SELECT set_config('app.current_tenant_id', %s, true)` inside `tenant_transaction()`. | Unset session variable evaluates `NULLIF(..., '')` → `0 rows` visible; cross-tenant writes rejected |
| **5. Namespaced Redis Cache** | Every exact and semantic cache key embeds `{tenant_id}:v{corpus_version}:{doc_types_fingerprint}`. No shared cross-tenant vector pool exists. | Structurally impossible to serve another tenant's cached answer |

### 2. Idempotent Out-of-Transaction Ingestion & Structure-Aware Chunking

Holding database transactions open during PDF parsing or external embedding API calls exhausts connection pools under load. `IngestionOrchestrator` (`apps/api/app/services/ingestion.py`) enforces strict phase separation:

1. **Bounded Upload & Path Sanitization:** Streams at most `25 MB + 1 byte` (`413` on overflow), strips directory traversal segments from filenames, and validates PDF magic headers (`%PDF-`) against spoofed/corrupted files.
2. **SHA-256 Fast-Path Deduplication (`$0` Cost):** Computes `SHA-256` of raw file bytes and checks `UNIQUE(tenant_id, content_hash)` under RLS. Identical re-uploads return `200 OK` with `status: "skipped_unchanged"` and **`0` embedding API calls**.
3. **Page-Preserving Parsing (`PyMuPDFDocumentParser`):**
   - PDFs: `pymupdf4llm.to_markdown(..., page_chunks=True)` preserves 1-based page numbers, Markdown headings, and tabular structure.
   - Markdown / Text: Supports explicit `<!-- page: N -->` markers and form-feed (`\f`) splits.
4. **Structure-Aware Chunking (`StructureAwareChunker`):**
   - Splits hierarchically along `H1 -> H2 -> H3` heading stacks (`450`-token target, `600`-token hard ceiling, `65`-token prose overlap).
   - Keeps **Markdown tables and fenced code blocks atomic**; when an oversized table exceeds `600` tokens, splits cleanly by row while repeating the Markdown table header in every chunk; oversized code fences preserve opening/closing delimiters.
   - Persists dual representations per chunk: verbatim `content` (shown in the Source Inspector) and enriched `contextual_content`:
     ```text
     [Document: Enterprise SLA Contract | Version: v3.2 | Section: Section 4.2 > Encryption & Failover | Page: 3]
     <verbatim source passage>
     ```
5. **Matryoshka 768-Dim L2-Normalized Embeddings:** Calls `gemini-embedding-001` with `output_dimensionality=768`, mandatory client-side L2 normalization, `tenacity` exponential jitter backoff, and asymmetric `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY` task types (halving HNSW memory vs. 1536d).
6. **Single Short ACID Transaction + `O(1)` Cache Bust:** Commits the document (optionally superseding prior active versions of the same `(doc_title, doc_type)`) and bulk chunks inside one RLS transaction, then atomically increments `tenant:version:{tenant_id}` in Redis.

### 3. Single-CTE Hybrid Search & Calibrated ONNX Reranking

- **Single-Query PostgreSQL 17 Hybrid RRF (`apps/api/app/adapters/retriever_postgres.py`):**
  - Eliminates dual-database sync drift and extra network round-trips by executing both dense and lexical search plus Reciprocal Rank Fusion (`k = 60`) in **one parameterized SQL CTE**:
    - **Dense branch:** `pgvector >= 0.8.0` HNSW cosine search (`m=16, ef_construction=64`) with transaction-local `SET LOCAL hnsw.iterative_scan = relaxed_order`, `hnsw.ef_search = 64`, and `hnsw.max_scan_tuples = 20000` — preventing filtered multi-tenant HNSW recall collapse when small tenants represent a tiny fraction of the global index.
    - **Lexical branch:** Generated `STORED` dual-dictionary `search_tsv` column combining `'simple'` (weight `A`, no stemming — preserves `ERR_SIG_4092`, `v2.4.1`, `AES-256`) and `'english'` (weight `B`, stemmed natural language). `build_lexical_or_query()` strips stopwords, prioritizes alphanumeric/punctuated identifiers, and joins up to 16 terms with `OR` for `websearch_to_tsquery` + `ts_rank_cd(..., 32)`.
    - **RRF fusion:** `FULL OUTER JOIN` computes `1/(60 + dense_rank) + 1/(60 + lexical_rank)` and returns top `25` candidates (`RERANK_CANDIDATE_COUNT`).
- **Calibrated ONNX Cross-Encoder (`apps/api/app/adapters/reranker_fastembed.py`):**
  - Dual memory profiles: `RERANKER_PROFILE=light` (`Xenova/ms-marco-MiniLM-L-6-v2`, ~80 MB weights, safe on 512 MB free cloud hosts) or `base` (`BAAI/bge-reranker-base`, ~1.04 GB weights, ideal for local Docker / 16 GB hosts).
  - Runs CPU-bound ONNX inference inside `asyncio.to_thread` gated by a shared `asyncio.Semaphore(2)` so FastAPI's event loop remains non-blocking for cache hits and health checks.
  - Applies numerically stable sigmoid calibration `1 / (1 + exp(-logit))` to map unbounded cross-encoder logits into `(0, 1)`.
  - Applies an **exact-code grounding floor (`0.78`)** whenever a candidate verbatim matches uppercase technical identifiers extracted via `\b[A-Z]{2,}[_-][A-Z0-9_-]*\d+[A-Z0-9_-]*\b` (preventing small cross-encoders from penalizing rare subword-fragmented error codes like `ERR_GLOBEX_9901` or `RB-WH-204`).

### 4. Deterministic Citation Verification & Dual-Gate Abstention

Rather than asking the LLM to output `document_id`, `doc_title`, or `page_number` (which invites metadata fabrication), CiteOps cleanly separates **LLM synthesis** from **authoritative metadata hydration**:

- **Gate 1 (Pre-LLM Retrieval Confidence):** If retrieval returns zero chunks or `max(rerank_score) < MIN_RERANK_SCORE` (`0.35`), the orchestrator returns `status: "insufficient_evidence"`, `citations: []`, `llm_ms: 0`, and `model: "none (gate_1_abstain)"` — zero LLM tokens spent, cached in L1 for 1 hour.
- **Strict LLM Output Contract (`GroundedLLMOutputSchema`):** The LLM receives numbered passages `[1]..[k]` (without raw DB UUIDs or page numbers) at `temperature=0.0` with function calling disabled and returns only `{status, answer, missing_evidence_reason, used_passages: [{passage_index, supporting_quote}]}`.
- **Gate 2 (`CitationVerifierAndHydrator`):**
  1. Parses every inline `[n]` marker in `answer` and rejects any out-of-bounds reference (`n < 1` or `n > len(passages)`).
  2. Requires at least one verified inline citation whenever `status == "answered"`; otherwise performs a **fail-safe downgrade** to `insufficient_evidence` (`downgraded=True`, logged to Langfuse & structlog).
  3. Extracts a strictly verbatim excerpt (`<= 340` chars) directly from PostgreSQL `chunk.content` (exact normalized match → highest token-overlap sentence window `>= 0.35` → leading verbatim chunk fallback).
  4. Hydrates `document_id`, `doc_title`, `doc_type`, `version`, `page_number`, `section_path`, and `rerank_score` exclusively from PostgreSQL rows — making fabricated page numbers or document IDs structurally impossible.

### 5. Generation-Versioned Two-Tier Semantic Cache & Atomic Lua Rate Limiter

- **Portable Two-Tier Redis Cache (`apps/api/app/adapters/cache_redis.py`):**
  - Works identically on local **Redis 8** and **Upstash Redis Free** (requires no RediSearch module).
  - **Instant `O(1)` Invalidation:** Every `/v1/ingest` (when indexed) and `DELETE /v1/documents/{id}` executes an atomic `SET NX 1` + `INCR` on `tenant:version:{tenant_id}`, instantly invalidating all stale L1 and L2 entries for that tenant without blocking `SCAN`/`KEYS` calls while leaving all other tenants' caches warm.
  - **L1 Exact Normalized Cache:** Canonicalizes whitespace, case, and trailing punctuation, hashes with SHA-256, and stores zlib-compressed JSON (`24h` TTL). Resolves in **`1–5 ms`** with zero embedding, Postgres, or LLM calls.
  - **L2 Tenant-Bounded Semantic Cache:** Stores up to `500` LRU-capped binary-packed `(float32[768] + zlib JSON)` entries per `(tenant, corpus_version, doc_types_fingerprint)` and evaluates cosine similarity (`> 0.95`) via a single vectorized NumPy BLAS matrix-vector product (`matrix @ query_vec`, `< 1 ms`). Paraphrase hits automatically **backfill the L1 exact key** so subsequent repeats skip query embedding altogether.
  - **Fail-Open Availability:** All Redis operations enforce strict timeouts (`0.4s`) and degrade cleanly to live PostgreSQL retrieval if Redis is offline.
- **Atomic Sliding-Window Rate Limiter (`apps/api/app/core/rate_limit.py`):**
  - Executes a server-side Redis Lua ZSET script (`ZREMRANGEBYSCORE` + `ZCARD` + `ZADD` + `PEXPIRE`) enforcing:
    1. Per-tenant admission (`20 req/min` on `rl:tenant:{tenant_id}`)
    2. Global LLM-miss budget (`12 req/min` on `rl:llm:global`), checked **only after cache lookup and Gate-1** so L1/L2 cache hits stay fast and unthrottled during upstream quota spikes.
  - Falls back to a bounded in-memory deque limiter (`_MAX_FALLBACK_BUCKETS = 1024`) when Redis is unreachable and returns standard `HTTP 429` with `Retry-After`, `X-RateLimit-Limit`, and `X-RateLimit-Remaining` headers.

### 6. Circuit-Breaker LLM Failover & Zero-Egress Privacy Mode

`ResilientLLMRouter` (`apps/api/app/adapters/llm_router.py`) disables the Google GenAI SDK's hidden multi-minute retry loops (`attempts=1`, bounded `8s` timeout) and manages an explicit per-model **300-second circuit breaker**:

1. **Primary:** `gemini-3.8-flash` (`temperature=0.0`, `thinking_level=low`) — native Pydantic structured JSON output.
2. **Failover 1:** `gemini-3.5-flash-lite` — fast-switched on `429`/`5xx`/timeout with higher free-tier RPM/RPD.
3. **Failover 2 (Optional):** Groq `llama-3.3-70b-versatile` — automatically trims context to `top_k <= 3` to stay inside Groq's free `8k–12k` TPM ceiling.
4. **Local Zero-Egress Privacy Mode:** Setting `LLM_PROVIDER=ollama` (`qwen3:8b`, JSON-schema `format`) and `EMBEDDING_PROVIDER=fastembed` (`nomic-ai/nomic-embed-text-v1.5`, 768d) runs the entire stack locally with zero external data egress.
5. **Explicit Degradation:** If all providers fail, returns `HTTP 503` with `Retry-After: 10` — never fabricates an ungrounded fallback.

### 7. OpenTelemetry / Langfuse v3+ Tracing & SQL Operational Analytics

- **Filtered Langfuse OTel Spans (`apps/api/app/core/telemetry.py`):** Opens a root `citeops.query` trace with nested spans (`rate_limit.tenant`, `cache.l1_exact_lookup`, `embeddings.embed_query`, `cache.l2_semantic_lookup`, `retrieval.postgres_hybrid_rrf`, `rerank.onnx_cross_encoder`, `rate_limit.global_llm`, `llm.grounded_generate`, `citation.verify_and_hydrate`, `cache.write_and_audit`). Uses `should_export_span=is_langfuse_span` to drop noisy ASGI spans and preserve Langfuse Cloud Hobby's 50,000 monthly tracing units, with safe `ExitStack` propagation preventing generator double-yield bugs on HTTP 429/503 exceptions.
- **Tenant-Scoped Operational Metrics (`GET /v1/metrics/summary`):** Computes total queries, L1/L2 cache hit rates, abstention rate, and exact `PERCENTILE_CONT(0.50)` / `PERCENTILE_CONT(0.95)` latencies directly from RLS-isolated `query_audit_logs` in PostgreSQL — avoiding any runtime dependency on Langfuse's read API.

---

## Evidence Workbench Frontend (`apps/web`)

Built with **Next.js 16 (App Router) + React 19 + TypeScript + Tailwind CSS v4 + TanStack Query v5** in a custom **Obsidian (dark) / Vellum (light)** dual-surface ledger design (`Instrument Sans` + `JetBrains Mono`):

1. **Split Evidence Workspace (`/`):**
   - **Isolated Tenant Vault Switcher** (`acme-corp` Enterprise, `globex-io` Sovereign) persisted in context, paired with live backend health & reranker profile indicators.
   - **Category Scope Pills** (`All docs`, `API Docs`, `Security Policy`, `SLA Contract`, `Runbook`) and tenant-aware **Scenario Chips** (auto-resetting narrow filters when switching scenarios) covering `ERR_SIG_4092`, `Section 4.2 + HIPAA BAA`, FedRAMP High abstention, and cross-tenant `ERR_GLOBEX_9901` isolation.
   - **Safe Citation Tokenization:** Splits answer prose on `[\d+]` into interactive `<CitationBadge>` buttons (zero `dangerouslySetInnerHTML`) linked to a **Docked Evidence Inspector Rail** on desktop (`xl+`) and slide-over **`SourceDrawer`** on mobile/tablet showing verbatim excerpts, page numbers, section breadcrumbs, calibrated reranker confidence bars, and one-click audit citation copy.
   - **Safe Abstention Attestations:** Amber verification panels clearly explain `missing_evidence_reason` and offer a one-click *"Search all categories"* recovery button when a narrow filter excluded matching tenant docs.
   - **Per-Answer Telemetry Footer:** Displays cache tier (`L1 cache hit` / `L2 semantic hit` / `Live retrieval`), proportional retrieval/rerank/LLM stage waterfall bar, top rerank score, actual failover model used, and copyable `trace_id`.
2. **Knowledge Base Manager (`/documents`):**
   - Hairline corpus ledger (active documents, indexed chunks, tracked pages, SHA-256 deduplication status).
   - Drag-and-drop **Ingest Document Modal** (`.pdf`, `.md`, `.markdown`, `.txt`) displaying `indexed` chunk counts vs. `skipped_unchanged` (`$0` embedding cost).
   - Tenant inventory table with category filters, copyable SHA-256 digests, embedding model/dimension audit columns, and confirm-protected deletion that triggers instant Redis cache invalidation and TanStack Query cache refresh.
3. **Observability & Unit Economics Dashboard (`/metrics`):**
   - Proportional L1 exact / L2 semantic / cold RAG cache distribution bar quantifying LLM calls avoided.
   - Safe abstention rate & forced-RLS status indicator.
   - Horizontal latency percentile bar chart (`Cache hit p95` vs. `< 50 ms` SLO, overall p50/p95, and full cold RAG p95) alongside a live runtime specification ledger.

---

## Technology Stack

| Layer | Technologies & Libraries |
| :--- | :--- |
| **Backend API (`apps/api`)** | Python `3.12`, FastAPI `0.115+`, Uvicorn, Pydantic `v2`, `pydantic-settings`, `uv`, `httpx`, `tenacity`, `structlog` |
| **Database & Hybrid Search** | PostgreSQL `17`, `pgvector 0.8.6` (HNSW + `iterative_scan`), `psycopg[binary,pool]` (async pool), native dual-dictionary `tsvector` + GIN, Forced RLS |
| **Parsing, Embeddings & Reranking** | `pymupdf4llm`, `google-genai` (`gemini-embedding-001` 768d), `fastembed` ONNX (`Xenova/ms-marco-MiniLM-L-6-v2` / `BAAI/bge-reranker-base` / `nomic-embed-text-v1.5`), `numpy` |
| **LLM Routing & Grounding** | `gemini-3.8-flash` (primary, `thinking_level=low`), `gemini-3.5-flash-lite` (failover), Groq `llama-3.3-70b-versatile` (optional failover), Ollama `qwen3:8b` (offline privacy mode) |
| **Caching & Rate Limiting** | Redis `8` / Upstash Redis (`redis.asyncio`), generation-versioned L1/L2 NumPy semantic cache, atomic Redis Lua ZSET sliding-window limiter |
| **Observability** | Langfuse `v3/v4` OpenTelemetry (`is_langfuse_span`), `structlog` JSON logs, PostgreSQL `query_audit_logs` |
| **Frontend (`apps/web`)** | Next.js `16` (App Router + BFF Route Handlers), React `19`, TypeScript `5.7`, Tailwind CSS `v4`, TanStack Query `v5`, Lucide Icons |
| **Evaluation & Quality Gates** | DeepEval (`GeminiModel` judge), `pytest`, `pytest-asyncio`, `ruff`, `mypy`, ESLint, `tsc`, GitHub Actions CI/CD, Docker Compose |

---

## Database Schema & Multi-Tenant Security Model

Defined idempotently in [`apps/api/app/db/migrations/001_init.sql`](./apps/api/app/db/migrations/001_init.sql) and applied via `citeops-migrate`:

```mermaid
erDiagram
    tenants ||--o{ documents : owns
    tenants ||--o{ query_audit_logs : logs
    documents ||--o{ document_chunks : contains

    tenants {
        TEXT id PK "CHECK slug regex"
        TEXT name
        TIMESTAMPTZ created_at
    }

    documents {
        UUID id PK
        TEXT tenant_id FK "RLS enforced"
        TEXT doc_title
        TEXT doc_type "api_docs | security_policy | sla_contract | runbook"
        TEXT version
        TEXT source_filename
        CHAR_64 content_hash "UNIQUE(tenant_id, content_hash)"
        TEXT embedding_model
        INT embedding_dim "DEFAULT 768"
        INT page_count
        INT chunk_count
        BOOLEAN is_active
        TIMESTAMPTZ created_at
    }

    document_chunks {
        UUID id PK
        TEXT tenant_id FK "RLS enforced"
        UUID document_id FK "ON DELETE CASCADE"
        TEXT doc_type
        INT chunk_index "UNIQUE(document_id, chunk_index)"
        INT page_number
        TEXT section_path
        TEXT content "Verbatim source text"
        TEXT contextual_content "Breadcrumb-enriched text"
        INT token_count
        VECTOR_768 embedding "HNSW cosine (m=16, ef_construction=64)"
        TSVECTOR search_tsv "GENERATED simple(A) || english(B) + GIN"
    }

    query_audit_logs {
        UUID id PK
        TEXT tenant_id FK "RLS enforced"
        TEXT trace_id
        TEXT status "answered | insufficient_evidence | error"
        BOOLEAN cache_hit
        TEXT cache_tier "exact | semantic | miss"
        TEXT model
        TEXT reranker_model
        REAL top_rerank_score
        INT latency_ms
        INT retrieval_ms
        INT rerank_ms
        INT llm_ms
        TIMESTAMPTZ created_at
    }
```

---

## REST API Reference

All non-public endpoints require `X-Internal-API-Key` when `CITEOPS_INTERNAL_API_KEY` is set (automatically injected by the Next.js BFF proxy). Interactive OpenAPI docs are available at `http://localhost:8000/docs`.

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/v1/health` | Public | Verifies PostgreSQL, `pgvector` extension, and Redis (`200 ok/degraded`, `503 unhealthy`) + active runtime models |
| `POST` | `/v1/ingest` | Internal Key | Multipart upload (`file`, `tenant_id`, `doc_type`, `version`, `doc_title?`, `replace_existing?`). SHA-256 deduplicated & version-invalidated |
| `GET` | `/v1/documents` | Internal Key | Lists active RLS-scoped documents for `tenant_id` (optional `doc_type` filter) |
| `DELETE` | `/v1/documents/{document_id}` | Internal Key | Cascade-deletes document & chunks under RLS (`404` on cross-tenant UUID) and bumps `corpus_version` |
| `POST` | `/v1/query` | Internal Key | Citation-locked hybrid RAG query with L1/L2 semantic cache, ONNX reranking, dual abstention gates, and full stage telemetry |
| `GET` | `/v1/metrics/summary` | Internal Key | Returns RLS-scoped total queries, L1/L2 cache hit rates, abstention rate, and SQL `PERCENTILE_CONT` p50/p95 latencies |

<details>
<summary><strong>Example Request & Response Contracts (<code>POST /v1/query</code> &amp; <code>POST /v1/ingest</code>)</strong></summary>

#### `POST /v1/query` Request
```json
{
  "tenant_id": "acme-corp",
  "query": "Why does webhook signature verification fail with ERR_SIG_4092 on SDK v2.4.1?",
  "doc_types": ["api_docs", "runbook"],
  "top_k": 5
}
```

#### `POST /v1/query` Response (Verified Grounded Answer)
```json
{
  "status": "answered",
  "answer": "Webhook signature verification fails with ERR_SIG_4092 on SDK v2.4.1 when JSON parsing middleware mutates whitespace or key ordering before HMAC-SHA256 verification [1]. Pass the unparsed raw byte buffer to verifySignature() or roll back following runbook procedure RB-WH-204 [1][2].",
  "missing_evidence_reason": null,
  "citations": [
    {
      "citation_index": 1,
      "document_id": "8e13f891-67e5-41ef-a29f-00b26137a104",
      "doc_title": "Webhook Integration & Error Reference",
      "doc_type": "api_docs",
      "version": "v2.4.1",
      "page_number": 2,
      "section_path": "Webhook Error Codes > ERR_SIG_4092",
      "rerank_score": 0.9412,
      "excerpt": "ERR_SIG_4092 (Signature Digest Mismatch): Triggered in SDK v2.4.1 when upstream HTTP middleware parses JSON before HMAC-SHA256 validation..."
    }
  ],
  "telemetry": {
    "cache_hit": false,
    "cache_tier": "miss",
    "latency_ms": 2190,
    "retrieval_ms": 414,
    "rerank_ms": 192,
    "llm_ms": 1580,
    "model": "gemini-3.8-flash",
    "reranker_model": "Xenova/ms-marco-MiniLM-L-6-v2",
    "top_rerank_score": 0.9412,
    "trace_id": "tr_91a8b20cf4e31201"
  }
}
```

#### `POST /v1/ingest` Response (Idempotent Re-Upload)
```json
{
  "status": "skipped_unchanged",
  "document_id": "8e13f891-67e5-41ef-a29f-00b26137a104",
  "tenant_id": "acme-corp",
  "doc_title": "Webhook Integration & Error Reference",
  "doc_type": "api_docs",
  "version": "v2.4.1",
  "content_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "page_count": 4,
  "chunk_count": 0,
  "corpus_version": 4,
  "latency_ms": 11
}
```

</details>

---

## Evaluation Framework & Verified Benchmarks

CiteOps treats RAG quality as a versioned engineering contract backed by a **50-question golden evaluation benchmark** ([`evals/datasets/golden_50.jsonl`](./evals/datasets/golden_50.jsonl)) spanning both tenants (`acme-corp`: 44 cases, `globex-io`: 6 cases):

| Evaluation Slice | Count | Expected Outcome | What It Tests |
| :--- | :---: | :--- | :--- |
| `exact_code` | `15` | `answered` | Exact alphanumeric error codes (`ERR_SIG_4092`, `ERR_GLOBEX_9901`), SDK versions (`v2.4.1`), CLI commands |
| `compliance_sla` | `15` | `answered` | Section 4.2 AES-256 encryption, Sev-1 RTO/RPO, nuanced conditional clauses (e.g., HIPAA BAA requires enterprise addendum) |
| `multi_hop` | `10` | `answered` | Cross-section & multi-document synthesis (e.g., SLA breach credits + rollback runbook procedures) |
| `abstention` | `6` | `insufficient_evidence` | Out-of-scope queries (e.g., FedRAMP High, unstated discounts, unsupported protocols) |
| `cross_tenant` | `4` | `insufficient_evidence` | Adversarial probes querying `globex-io` sovereign enclave secrets from `acme-corp` and vice versa |

### Verified Benchmark Results

#### 1. Full 50-Question Deterministic Retrieval & Isolation Gate (`evals/test_retrieval_deterministic.py`, 0 LLM Calls)
- **Context Recall@5:** **`0.9750`** (SLO `>= 0.850`, PASS)
- **Cross-Tenant Leakage:** **`0.0%` (`0/50`)** (SLO `0.0%`, PASS)
- Runs on **every PR** (with automatic deterministic offline hash-embedding fallback for forked PRs without API secrets).

#### 2. End-to-End DeepEval Smoke Scorecard (`evals/run_benchmark.py --suite smoke`, Judge: `gemini-3.5-flash-lite`)

| Metric | Measured (`12` Stratified Cases) | SLO Target | Gate |
| :--- | ---: | ---: | :---: |
| **Context Recall@5** | `1.000` | `>= 0.850` | **PASS** |
| **Faithfulness (DeepEval)** | `1.000` | `>= 0.900` | **PASS** |
| **Answer Relevancy (DeepEval)** | `1.000` | `>= 0.850` | **PASS** |
| **Contextual Recall (DeepEval)** | `1.000` | `>= 0.850` | **PASS** |
| **Citation Validity** | `100.0%` | `100.0%` | **PASS** |
| **Abstention Accuracy** | `100.0%` | `100.0%` | **PASS** |
| **Cross-Tenant Leakage** | `0.0% (0/12)` | `0.0%` | **PASS** |

| Latency Stage | p50 (ms) | p95 (ms) | Notes |
| :--- | ---: | ---: | :--- |
| **Warm Query (L1 Cache Hit)** | **`1.0`** | **`2.0`** | Target `< 50 ms` server-side (`100.0%` repeat hit rate) |
| **Cold Query (Cache Miss)** | `2463.0` | `16857.5` | Full hybrid RRF + ONNX rerank + paced free-tier LLM |
| **Retrieval Stage (Cold)** | `504.0` | `638.7` | Remote query embed + single-CTE pgvector/tsvector RRF |
| **ONNX Reranker Stage** | `197.0` | `1046.2` | Local CPU cross-encoder (`Xenova/ms-marco-MiniLM-L-6-v2`) |
| **LLM Generation Stage** | `3337.0` | `15930.0` | Answered cold queries only (`0 ms` on all Gate-1 abstentions) |

#### 3. Live Production Cloud Benchmark (`https://citeops.vercel.app`, Vercel Services + Neon Free + Upstash Free)

Executed end-to-end over public HTTPS against the live production deployment (`evals/run_benchmark.py --suite smoke --target https://citeops.vercel.app/api/citeops`, `0` Vercel runtime errors across all 24 cold + warm requests):

| Metric | Live Cloud (`12` Stratified Cases) | SLO Target | Gate |
| :--- | ---: | ---: | :---: |
| **Context Recall@5** | `1.000` | `>= 0.850` | **PASS** |
| **Faithfulness (DeepEval)** | `1.000` | `>= 0.900` | **PASS** |
| **Answer Relevancy (DeepEval)** | `1.000` | `>= 0.850` | **PASS** |
| **Citation Validity** | `100.0%` | `100.0%` | **PASS** |
| **Abstention Accuracy** | `100.0%` | `100.0%` | **PASS** |
| **Cross-Tenant Leakage (Neon `citeops_app` RLS)** | `0.0% (0/12)` | `0.0%` | **PASS** |
| **Warm L1 Cache Hit Latency (Upstash `iad1`)** | **`5.0 ms` p50 / `5.4 ms` p95** | `< 50 ms` | **PASS** |
| **Retrieval Stage (Neon PG 18.7 + `pgvector 0.8.7`)** | **`173.5 ms` p50 / `219.5 ms` p95** | — | — |
| **ONNX Reranker Stage (Vercel Fluid CPU)** | `754.0 ms` p50 | — | — |
| **Cold Query Total (Full Cloud RAG Miss)** | `4247.5 ms` p50 / `12234.2 ms` p95 | — | — |

> [!NOTE]
> Over remote HTTP, `run_benchmark.py` only receives truncated display `excerpt` strings on each citation rather than the full `chunk.contextual_content` sent to the LLM, so DeepEval's remote `ContextualRecallMetric` reports `0.648` vs. `1.000` in full-context `inprocess` mode (while Faithfulness and Answer Relevancy both score `1.000` live).

### Two-Tier GitHub Actions CI/CD Gates

- **Tier-1 PR Gate ([`.github/workflows/ci.yml`](./.github/workflows/ci.yml)):** Runs on every push/PR to `main` and `dev`:
  1. `backend-checks`: `ruff`, `mypy`, Postgres 17 + Redis 8 service containers, `citeops-migrate`, **51 unit, RLS & serverless regression tests**, and the **50-Q deterministic Recall@5 & `0%` leakage gate**.
  2. `frontend-checks`: `tsc --noEmit`, ESLint, and production `next build`.
  3. `deepeval-smoke-gate`: Paced **12-Q stratified DeepEval suite** gating on Faithfulness `>= 0.90`, Answer Relevancy `>= 0.85`, Contextual Recall `>= 0.85`, Citation Validity `100%`, and Abstention `100%`.
- **Tier-2 Nightly / Manual Release Gate ([`.github/workflows/eval_full.yml`](./.github/workflows/eval_full.yml)):** Runs nightly at `03:00 UTC` (or via `workflow_dispatch` against `inprocess` or any live API URL) executing the full **50-Q paced DeepEval benchmark** and publishing Markdown scorecards to `$GITHUB_STEP_SUMMARY` plus downloadable JSON/MD artifacts.

### Backend Automated Test Suite (`51` Tests Across `13` Modules)

| Test Module | Coverage |
| :--- | :--- |
| `test_rls_isolation.py` | Idempotent migrations, `citeops_app` `NOBYPASSRLS`, cross-tenant zero-visibility, fail-closed unset context |
| `test_hybrid_rrf.py` | Prioritized OR-query lexical builder, exact-code recall (`ERR_SIG_4092`, `Section 4.2`), `doc_types` filters, RLS |
| `test_reranker_calibration.py` | Numerically stable sigmoid bounds `(0, 1)`, top-k ordering, exact alphanumeric code grounding floor (`0.78`) |
| `test_citation_verifier.py` | DB metadata hydration, verbatim excerpt extraction, out-of-bounds `[9]` & zero-citation fail-safe downgrades |
| `test_abstention_gates.py` | Gate-1 zero-LLM-call abstention, Gate-2 verified answers + audit persistence, `503 Retry-After` |
| `test_semantic_cache.py` | Query normalization, L1 exact hits, L2 cosine paraphrase hits, `doc_types` scoping, `corpus_version` invalidation, fail-open |
| `test_rate_limit.py` | Per-tenant RPM enforcement, cache-hit bypass of global LLM budget, live Redis Lua ZSET atomicity |
| `test_ingest_idempotency.py` | SHA-256 `$0` re-embed deduplication, cross-tenant `404` delete guard, cascade chunk deletion |
| `test_chunker.py` | PDF page tracking, Markdown page markers, atomic tables/code blocks, breadcrumbs, max-token ceiling |
| `test_metrics.py` | RLS-isolated `/v1/metrics/summary` hit rates, abstention rate, and `PERCENTILE_CONT` latencies |
| `test_audit_regressions.py` | Langfuse exception propagation (no double-yield), spoofed PDF rejection, L2→L1 backfill, path stripping, `/tmp` HF/Xet cache, Neon/Upstash env auto-mapping, 10s Gemini deadline floor, single-query `citeops_app` RLS role drop |
| `test_schemas.py` | Strict `tenant_id` slug validation (SQLi/whitespace/uppercase rejection), schema roundtrips |
| `test_health.py` | Healthy/degraded/unhealthy probe semantics and constant-time `X-Internal-API-Key` enforcement |

---

## Architecture Decision Records (ADRs)

Full design rationales are documented in [`Architecture.md`](./Architecture.md#9-architecture-decision-records-adrs):

| ADR | Decision | Key Trade-Off & Rationale |
| :--- | :--- | :--- |
| **ADR-001** | **Single-store PostgreSQL 17 + `pgvector 0.8.6`** | Eliminates dual-database sync drift vs. Pinecone/Qdrant + Postgres; enables ACID document versioning/cascade deletes and `hnsw.iterative_scan`. |
| **ADR-002** | **Forced PostgreSQL RLS + `citeops_app` (`NOBYPASSRLS`)** | Scales cleanly to 150+ tenants in one schema while preventing developer-error leaks inherent to application-layer `WHERE` filtering. |
| **ADR-003** | **Dual-dictionary `tsvector` (`simple` + `english`) + RRF** | Preserves exact error codes/versions without requiring custom Postgres extensions unavailable on managed free-tier providers like Neon. |
| **ADR-004** | **`gemini-3.8-flash` + `3.5-flash-lite` / Groq / Ollama router** | Delivers `$0` native Pydantic structured outputs with circuit-breaker failover and a 1-flag local privacy mode (`ollama`). |
| **ADR-005** | **Matryoshka `gemini-embedding-001` at `vector(768)` (L2-norm)** | Halves Postgres HNSW RAM/storage vs. 1536d with high retrieval retention while keeping API container RSS under `400 MB`. |
| **ADR-006** | **Profiled ONNX Reranker (`light`/`base`) + Sigmoid + Code Floor** | Prevents OOM on 512 MB hosts (`MiniLM-L-6-v2` ~80 MB) while supporting `bge-reranker-base` locally/16 GB hosts and guarding rare error codes. |
| **ADR-007** | **Portable Generation-Versioned L1/L2 Redis Cache** | Runs identically on Redis 8 and Upstash Free without RediSearch; `INCR tenant:version:{id}` provides instant `O(1)` invalidation. |
| **ADR-008** | **Server-Side Citation Hydrator + Dual-Gate Abstention** | Structurally eliminates hallucinated document IDs/page numbers and short-circuits unanswerable queries before spending LLM RPM. |
| **ADR-009** | **Two-Tier CI Eval Gate (50-Q deterministic + 12-Q PR / 50-Q nightly)** | Prevents LLM judge `429` exhaustion on PR commits while keeping every merge gated on full 50-Q retrieval recall and stratified faithfulness. |

---

## Repository Structure

```text
CiteOps/
├── apps/
│   ├── api/                                # Python 3.12 + FastAPI Hexagonal AI Backend
│   │   ├── app/
│   │   │   ├── adapters/                   # Vendor adapters (Postgres RLS/RRF, Gemini, Groq/Ollama, FastEmbed ONNX, Redis L1/L2, PyMuPDF)
│   │   │   ├── api/v1/                     # REST endpoints (/query, /ingest, /documents, /metrics/summary, /health)
│   │   │   ├── core/                       # Typed Settings, structlog JSON logging, Redis Lua rate limiter, Langfuse OTel tracer
│   │   │   ├── db/                         # Async psycopg3 pool, tenant_transaction() + RLS role drop, idempotent migrator & 001/002 SQL
│   │   │   ├── domain/                     # Immutable dataclasses & 8 @runtime_checkable Protocol ports
│   │   │   ├── schemas/                    # Strict Pydantic v2 API & LLM structured output contracts
│   │   │   ├── services/                   # QueryOrchestrator, IngestionOrchestrator, StructureAwareChunker, CitationVerifierAndHydrator
│   │   │   ├── cli.py                      # Windows-safe SelectorEventLoop Uvicorn launcher (`citeops-api`)
│   │   │   └── main.py                     # FastAPI app factory, lifespan wiring, auth & security headers middleware
│   │   ├── tests/                          # 51 unit, RLS isolation, RRF, cache, rate-limit, and audit/serverless regression tests
│   │   ├── Dockerfile                      # Multi-stage uv slim Python 3.12 non-root image (--workers 1)
│   │   └── pyproject.toml
│   │
│   └── web/                                # Next.js 16 + React 19 + TypeScript Obsidian/Vellum Workbench
│       ├── src/
│       │   ├── app/
│       │   │   ├── api/citeops/[...path]/  # Hardened server-only BFF proxy injecting X-Internal-API-Key
│       │   │   ├── documents/              # Knowledge Base Manager page (SHA-256 dedup & upload modal)
│       │   │   ├── metrics/                # Observability & Unit Economics dashboard
│       │   │   └── page.tsx                # Split Evidence Workspace (briefings + docked inspector rail)
│       │   ├── components/                 # AppShell, QueryBox, AnswerCard, CitationBadge, SourceDrawer, TelemetryBar, UploadModal
│       │   └── lib/                        # Typed API client, tenant & theme contexts, server env loader
│       ├── Dockerfile                      # Multi-stage Node 22 standalone production image
│       └── package.json
│
├── evals/                                  # Automated Eval-Driven Development Suite
│   ├── datasets/golden_50.jsonl            # 50 curated RFP, Tier-2 support, abstention & cross-tenant probes
│   ├── harness.py                          # Shared RPM pacing gate, PacedGeminiJudge, corpus seeder, offline CI embedder
│   ├── test_retrieval_deterministic.py     # Zero-LLM 50-Q Context Recall@5 & 0% leakage gate
│   ├── test_rag_quality.py                 # DeepEval Faithfulness / Relevancy / Recall / Abstention gate (smoke & full)
│   └── run_benchmark.py                    # Reproducible CLI generating Markdown & JSON latency/quality scorecards
│
├── scripts/
│   ├── demo_docs/                          # Realistic versioned docs for `acme-corp` (4 docs) & `globex-io` (2 docs)
│   └── seed_demo.py                        # Idempotent multi-tenant corpus seeder via POST /v1/ingest
│
├── docker/postgres/init.sql                # Enables `vector` & `pgcrypto` extensions on container bootstrap
├── .github/workflows/
│   ├── ci.yml                              # Tier-1 PR Gate (lint, types, 51 tests, 50-Q Recall@5, 12-Q DeepEval smoke)
│   └── eval_full.yml                       # Tier-2 Nightly / Manual 50-Q DeepEval scorecard & artifact publisher
├── vercel.json                             # Vercel Services manifest (public Next.js frontend + private FastAPI backend binding)
├── .vercelignore                           # Excludes local caches, tests, evals, and secrets from cloud uploads
├── docker-compose.yml                      # Boots PostgreSQL 17 (pgvector 0.8.6), Redis 8, API, and Web
├── .env.example                            # Documented environment template
├── Problem.md                              # Business context & problem statement
├── PRD.md                                  # Product requirements & acceptance criteria
├── Architecture.md                         # C4 diagrams, SQL CTE patterns, failure matrix & ADRs
└── Plan.md                                 # 8-phase engineering execution ledger
```

---

## Getting Started

### Prerequisites

- **Docker & Docker Compose** (for PostgreSQL 17 + `pgvector 0.8.6` and Redis 8)
- **A free Google Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey) — *or* local **Ollama** (`qwen3:8b`) for zero-egress offline mode
- For local non-Docker dev: **Python 3.12 + [`uv`](https://docs.astral.sh/uv/)** and **Node.js 22+**

### 1. Configure Environment

```bash
git clone https://github.com/wasif23ahad/CiteOps.git
cd CiteOps
cp .env.example .env
```

Edit `.env` and set `GEMINI_API_KEY=<your-free-google-ai-studio-key>` (optionally add `GROQ_API_KEY` for secondary failover and `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` for cloud trace visualization).

### Option A: Full-Stack Docker Compose (Fastest End-to-End Demo)

```bash
# 1. Build and start PostgreSQL 17 (pgvector 0.8.6), Redis 8, FastAPI API, and Next.js 16 Web
docker compose up -d --build

# 2. Apply idempotent PostgreSQL 17 + Forced RLS migrations
docker compose exec api citeops-migrate

# 3. Seed realistic multi-tenant demo docs (`acme-corp` & `globex-io`)
#    (Requires uv/python locally, or run from apps/api venv)
uv run --directory apps/api python ../../scripts/seed_demo.py
```

Open **`http://localhost:3000`** for the Evidence Workbench and **`http://localhost:8000/docs`** for FastAPI OpenAPI docs.

### Option B: Local Developer Workflow (Hot Reload)

```bash
# 1. Start PostgreSQL 17 (port 5433) and Redis 8 (port 6380)
docker compose up -d postgres redis

# 2. Install backend deps, migrate schema + RLS, and start FastAPI (port 8000)
uv sync --directory apps/api --group dev --group evals
uv run --directory apps/api citeops-migrate
uv run --directory apps/api citeops-api

# 3. In a second terminal: seed demo corpus (re-run anytime — unchanged files skip at $0 cost)
uv run --directory apps/api python ../../scripts/seed_demo.py

# 4. In a third terminal: start Next.js 16 frontend (port 3000)
cd apps/web
npm ci
npm run dev
```

> [!TIP]
> **100% Offline / Zero-Egress Privacy Mode:** Set `LLM_PROVIDER=ollama`, `OLLAMA_MODEL=qwen3:8b`, and `EMBEDDING_PROVIDER=fastembed` (`nomic-ai/nomic-embed-text-v1.5`, 768d) in `.env` to run ingestion, hybrid search, reranking, and grounded generation completely locally with no external API calls.

### 4-Step Verification Walkthrough

Once seeded, try these four scenarios in the UI (`http://localhost:3000`) to see every core invariant in action:

1. **Exact Code + Multi-Document Grounding (`acme-corp`):** Click **`ERR_SIG_4092 + Rollback`**. Inspect the clickable `[1]`, `[2]` citations in the docked **Evidence Inspector** showing exact page numbers, section paths, verbatim excerpts, and calibrated ONNX rerank scores.
2. **Sub-50 ms Semantic Cache Hit (`acme-corp`):** Re-run the same query (or paraphrase it). Observe the telemetry footer switch to **`L1 cache hit`** (`~1–5 ms`, `0 ms` LLM) or **`L2 semantic hit`**.
3. **Zero-Hallucination Abstention (`acme-corp`):** Click **`FedRAMP High (Abstain)`**. Observe the amber **Insufficient evidence** attestation triggered at Gate 1 (`0` LLM calls, `citations: []`).
4. **Forced-RLS Tenant Isolation (`acme-corp` → `globex-io`):** Click **`ERR_GLOBEX_9901 (Isolation)`** under `acme-corp` — it strictly abstains with zero leakage. Switch the top-left Tenant Vault to **`globex-io`** and run the identical query — it immediately resolves with verified citations from Globex IO's confidential runbook.

---

## Testing, Linting & Benchmarking

```bash
# Backend static analysis (Ruff + Mypy)
uv run --directory apps/api ruff check app tests ../../scripts/seed_demo.py ../../evals
uv run --directory apps/api mypy app tests

# Backend unit, RLS isolation, hybrid RRF, semantic cache, Lua rate-limit & regression suite (51 tests)
uv run --directory apps/api pytest -v

# Frontend TypeScript, ESLint & production build verification
cd apps/web && npm run typecheck && npm run lint && npm run build

# Zero-LLM 50-question Context Recall@5 (>= 0.85) & 0% cross-tenant leakage gate
uv run --directory apps/api pytest -v -s ../../evals/test_retrieval_deterministic.py

# DeepEval Tier-1 smoke gate (12 stratified Qs) or Tier-2 full gate (50 Qs)
uv run --directory apps/api pytest -v -s ../../evals/test_rag_quality.py --suite smoke --delay-seconds 1.5

# Generate reproducible Markdown & JSON latency + accuracy scorecards
uv run --directory apps/api python ../../evals/run_benchmark.py --suite smoke --output-dir ../../evals/reports
# Benchmark a remote deployed API:
uv run --directory apps/api python ../../evals/run_benchmark.py --suite full --target https://<your-api-url> --delay-seconds 2.5
```

---

## Environment Configuration Reference

<details>
<summary><strong>Click to expand all configuration variables (from <code>.env.example</code>)</strong></summary>

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | Runtime mode (`development` \| `staging` \| `production` \| `test`) |
| `CITEOPS_INTERNAL_API_KEY` | `dev-internal-key-change-me` | Shared secret injected by Next.js BFF proxy (`X-Internal-API-Key`) |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed CORS origins |
| `DATABASE_URL` | `postgresql://citeops_app:...@localhost:5433/citeops` | Runtime Postgres connection string using least-privilege `NOBYPASSRLS` role |
| `DATABASE_ADMIN_URL` | `postgresql://citeops:...@localhost:5433/citeops` | Admin/migrator connection string used only by `citeops-migrate` |
| `REDIS_URL` | `redis://localhost:6380/0` | Local Redis 8 or TLS Upstash Redis URL |
| `SEMANTIC_CACHE_THRESHOLD` | `0.95` | Minimum cosine similarity for L2 semantic cache hit |
| `SEMANTIC_CACHE_MAX_ENTRIES` | `500` | LRU cap per `(tenant, corpus_version, doc_types)` L2 bucket |
| `CACHE_TTL_SECONDS` | `86400` | Cache TTL in seconds (24h) |
| `RATE_LIMIT_TENANT_RPM` | `20` | Per-tenant sliding-window admission limit (req/min) |
| `RATE_LIMIT_GLOBAL_LLM_RPM` | `12` | Global LLM-miss budget (req/min, bypassed on cache hits) |
| `LLM_PROVIDER` | `gemini` | Active provider (`gemini` \| `ollama`) |
| `GEMINI_API_KEY` | *(empty)* | Google AI Studio API key |
| `GEMINI_PRIMARY_MODEL` | `gemini-3.8-flash` | Primary grounded synthesis model |
| `GEMINI_FALLBACK_MODEL` | `gemini-3.5-flash-lite` | Automatic failover & DeepEval judge model |
| `GEMINI_THINKING_LEVEL` | `low` | Gemini reasoning budget (`low` \| `medium` \| `high`) |
| `GROQ_API_KEY` | *(empty)* | Optional secondary failover key on Gemini `429` |
| `GROQ_FALLBACK_MODEL` | `openai/gpt-oss-120b` | Secondary failover model (context trimmed to `top_k <= 3`) |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | `http://localhost:11434` / `qwen3:8b` | Local zero-egress privacy inference endpoint & model |
| `EMBEDDING_PROVIDER` | `gemini` | Embedding engine (`gemini` \| `fastembed`) |
| `EMBEDDING_MODEL` / `EMBEDDING_DIM` | `gemini-embedding-001` / `768` | Model name and Postgres `vector(N)` dimension |
| `RERANKER_PROFILE` | `light` | `light` (`Xenova/ms-marco-MiniLM-L-6-v2`, ~80 MB) or `base` (`BAAI/bge-reranker-base`, ~1.04 GB) |
| `RERANK_CANDIDATE_COUNT` | `25` | RRF candidates forwarded to cross-encoder reranker (`5–50`) |
| `MIN_RERANK_SCORE` | `0.35` | Gate-1 calibrated sigmoid floor below which CiteOps abstains with 0 LLM calls |
| `LANGFUSE_PUBLIC_KEY` / `SECRET_KEY` / `HOST` | *(empty)* / `https://cloud.langfuse.com` | Optional Langfuse v3/v4 OpenTelemetry export credentials |
| `CITEOPS_API_URL` | `http://localhost:8000` | Server-only FastAPI target URL consumed by the Next.js BFF proxy |

</details>

---

## Free-Tier Cloud Topology & Memory Budget

CiteOps runs live end-to-end at **`$0/month`** on [**https://citeops.vercel.app**](https://citeops.vercel.app) using **Vercel Services** (in Beta on all plans) with both services co-located in `iad1` alongside managed Postgres and Redis:

| Layer | Local (`docker-compose.yml`) | Live `$0/month` Cloud Deployment (`https://citeops.vercel.app`) |
| :--- | :--- | :--- |
| **Web Frontend (`apps/web`)** | `node:22-alpine` (`localhost:3000`) | **Vercel Hobby** (`frontend` service, Next.js 16 on Fluid Compute, BFF proxy) |
| **API Backend (`apps/api`)** | `python:3.12-slim` (`localhost:8000`) | **Vercel Hobby Services** (`backend` service, FastAPI Python 3.12 on Fluid Compute, **private** behind Service Binding `CITEOPS_API_URL`, `2 GB` RAM / `300s` maxDuration / Large Functions; optional Render Free or HF Spaces Docker) |
| **PostgreSQL + pgvector** | `pgvector/pgvector:0.8.6-pg17` | **Neon Free** (`iad1`, PostgreSQL 18.7 + `pgvector 0.8.7`, `5.0 ms` health ping, kernel-level RLS via `set_config('role', 'citeops_app', true)`) |
| **Redis Cache & Rate Limit** | `redis:8-alpine` | **Upstash Redis Free** (`iad1`, `autoUpgrade=false`, TLS `rediss://`, `1.9 ms` ping, `5.0 ms` p50 L1 cache hits) |
| **LLM & Embeddings** | Google AI Studio Free (or local Ollama) | **Google AI Studio Free** (`gemini-3.8-flash` → `gemini-3.5-flash-lite` → Groq `openai/gpt-oss-120b` failover) |
| **Observability** | Langfuse Cloud (or zero-overhead no-op) | **Langfuse Cloud Hobby** (optional OTel export) + Vercel Runtime Logs (`0` errors verified) |

**512 MB Container Memory Budget (`RERANKER_PROFILE=light`, `uvicorn --workers 1`, for optional self-hosted Render/Docker deploys):**
- Python 3.12 + FastAPI + Uvicorn (single worker, no PyTorch): `~75 MB`
- ONNX Runtime + `Xenova/ms-marco-MiniLM-L-6-v2` quantized weights & session buffers (cached in `/tmp/fastembed_cache` on Vercel): `~180 MB`
- `pymupdf4llm`, `psycopg3`, `redis`, `google-genai`, `langfuse`: `~65 MB`
- Bounded working headroom (`asyncio.Semaphore(2)` rerank + NumPy L2 cache): `~60 MB`
- **Steady-State Peak:** **`~380 MB` RSS** (fits both 512 MB container hosts and Vercel Hobby's 2 GB Fluid Compute ceiling with large headroom).

---

## Design Specifications

For full product requirements, architectural RFCs, failure-mode matrices, and phased delivery records, see the companion engineering docs in this repository:

- **[`Problem.md`](./Problem.md)** — Enterprise domain framing, RAG failure analysis, personas, and success criteria
- **[`PRD.md`](./PRD.md)** — Detailed functional & non-functional requirements and API acceptance criteria
- **[`Architecture.md`](./Architecture.md)** — Full C4 diagrams, SQL CTE deep dives, resilience matrix, and ADRs 001–009
- **[`Plan.md`](./Plan.md)** — 8-phase implementation ledger and exit verification gates
