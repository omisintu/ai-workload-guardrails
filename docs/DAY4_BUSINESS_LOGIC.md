# Day 4: Business Logic Implementation
**Duration:** ~8-10 hours | **Target Completion:** End of Day 4

---

## Overview
Day 4 focuses on implementing the **complete LLM routing pipeline**, **loop detection circuit breaker**, **control plane admin APIs**, and **Next.js dashboard**. This is where the guardrail becomes a fully functional gateway.

---

## Deliverables

### 1. LLM Routing & Streaming (3 hours)
**File:** `backend/app/services/llm_proxy.py` (expand)

**Tasks:**
- [ ] Implement `proxy_to_openai()` - forward request to OpenAI API via `httpx`
- [ ] Implement `proxy_to_bedrock()` - forward request to AWS Bedrock via `boto3`
- [ ] Implement `stream_response_generator()` - handle SSE streaming
- [ ] Token counting via `litellm.get_encoding()`
- [ ] Cost reconciliation in `finally` block
- [ ] Write `tests/test_llm_proxy.py` (streaming + non-streaming, both models)

**Key Logic:**
```python
# Pattern: Reserve -> Forward -> Stream -> Reconcile
reservation = await state.reserve_budget(...)
try:
    response = await proxy_upstream(model, request_body)  # OpenAI or Bedrock
    if stream:
        async for chunk in response.aiter_lines():
            yield chunk
    actual_cost = compute_cost(model, input_tokens, output_tokens)
finally:
    await state.reconcile_budget(reservation.id, actual_cost)
    await write_audit_log_async(...)
```

---

### 2. Loop Detection & Circuit Breaker (1.5 hours)
**File:** `backend/app/services/guardrail_state.py` (verify & test)

**Tasks:**
- [ ] Activate `check_and_increment_loop()` Lua script in gateway
- [ ] Verify 60s TTL and max_identical_calls threshold
- [ ] Add circuit breaker lock mechanism for tripped sessions
- [ ] Write `tests/test_loop_detection.py` (concurrent loop triggers)

**Key Pattern:**
```
1. Hash request payload
2. Atomically increment counter in Redis (Lua)
3. If counter > max_identical_calls OR session_iterations > max_iterations:
   - Lock session in Redis (60s TTL + circuit breaker flag)
   - Return 429 Too Many Requests
4. Tripped session cannot make requests until lock expires
```

---

### 3. Full Policy Enforcement Pipeline (1.5 hours)
**File:** `backend/app/api/gateway.py` (complete implementation)

**Tasks:**
- [ ] Complete `POST /v1/chat/completions` endpoint
- [ ] Integrate policy engine + loop check + budget reserve
- [ ] Handle both shadow and enforce modes
- [ ] Write async audit logs + Slack alerts
- [ ] Handle upstream errors gracefully
- [ ] Write `tests/test_gateway.py` (happy path, shadow, enforce, failures)

**Decision Tree:**
```
1. Authenticate gateway key
2. Load active policy for tenant
3. Policy Check (allow/deny)
   - If deny + enforce → 403, alert, audit
   - If deny + shadow → log, alert, continue
4. Loop Check (increment counter)
   - If trip + enforce → 429, alert, audit
   - If trip + shadow → log, alert, continue
5. Budget Reserve (atomic)
   - If fail + enforce → 429, alert, audit
   - If fail + shadow → log, alert, continue
6. Forward to upstream (OpenAI/Bedrock)
7. Stream response (SSE or JSON)
8. Reconcile budget + audit log
```

---

### 4. Admin Control Plane APIs (2 hours)
**File:** `backend/app/api/admin.py` (complete)

**Endpoints:**
- [ ] `GET /v1/admin/policies` - list policies (paginated)
- [ ] `POST /v1/admin/policies` - create policy (JSON/YAML)
- [ ] `GET /v1/admin/policies/{policy_id}` - read policy
- [ ] `PATCH /v1/admin/policies/{policy_id}` - update policy
- [ ] `DELETE /v1/admin/policies/{policy_id}` - soft delete
- [ ] `GET /v1/admin/metrics/summary` - KPIs (today/month spend, blocked, tripped sessions)
- [ ] `GET /v1/admin/audit-logs` - paginated filterable log
- [ ] `POST /v1/admin/api-keys` - create/rotate API keys
- [ ] Write `tests/test_admin.py` (CRUD, auth, metrics, audit logs)

**Key Schemas:**
```python
# Policy schema (JSON/YAML parseable)
{
  "enforcement_mode": "shadow" | "enforce",
  "daily_budget_usd": 100,
  "monthly_budget_usd": 3000,
  "max_session_cost_usd": 50,
  "max_iterations": 20,
  "max_identical_calls": 3,
  "allowed_models": ["gpt-4o", "claude-3-opus"],
  "allowed_aws_role_arns": ["arn:aws:iam::123456789:role/agent"]
}

# Metrics summary
{
  "total_requests_today": 1250,
  "allowed_requests_today": 1200,
  "blocked_requests_today": 50,
  "shadow_violations_today": 10,
  "total_spend_today_usd": 45.32,
  "total_spend_month_usd": 892.50,
  "active_tripped_sessions": 3,
  "sts_credentials_issued_today": 15
}
```

---

### 5. Async Audit Log Persistence (1 hour)
**File:** `backend/app/services/notifier.py` (verify), `backend/app/core/background.py` (new)

**Tasks:**
- [ ] Implement `write_audit_log_async()` - fire-and-forget background task
- [ ] Batch audit writes to PostgreSQL (buffer, flush every 100 or 5s)
- [ ] Implement Slack webhook sender with 5-min deduplication
- [ ] Write `tests/test_notifier.py` (async writes, deduplication)

**Pattern:**
```python
async def write_audit_log_async(tenant_id, agent_id, session_id, event_type, outcome, details):
    # Queue to background task (fire-and-forget)
    # Task batches writes to DB every 5 seconds or 100 events
    # Ensures non-blocking request flow
```

---

### 6. Next.js Dashboard (3 hours)
**Files:** `frontend/src/app/`, `frontend/src/components/`

**Features:**
- [ ] KPI Cards: Today's Spend, Budget Remaining, Blocked Loops, STS Issued
- [ ] Live Audit Log Table (paginated, filterable by date/status)
- [ ] Status badges: `ALLOWED` (green), `BLOCKED` (red), `SHADOW_VIOLATION` (yellow)
- [ ] JSON/YAML Policy Editor Modal (create/edit policies)
- [ ] Real-time metrics refresh (10s polling or SSE)
- [ ] Dark mode toggle (Tailwind)
- [ ] TypeScript strict mode
- [ ] Write tests in `frontend/__tests__/` (component snapshots, integrations)

**Key Components:**
```
Dashboard/
├── KPICard.tsx (Today's Spend, Budget Remaining, etc.)
├── AuditLogTable.tsx (paginated, filterable, real-time)
├── PolicyEditor.tsx (JSON/YAML editor with validation)
├── MetricsChart.tsx (daily/monthly spend trend)
├── SessionCircuitBreaker.tsx (active tripped sessions)
└── Layout.tsx (navbar, sidebar, auth)
```

---

## Testing Strategy

### Unit Tests
- `test_llm_proxy.py` - OpenAI + Bedrock routing, streaming, cost computation
- `test_loop_detection.py` - loop trigger, circuit breaker, TTL expiry
- `test_gateway.py` - policy + loop + budget + streaming integration
- `test_admin.py` - CRUD, auth, metrics queries
- `test_notifier.py` - async writes, deduplication

### Integration Tests
- End-to-end: request → policy → reserve → forward → reconcile → audit
- Shadow mode: violations logged but not blocked
- Enforce mode: violations immediately rejected
- Stream handling: SSE with partial chunks, error recovery

### Mock Targets
- **OpenAI:** `respx` to mock HTTP responses
- **Bedrock:** `boto3` stubbed via `botocore.stub.Stubber`
- **Redis:** `fakeredis` with Lua support

---

## Success Criteria

✅ All 6 deliverables complete and tested
✅ 50+ new tests, 100% pass rate
✅ No race conditions in concurrent tests
✅ Streaming responses work with partial failures
✅ Dashboard loads in <2s (cached metrics)
✅ Admin APIs paginated (default 20 items/page)
✅ Audit logs immutable (insert-only)
✅ Shadow mode doesn't block; logs only

---

## Git Commits (Atomic)

```bash
1. feat(llm-proxy): OpenAI + Bedrock routing with streaming
2. feat(loop-detection): circuit breaker + TTL enforcement
3. feat(gateway): full policy + budget + loop pipeline
4. feat(admin): CRUD policies + metrics + audit logs
5. feat(notifier): async audit writes + Slack dedup
6. feat(dashboard): KPI cards + audit table + policy editor
7. test(day4): comprehensive integration & concurrency tests
```

---

## Timeline

| Phase | Duration | Status |
|-------|----------|--------|
| LLM Routing & Streaming | 3h | ⏳ Pending |
| Loop Detection | 1.5h | ⏳ Pending |
| Gateway Integration | 1.5h | ⏳ Pending |
| Admin APIs | 2h | ⏳ Pending |
| Async Audit + Notifier | 1h | ⏳ Pending |
| Dashboard | 3h | ⏳ Pending |
| Testing | 2h | ⏳ Pending |
| **Total** | **10h** | ⏳ Pending |

---

## Blockers / Risks

| Risk | Mitigation |
|------|-----------|
| OpenAI API key not configured | Use mocked responses in tests; real key in Day 5 |
| Streaming response edge cases | Comprehensive tests with chunked responses + errors |
| Dashboard API latency | Server-side pagination, caching, indexed queries |
| Concurrent budget races | Lua script atomicity verified in Day 1 ✅ |

---

## Next: Day 5 Preview

After Day 4, we'll have:
- ✅ Full LLM gateway working (locally with mocks)
- ✅ Admin APIs for policy management
- ✅ Dashboard for monitoring
- ✅ 50+ integration tests

**Day 5** will focus on:
- Terraform AWS infrastructure (ECS Fargate, RDS, ElastiCache)
- Multi-stage Docker build & registry push
- Production README & quickstart
- Demo script (runaway agent detection)
- Integration testing on AWS

---

## References

- [LLM Proxy Service Design](../docs/ARCHITECTURE.md#llm-proxy)
- [Policy Engine Decisions](../docs/ARCHITECTURE.md#policy-engine)
- [Audit Log Schema](../docs/DATABASE_SCHEMA.md#audit-logs)
- [Admin API Spec](../docs/API_SPECIFICATION.md#admin-apis)
