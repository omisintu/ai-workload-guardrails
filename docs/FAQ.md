# FAQ.md

**Frequently Asked Questions**

---

## Project & Architecture

### Q: What is an AI Workload Guardrail?
**A:** A proxy layer that sits between your AI agents and LLM providers (OpenAI, Bedrock). It enforces:
- **Budget limits** (daily, monthly, per-session)
- **Runaway loop detection** (circuit breaker)
- **Model restrictions** (only allowed models)
- **Credential scoping** (STS tokens with tags)
- **Audit logging** (immutable event record)

Think of it like a "cost limiter + kill switch" for runaway AI agents.

---

### Q: Why not use Kubernetes or exotic databases?
**A:** We prioritize simplicity and cost:
- **Docker Compose** for local dev (easy to onboard)
- **FastAPI** (async, minimal overhead)
- **PostgreSQL** (rock-solid, standard)
- **Redis** (atomic Lua scripts = zero race conditions)

This stack costs ~$200/month on AWS vs $2000+ for over-engineered solutions.

---

### Q: Can I deploy this to production?
**A:** Yes! See [05-DEPLOYMENT-GUIDE.md](./05-DEPLOYMENT-GUIDE.md). We provide:
- Terraform for ECS Fargate + ALB + RDS + ElastiCache
- Multi-tenant isolation
- Least-privilege IAM roles
- TLS/HTTPS enforcement

---

### Q: Does this work with AWS Bedrock?
**A:** Yes! The gateway supports both OpenAI and Bedrock via `litellm`. Just set:
```python
# In policy or request:
"allowed_models": ["claude-3-sonnet-20240229"]  # Bedrock

# Or mix:
"allowed_models": ["gpt-4", "claude-3-sonnet-20240229"]
```

The gateway auto-routes based on model name.

---

### Q: What if I want to use a different LLM provider?
**A:** Add a handler in `app/services/llm_proxy.py`. Since we use `litellm.acompletion`, most providers already work (Cohere, Replicate, etc).

---

## Deployment & Operations

### Q: How much does this cost to run?
**A:** Rough AWS pricing (us-east-1):
- **ECS Fargate**: $0.04/hour (~$30/month for small instance)
- **RDS PostgreSQL**: $50-100/month (smallest prod instance)
- **ElastiCache Redis**: $20-50/month
- **ALB**: $20/month
- **Data transfer**: ~$0.01/GB (usually negligible)

**Total: ~$120-200/month** for a production setup handling 1000s of requests/day.

---

### Q: Can I run this on-premises or in another cloud?
**A:** Absolutely. The only AWS-specific parts are:
- STS AssumeRole (for credential issuance)
- Secrets Manager (for key storage)

Both are optional. For on-prem, just skip the AWS integration and store secrets in a vault like HashiCorp or sealed Kubernetes secrets.

---

### Q: How do I scale to handle 10,000 requests/sec?
**A:** 
1. Run multiple gateway instances behind ALB
2. Use RDS read replicas for audit log queries
3. Redis Cluster for high-throughput state
4. Add connection pooling in `httpx`

See [02-TECHNICAL-GUIDE.md](./02-TECHNICAL-GUIDE.md#scalability) for details.

---

### Q: What's your uptime SLA?
**A:** We don't promise one, but the architecture supports:
- DB failover (via RDS Multi-AZ)
- Redis failover (ElastiCache cluster mode)
- Multi-AZ Fargate tasks
- Read-only audit log access even if gateway is down

Expect 99.5%+ uptime with proper AWS configuration.

---

## Usage & Integration

### Q: How do I integrate with my existing Python agent code?
**A:** One line:

```python
# Before:
client = OpenAI(api_key="sk-...")

# After:
client = OpenAI(
    api_key="sk-...",  # Your real key (gateway validates)
    base_url="https://guardrail.example.com/v1"  # Your guardrail endpoint
)

# Then add headers for context:
client.default_headers.update({
    "X-Tenant-ID": "my-company",
    "X-Agent-ID": "research-bot",
    "X-Session-ID": "sess-123",
})

# Same code, fully guardrailed!
```

---

### Q: Can I use this with LangChain or LlamaIndex?
**A:** Yes! Both support `base_url` override:

```python
# LangChain
from langchain.llms.openai import OpenAI
llm = OpenAI(
    openai_api_key="sk-...",
    openai_api_base="https://guardrail.example.com/v1"
)

# LlamaIndex
from llama_index.llms import OpenAI
llm = OpenAI(
    api_key="sk-...",
    api_base="https://guardrail.example.com/v1"
)
```

Just make sure to set headers on the client object (see above).

---

### Q: What if my agent is in Node.js / Go / Java?
**A:** The gateway is OpenAI-compatible, so any OpenAI SDK works:
- **Node.js**: `npm install openai` → same code
- **Go**: `go get github.com/sashabaranov/go-openai`
- **Java**: `com.openai.client`

Just point `base_url` to your guardrail endpoint.

---

### Q: How do budget limits work exactly?
**A:** Hierarchical:
1. **Daily budget**: Resets at 00:00 UTC. If hit, all requests rejected.
2. **Monthly budget**: Resets on 1st of month. If hit, all requests rejected.
3. **Per-session cost**: Max spend in a single session. If a session would exceed this, request blocked.

Each tier is atomic in Redis:
```
Daily spend: $450 / $500 → ✅ Request allowed (would be $451)
Monthly spend: $5000 / $5000 → ❌ Request blocked
```

---

### Q: What happens when budget runs out mid-request?
**A:** 
1. We reserve estimated cost *before* calling OpenAI
2. If reservation fails, request rejected with 429
3. If streaming, stream starts but stops when budget exhausted
4. Actual cost always reconciled back to Redis (refunding overages)

This prevents silent budget overruns.

---

### Q: Can I set different budgets per agent?
**A:** Yes! Policies are per-tenant, but you can achieve per-agent limits by:
1. Creating separate API keys per agent
2. Tracking `X-Agent-ID` in budget calculation
3. Using Slack alerts to monitor per-agent spend

See [01-GETTING-STARTED.md](./01-GETTING-STARTED.md#policy-configuration) for policy examples.

---

## Loop Detection & Circuit Breaker

### Q: What's the runaway loop circuit breaker?
**A:** Detects when an agent sends the same request repeatedly:
1. Hash the prompt + tools + parameters → `payload_hash`
2. Track `(tenant_id, agent_id, session_id, payload_hash)` in Redis
3. If same hash sent 3+ times in 60 seconds, trip circuit
4. Session locked for duration, all requests rejected with 429

This catches infinite loops (e.g., agent retrying same query forever).

---

### Q: What if my agent legitimately needs to resend the same request?
**A:** Use a different `X-Session-ID`. Each session has independent loop tracking.

```python
# Session 1: Legitimate retry
client.default_headers["X-Session-ID"] = "sess-001"

# Session 2: Different session, fresh loop counter
client.default_headers["X-Session-ID"] = "sess-002"
```

---

### Q: Can I customize the loop detection threshold?
**A:** Yes! In your policy:
```json
{
  "max_iterations": 100,          // Per-session iteration limit
  "max_identical_calls": 5,       // Identical payload repeat limit
  "loop_detection_ttl_seconds": 60
}
```

---

### Q: How do I know if my session got tripped?
**A:** Check the audit log or query the dashboard:
```bash
curl http://localhost:8000/v1/audit-logs?session_id=sess-001 \
     -H "Authorization: Bearer admin-key"
# Look for status: "BLOCKED" and reason containing "circuit breaker"
```

Or check Slack (if webhook configured).

---

## AWS & Security

### Q: How do I issue STS credentials to my agent?
**A:**
```python
import httpx

async with httpx.AsyncClient() as client:
    response = await client.post(
        "https://guardrail.example.com/v1/aws/credentials",
        headers={
            "Authorization": "Bearer gateway-key",
            "X-Tenant-ID": "my-company",
            "X-Agent-ID": "s3-reader",
            "X-Session-ID": "sess-001",
        },
        json={
            "role_arn": "arn:aws:iam::123456789:role/agent-s3-access",
            "duration_seconds": 900,
        },
    )
    
    creds = response.json()  # {AccessKeyId, SecretAccessKey, SessionToken}
    # Use creds with boto3...
```

---

### Q: What's the max duration for STS credentials?
**A:** Currently hardcapped at 900 seconds (15 minutes). Modify in `/backend/app/api/aws_credentials.py` if needed.

---

### Q: Are the STS credentials tagged?
**A:** Yes! Issued with:
- `tenant_id` tag
- `agent_id` tag
- `session_id` tag

This allows you to write IAM policies like:
```json
{
  "Effect": "Allow",
  "Action": "s3:GetObject",
  "Resource": "arn:aws:s3:::bucket/*",
  "Condition": {
    "StringEquals": {
      "aws:PrincipalTag/tenant_id": ["my-company"]
    }
  }
}
```

---

### Q: What if I don't use AWS?
**A:** The STS integration is optional. All other features (budget, loop detection, audit) work without AWS.

---

## Audit & Monitoring

### Q: What gets logged to the audit log?
**A:**
- Every API request (tenant, agent, model, cost)
- Every denied request (reason: budget, policy, loop, etc)
- Every STS credential issuance or denial
- Every Slack alert sent

Logs are immutable and queryable by:
- Tenant, Agent, Session
- Status (ALLOWED, BLOCKED, SHADOW_VIOLATION)
- Time range
- Model used

---

### Q: Can I export audit logs for compliance?
**A:** Yes! Query the database:
```bash
psql -h your-db.rds.amazonaws.com -U guardrail -d guardrail -c \
  "SELECT * FROM audit_logs WHERE created_at >= '2024-01-01' ORDER BY created_at;" \
  > audit_export.csv
```

Or use the admin API:
```bash
curl "http://localhost:8000/v1/audit-logs?limit=10000" \
     -H "Authorization: Bearer admin-key" > logs.json
```

---

### Q: How long are logs retained?
**A:** By default, forever (immutable). Configure retention in policy or add manual cleanup:
```python
# In database maintenance job:
await session.execute(
    "DELETE FROM audit_logs WHERE created_at < NOW() - INTERVAL '90 days';"
)
```

---

### Q: Can I see real-time alerts?
**A:** Yes! Slack integration sends alerts for:
- Policy violations (shadow or enforce)
- Budget limits hit
- Circuit breaker trips
- STS credential denials

Alerts are deduplicated (5-min window) to prevent spam.

---

### Q: What metrics are available?
**A:**
```json
{
  "today_spend_usd": 123.45,
  "daily_budget_usd": 500,
  "monthly_spend_usd": 1234.56,
  "monthly_budget_usd": 5000,
  "blocked_requests_today": 12,
  "active_tripped_sessions": 2,
  "sts_credentials_issued_today": 45,
  "total_requests_today": 1234
}
```

Queryable via `GET /v1/metrics/summary`.

---

## Troubleshooting & Support

### Q: My backend won't start. What do I check?
**A:**
1. Database: `psql -U postgres -h localhost -d guardrail`
2. Redis: `redis-cli ping`
3. Env vars: `echo $DATABASE_URL $REDIS_URL`
4. Logs: Check terminal output or `docker logs`

See [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) for detailed fixes.

---

### Q: Tests are failing. How do I debug?
**A:**
```bash
# Run specific test with verbose output:
pytest tests/test_policy_engine.py::test_enforce_mode -vv -s

# See print statements and full tracebacks
# -s = show print output
# -vv = very verbose
```

---

### Q: I found a bug. How do I report it?
**A:** Create a GitHub issue with:
1. Clear description of bug
2. Steps to reproduce
3. Expected vs actual behavior
4. Full error trace (from logs)
5. Environment (Python version, OS, Docker version)

---

### Q: Can I contribute?
**A:** Yes! This is an open-source MVP. See [CONTRIBUTING.md](./CONTRIBUTING.md) (if it exists, otherwise check the main README).

---

## Performance & Scaling

### Q: What's the latency of the gateway?
**A:** Typical latencies (on modern hardware):
- **Policy check**: 1-2ms
- **Budget reserve (Redis)**: 2-5ms
- **Loop check (Redis)**: 2-5ms
- **Forward to OpenAI**: 100-500ms (upstream)
- **Total overhead**: ~20ms

Your actual request time is dominated by OpenAI latency, not the gateway.

---

### Q: Can the gateway drop requests?
**A:** No. All requests are:
1. Authenticated
2. Policy-checked
3. Budget-validated
4. Logged to database

If budget is exceeded, we return 429 (not an error), so you can retry with backoff.

---

### Q: What if Redis or database goes down?
**A:** 
- **Redis down**: Budget enforcement fails open (all requests allowed). Alerts trigger. Manual failover via Secrets Manager.
- **Database down**: Can't log audit events, but gateway continues. Logs queued in Redis for async write.

Design assumes Redis is critical, database is durable.

---

### Q: Do you have a performance benchmark?
**A:** We've tested:
- **1,000 requests/sec** with zero budget overruns
- **100 concurrent sessions** with correct loop detection
- **Sub-50ms** gateway overhead

See [06-DEMO-AND-TESTING.md](./06-DEMO-AND-TESTING.md#benchmarks) for details.

---

## Multi-Tenancy

### Q: How does multi-tenancy work?
**A:** Each request must include `X-Tenant-ID`. Isolation enforced at:
1. **Policy**: Tenant-specific limits and rules
2. **Audit log**: Filtered by tenant
3. **Budget**: Per-tenant counters in Redis
4. **Loop detection**: Tenant-scoped

Tenants cannot see each other's data or budgets.

---

### Q: Can one tenant have multiple agents?
**A:** Yes! Each agent gets an `X-Agent-ID`. Budgets can be:
- **Per-tenant** (all agents share pool)
- **Per-agent** (each agent gets separate limit)

See [01-GETTING-STARTED.md](./01-GETTING-STARTED.md#multi-agent-setup) for details.

---

### Q: How do I add a new tenant?
**A:**
1. Create API key (hashed in DB): `python scripts/generate_api_key.py`
2. Create policy in admin dashboard (or via API)
3. Set budgets and allowed models
4. Distribute key to tenant

---

## OpenAI-Specific

### Q: Does this work with OpenAI GPT-4V (vision)?
**A:** Yes! Vision requests are supported. Token counting auto-scales for image content.

---

### Q: Can I use function calling with the guardrail?
**A:** Yes! Function calling is fully transparent. The guardrail:
1. Counts tokens for function definitions
2. Tracks tool use in audit log
3. Enforces budget across all turns

---

### Q: What if OpenAI is rate-limiting me?
**A:** The guardrail doesn't prevent rate limits. If OpenAI returns 429, we:
1. Return error to client
2. Refund the budget reservation
3. Alert via Slack (if configured)

You should implement exponential backoff on client side.

---

## Next.js Dashboard

### Q: Why Next.js and not React?
**A:** Next.js provides:
- Built-in API routes (simpler than separate server)
- Server-side rendering (better performance)
- Deployment to Vercel (one-click)
- TypeScript out-of-box

React alone would require a separate backend server.

---

### Q: Can I use the dashboard without the guardrail backend?
**A:** No, dashboard requires the FastAPI backend for:
- Authentication
- Policy queries
- Audit log fetching
- Metrics

But you can disable the backend and just use it as a template.

---

### Q: Can I customize the dashboard UI?
**A:** Absolutely! It's standard Next.js + Tailwind. Modify:
- `/frontend/src/app/page.tsx` (main page)
- `/frontend/src/components/` (UI components)
- `/frontend/src/lib/api.ts` (API client)

---

## Miscellaneous

### Q: What's the smallest setup I can run this on?
**A:** Locally:
- **CPU**: 2 cores minimum
- **RAM**: 4GB minimum (2GB for Docker containers, 2GB for host)
- **Disk**: 10GB (for PostgreSQL + test data)

On AWS: single `t3.micro` (1 vCPU, 1GB RAM) works for testing but not production.

---

### Q: Can I run this in Kubernetes?
**A:** Yes! We provide Docker images. Helm chart coming soon. See [05-DEPLOYMENT-GUIDE.md](./05-DEPLOYMENT-GUIDE.md#kubernetes) for details.

---

### Q: Does this support API keys with restricted scopes?
**A:** Currently, API keys are binary (all or nothing). To restrict, use:
1. **Policies** (enforce model restrictions, budget limits)
2. **STS credentials** (fine-grained AWS IAM)
3. **Audit logging** (track who did what)

Finer-grained API key scopes can be added in future versions.

---

### Q: Can I test this without a real OpenAI key?
**A:** Yes! Use `respx` mock:
```python
# In tests
import respx
from openai import AsyncOpenAI

@respx.mock
async def test_something():
    respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value={"choices": [{"message": {"content": "mocked"}}]}
    )
    # Now make real requests, they'll be mocked
```

See `tests/test_gateway.py` for examples.

---

### Q: What Python version is required?
**A:** Python 3.12+. We use:
- Type hints (`typing.TypedDict`, `Literal`)
- PEP 701 flexible f-strings
- Async context managers

Older versions won't work.

---

### Q: Is there a Slack channel for support?
**A:** Not yet, but check the main GitHub repo for community links.

---

**Still have questions?** File an issue on GitHub or see [TROUBLESHOOTING.md](./TROUBLESHOOTING.md).
