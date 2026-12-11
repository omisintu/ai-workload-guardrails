# Project: AI Workload Guardrail (MVP)

## Core Objective
Build a high-throughput, low-latency AI Workload Guardrail proxy and control plane for AWS-based AI SaaS companies. It intercepts OpenAI-compatible LLM requests, enforces real-time atomic budgets and runaway loop circuit breakers, issues scoped AWS STS temporary credentials for agent workflows, and logs immutable audit events.

## Tech Stack & Strict Boundaries
- **Backend / Gateway:** Python 3.12+, FastAPI, `httpx` (async connection pooling), `pydantic` v2, `litellm` (ONLY for unified OpenAI/Bedrock payload translation and token counting).
- **State / Atomic Budgets / Loop Detection:** Redis (`redis.asyncio`) using atomic Lua scripts.
- **Database / Audit Logs:** PostgreSQL 16 (`asyncpg` + SQLAlchemy 2.0 async).
- **Policy Engine:** Deterministic Python/Pydantic policy evaluator (DO NOT use Open Policy Agent / Rego for MVP).
- **AWS Security:** `boto3` STS `assume_role` with `Tags` (`agent_id`, `tenant_id`, `session_id`).
- **Alerts:** Async Slack Webhook notifications (`httpx`).
- **Frontend:** Next.js 14+ (App Router), TypeScript, Tailwind CSS (Read-only dashboard + YAML/JSON policy editor).
- **Testing:** `pytest`, `pytest-asyncio`, `respx` (for HTTP mocking), `fakeredis` (with Lua support) or Docker testcontainers.

## Architectural & Token-Efficiency Rules
1. **Zero Boilerplate / Concise Code:** Write clean, production-grade modular code. Avoid over-abstracted factory patterns or unnecessary wrapper classes.
2. **Header-Driven Context:** Every gateway request extracts `Authorization` (Gateway API Key), `X-Tenant-ID`, `X-Agent-ID`, and `X-Session-ID`.
3. **Shadow vs. Enforce Mode:** Every policy supports `enforcement_mode: Literal["shadow", "enforce"]`. In `shadow` mode, log violations and send Slack alerts, but allow the request to proceed.
4. **Atomic Streaming Budget Pattern:**
   - Before calling upstream LLM, execute a Redis Lua script to reserve `estimated_max_cost` against daily/monthly tenant and agent budgets.
   - Stream response via SSE (`StreamingResponse`) without blocking on DB writes.
   - On stream completion (or upstream HTTP error), reconcile actual token cost in Redis (refunding unused reservation) and push audit log asynchronously.
5. **Deterministic Loop Circuit Breaker:** Hash `(tenant_id, agent_id, session_id, normalized_prompt_or_tool_call)` in Redis with a 60s TTL. Trip circuit breaker if identical calls exceed `max_identical_calls` (default 3) or session iterations exceed `max_iterations`.
6. **Testing Discipline:** Every module MUST include focused unit/integration tests covering happy paths, concurrency race conditions, upstream failures, and shadow/enforce modes.