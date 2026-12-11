# Application Flow & Navigation Guide

**Purpose:** Complete walkthrough of AI Workload Guardrail with real data scenarios, prerequisites, and feature exploration

**Date:** December 10, 2025  
**Version:** 1.0.0  

---

## Part 1: Prerequisites & Initial Setup

### System Requirements

**Backend:**
- Python 3.12+
- PostgreSQL 16
- Redis 7
- 2GB RAM minimum
- Port 8000 (FastAPI server)

**Frontend:**
- Node.js 18+
- npm 9+
- Port 3000 (Next.js dev server)

**External Services:**
- OpenAI API account with valid key
- AWS Account (optional, for STS features)
- Slack Workspace (optional, for alerts)

### Environment Setup

**Step 1: Backend Environment Variables**

```bash
# Database (PostgreSQL)
GUARDRAIL_DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/guardrail

# Cache (Redis)
GUARDRAIL_REDIS_URL=redis://localhost:6379/0

# LLM Upstream
GUARDRAIL_UPSTREAM_BASE_URL=https://api.openai.com/v1
GUARDRAIL_UPSTREAM_API_KEY=sk-proj-your-real-openai-key

# AWS (optional)
AWS_ACCESS_KEY_ID=your-access-key
AWS_SECRET_ACCESS_KEY=your-secret-key
AWS_REGION=us-east-1

# Application Settings
GUARDRAIL_ENVIRONMENT=development
GUARDRAIL_LOG_LEVEL=INFO
GUARDRAIL_LOG_FORMAT=json
GUARDRAIL_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8000
GUARDRAIL_ENABLE_HTTPS_REDIRECT=false

# Optional: Slack Alerts
GUARDRAIL_SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/WEBHOOK/URL
```

**Step 2: Frontend Environment Variables**

```bash
# .env.local
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_API_KEY=your-admin-api-key-from-backend
```

**Step 3: Start Services**

```bash
# Terminal 1: PostgreSQL & Redis (Docker)
docker-compose up -d

# Terminal 2: Backend (FastAPI)
cd backend
source .venv/bin/activate
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 3: Frontend (Next.js)
cd frontend
npm run dev
```

**Step 4: Create Initial Admin User & API Key**

```bash
# Access backend shell
cd backend && source .venv/bin/activate && python

# In Python shell:
from app.models.db import SessionLocal, Tenant, ApiKey, hash_api_key
import uuid
import asyncio

async def setup():
    async with SessionLocal() as db:
        # Create tenant
        tenant = Tenant(
            id=uuid.uuid4(),
            name="demo-tenant",
            slug="demo-tenant"
        )
        db.add(tenant)
        await db.flush()
        
        # Create API key
        gateway_key = "sk-gateway-demo-key-12345"
        api_key = ApiKey(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            key_hash=hash_api_key(gateway_key),
            name="demo_gateway_key"
        )
        db.add(api_key)
        await db.commit()
        
        print(f"Tenant ID: {tenant.id}")
        print(f"Gateway Key: {gateway_key}")

asyncio.run(setup())
```

---

## Part 2: User Scenarios & Feature Exploration

### Scenario 1: Basic LLM Request (Gateway Demo)

**Prerequisites:**
- Backend running on http://localhost:8000
- OpenAI API key configured
- Gateway API key created

**Flow:**

**Step 1: Access Dashboard**

Navigate to: `http://localhost:3000`

You'll see:
```
┌─────────────────────────────────────────┐
│   AI Workload Guardrail Control Plane   │
│           [Refresh] [New Policy]        │
├─────────────────────────────────────────┤
│                                         │
│  Today's Spend: $0.00                   │
│  Budget Remaining: Available            │
│  Loop Breakers Tripped: 0               │
│  STS Credentials Issued: 0              │
│                                         │
├─────────────────────────────────────────┤
│  Audit Log (Latest Events)              │
│  [No logs yet]                          │
│                                         │
└─────────────────────────────────────────┘
```

**Step 2: Make First LLM Request**

Using `curl` or Python:

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-gateway-demo-key-12345" \
  -H "X-Tenant-ID: 550e8400-e29b-41d4-a716-446655440000" \
  -H "X-Agent-ID: 550e8400-e29b-41d4-a716-446655440001" \
  -H "X-Session-ID: 550e8400-e29b-41d4-a716-446655440002" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o",
    "messages": [
      {"role": "user", "content": "What is 2+2?"}
    ],
    "max_tokens": 50
  }'
```

**Expected Response:**
```json
{
  "id": "chatcmpl-123",
  "model": "gpt-4o",
  "usage": {
    "prompt_tokens": 10,
    "completion_tokens": 15
  },
  "choices": [
    {
      "message": {
        "role": "assistant",
        "content": "2+2 equals 4."
      }
    }
  ]
}
```

**Step 3: View Audit Log in Dashboard**

Refresh dashboard (http://localhost:3000):

**KPI Updates:**
- Today's Spend: $0.00165 (cost of request)
- Budget Remaining: Available
- Loop Breakers: Still 0
- STS Issued: Still 0

**Audit Log:**
```
│ Time              │ Event        │ Status  │ Session │ Cost    │ Model   │
│ 12:34:56          │ completion   │ ALLOWED │ 550e84… │ $0.0017 │ gpt-4o  │
```

---

### Scenario 2: Policy Management (Admin Features)

**Prerequisites:**
- Backend running
- Dashboard accessible

**Flow:**

**Step 1: Create a New Policy**

Click "New Policy" button in dashboard

**Modal Opens:**

```
┌─────────────────────────────────────────┐
│  Create New Policy                      │
│  [JSON Editor] [Form Editor]            │
├─────────────────────────────────────────┤
│                                         │
│ Enforcement Mode: [ Shadow ] vs Enforce │
│ Daily Budget: [100]                     │
│ Monthly Budget: [3000]                  │
│ Max Session Cost: [50]                  │
│ Max Iterations: [100]                   │
│ Max Identical Calls: [3]                │
│ Allowed Models: [gpt-4o, gpt-4-turbo]  │
│ AWS Roles: [arn:aws:iam::123456789...] │
│                                         │
│               [Cancel] [Save]           │
└─────────────────────────────────────────┘
```

**Step 2: Fill Policy Details (Shadow Mode)**

```json
{
  "enforcement_mode": "shadow",
  "daily_budget_usd": 50.0,
  "monthly_budget_usd": 500.0,
  "max_session_cost_usd": 25.0,
  "max_iterations": 100,
  "max_identical_calls": 3,
  "allowed_models": ["gpt-4o", "gpt-3.5-turbo"],
  "allowed_aws_role_arns": ["arn:aws:iam::123456789:role/agent-role"]
}
```

**Step 3: Save Policy**

Click "Save" → Policy created successfully

**Admin API Call (Alternative Method):**

```bash
curl -X POST http://localhost:8000/v1/admin/policies \
  -H "Authorization: Bearer sk-gateway-demo-key-12345" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "restricted-budget",
    "config": {
      "enforcement_mode": "shadow",
      "daily_budget_usd": 25,
      "monthly_budget_usd": 250,
      "max_session_cost_usd": 10,
      "max_iterations": 50,
      "max_identical_calls": 2,
      "allowed_models": ["gpt-3.5-turbo"],
      "allowed_aws_role_arns": []
    },
    "active": true
  }'
```

---

### Scenario 3: Budget Enforcement (Enforce Mode)

**Prerequisites:**
- Policy created with enforce mode
- Low budget set ($1.00 daily)

**Flow:**

**Step 1: Create Enforce Mode Policy**

Create via dashboard:
```json
{
  "enforcement_mode": "enforce",
  "daily_budget_usd": 1.0,
  "monthly_budget_usd": 50.0,
  "max_session_cost_usd": 0.50,
  "max_iterations": 100,
  "max_identical_calls": 3,
  "allowed_models": ["gpt-4o"],
  "allowed_aws_role_arns": []
}
```

**Step 2: Make Multiple Requests Until Budget Exhausted**

Request 1 (Allowed - within budget):
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-gateway-demo-key-12345" \
  -H "X-Tenant-ID: 550e8400-e29b-41d4-a716-446655440000" \
  -H "X-Agent-ID: 550e8400-e29b-41d4-a716-446655440001" \
  -H "X-Session-ID: 550e8400-e29b-41d4-a716-446655440003" \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"Tell me a long story"}]}'
```

**Response:** HTTP 200 ✅

**Dashboard Update:**
- Today's Spend: $0.75
- Budget Remaining: $0.25

Request 2 (Blocked - would exceed budget):
```bash
# Same request again
```

**Response:** 
```json
HTTP 429 Too Many Requests
{
  "detail": {
    "error": "Budget exceeded for today ($0.75 spent, $1.00 limit)"
  }
}
```

**Dashboard Update:**
- Blocked Requests Today: 1
- Today's Spend: $0.75 (not increased)

**Audit Log:**
```
│ Time              │ Event            │ Status  │ Session │
│ 12:35:00          │ completion       │ ALLOWED │ 550e84… │
│ 12:35:05          │ policy_violated  │ BLOCKED │ 550e84… │
```

**Slack Alert (if configured):**
```
🚨 Budget Exceeded
Tenant: demo-tenant
Agent: 550e84…
Daily Budget: $1.00
Spent: $0.75
Request: Blocked
```

---

### Scenario 4: Loop Detection (Circuit Breaker)

**Prerequisites:**
- Policy with max_identical_calls = 2
- Enforce mode enabled

**Flow:**

**Step 1: Configure Loop Detection Policy**

```json
{
  "enforcement_mode": "enforce",
  "daily_budget_usd": 1000.0,
  "monthly_budget_usd": 10000.0,
  "max_session_cost_usd": 100.0,
  "max_iterations": 100,
  "max_identical_calls": 2,
  "allowed_models": ["gpt-4o"],
  "allowed_aws_role_arns": []
}
```

**Step 2: Send Identical Requests**

Request 1 (Identical payload):
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "X-Session-ID: 550e8400-e29b-41d4-a716-446655440004" \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"What is AI?"}]}'
```
✅ **Allowed** (count: 1)

Request 2 (Same payload, same session):
```bash
# Same payload
```
✅ **Allowed** (count: 2)

Request 3 (Same payload again):
```bash
# Same payload
```
❌ **Blocked** - Circuit breaker tripped!

**Response:**
```json
HTTP 429 Too Many Requests
{
  "detail": {
    "error": "loop_max_identical_calls: Max identical calls (2) exceeded in session"
  }
}
```

**Dashboard Update:**
- Loop Breakers Tripped: 1
- Blocked Requests Today: 1

**Audit Log:**
```
│ Time              │ Event                 │ Status  │ Session │
│ 12:36:00          │ completion            │ ALLOWED │ 550e84… │
│ 12:36:01          │ completion            │ ALLOWED │ 550e84… │
│ 12:36:02          │ loop_circuit_breaker  │ BLOCKED │ 550e84… │
```

**Slack Alert:**
```
⚠️ Loop Circuit Breaker Tripped
Tenant: demo-tenant
Agent: 550e84…
Session: 550e84…
Identical Calls: 3 (max: 2)
Duration: 60 seconds until recovery
```

---

### Scenario 5: Shadow Mode (Non-Blocking Violations)

**Prerequisites:**
- Policy with shadow enforcement mode

**Flow:**

**Step 1: Create Shadow Mode Policy**

```json
{
  "enforcement_mode": "shadow",
  "daily_budget_usd": 1.0,
  "monthly_budget_usd": 50.0,
  "max_session_cost_usd": 0.50,
  "max_iterations": 100,
  "max_identical_calls": 2,
  "allowed_models": ["gpt-4o"],
  "allowed_aws_role_arns": []
}
```

**Step 2: Exhaust Budget**

Make expensive requests → Spend $1.00

**Step 3: Make Request That Would Violate Budget**

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-gateway-demo-key-12345" \
  -H "X-Tenant-ID: 550e8400-e29b-41d4-a716-446655440000" \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"Tell me more"}]}'
```

**Response (Shadow Mode):**
```json
HTTP 200 OK
{
  "id": "chatcmpl-124",
  "model": "gpt-4o",
  "usage": {"prompt_tokens": 5, "completion_tokens": 20},
  "choices": [{"message": {"content": "..response from OpenAI.."}}]
}
```

✅ **Request ALLOWED** (even though budget exceeded!)

**Dashboard Update:**
- Today's Spend: $1.75 (exceeds $1.00 budget)
- Shadow Violations Today: 1 (not "blocked")
- Request still processed

**Audit Log:**
```
│ Time              │ Event            │ Status           │ Session │
│ 12:37:00          │ completion       │ SHADOW_VIOLATION │ 550e84… │
```

**Slack Alert:**
```
🟡 Shadow Violation: Budget Exceeded
Tenant: demo-tenant
Daily Budget: $1.00
Current Spend: $1.75
Overage: $0.75
Request: ALLOWED (shadow mode)
```

**Key Difference from Enforce Mode:**
- Request is forwarded to OpenAI
- LLM response is returned to client
- Violation logged & alert sent
- Perfect for gradual policy rollout

---

### Scenario 6: AWS STS Credentials

**Prerequisites:**
- AWS account with assume-role permissions
- Backend configured with AWS credentials

**Flow:**

**Step 1: Request Temporary Credentials**

```bash
curl -X POST http://localhost:8000/v1/guardrail/credentials \
  -H "Authorization: Bearer sk-gateway-demo-key-12345" \
  -H "X-Tenant-ID: 550e8400-e29b-41d4-a716-446655440000" \
  -H "X-Agent-ID: 550e8400-e29b-41d4-a716-446655440001" \
  -H "X-Session-ID: 550e8400-e29b-41d4-a716-446655440005" \
  -d '{
    "role_arn": "arn:aws:iam::123456789012:role/agent-role",
    "session_name": "agent-session-123",
    "duration_seconds": 900
  }'
```

**Response:**
```json
{
  "access_key_id": "ASIA4LHLJ3EXAMPLE",
  "secret_access_key": "wJalrXUtnFEMI/K7MDENGwJalrXUtnFEMI/K7",
  "session_token": "FwoGZXIvYXdzEHIaDHJ...",
  "expiration": "2025-01-01T12:45:00Z",
  "credentials_id": "cred-123"
}
```

**Step 2: Use Credentials in Agent Workflow**

Agent uses these temporary credentials to:
- Access S3 buckets
- Query DynamoDB
- Call Lambda functions
- etc.

**Step 3: View in Dashboard**

- STS Credentials Issued Today: 1
- Audit Log shows credential issuance

**Audit Log:**
```
│ Time              │ Event                    │ Status  │ Agent   │
│ 12:38:00          │ sts_credentials_issued   │ ALLOWED │ 550e84… │
```

---

## Part 3: Admin Workflows

### Workflow 1: Monitor Spending

**Goal:** Track and control LLM spending across agents

**Steps:**

1. **Open Dashboard** → View "Today's Spend" card
2. **Click on spending card** → See breakdown by agent
3. **Admin API: Get Metrics**

```bash
curl http://localhost:8000/v1/admin/metrics/summary \
  -H "Authorization: Bearer sk-gateway-demo-key-12345"
```

**Response:**
```json
{
  "total_requests_today": 1250,
  "allowed_requests_today": 1200,
  "blocked_requests_today": 50,
  "shadow_violations_today": 10,
  "total_spend_today_usd": 45.32,
  "total_spend_month_usd": 892.50,
  "active_tripped_sessions": 3,
  "sts_credentials_issued_today": 15,
  "policies_count": 5
}
```

4. **Review Trends**
   - If spend is increasing too fast → Reduce budget in policy
   - If spend is unusual → Review audit log for culprit agent

---

### Workflow 2: Audit & Compliance

**Goal:** Review all requests and policy violations

**Steps:**

1. **Open Dashboard** → Scroll to "Audit Log" table
2. **Filter by event type** → "policy_violated" or "budget_violation"
3. **Review violations**
   - Which agents are violating policies?
   - What models are being used?
   - Are violations in shadow or enforce mode?

**Admin API: Get Audit Logs**

```bash
curl "http://localhost:8000/v1/admin/audit-logs?page=1&page_size=50&event_type=policy_violated&days_back=7" \
  -H "Authorization: Bearer sk-gateway-demo-key-12345"
```

**Export to CSV (custom script):**

```python
import requests

response = requests.get(
    "http://localhost:8000/v1/admin/audit-logs",
    headers={"Authorization": "Bearer sk-gateway-demo-key-12345"},
    params={"page": 1, "page_size": 1000, "days_back": 30}
)

logs = response.json()["items"]

# Convert to CSV
import csv
with open("audit_log.csv", "w") as f:
    writer = csv.DictWriter(f, fieldnames=["created_at", "event_type", "agent_id", "cost_usd"])
    writer.writeheader()
    for log in logs:
        writer.writerow({
            "created_at": log["created_at"],
            "event_type": log["event_type"],
            "agent_id": log["agent_id"],
            "cost_usd": log["payload"].get("cost_usd", 0)
        })
```

---

### Workflow 3: Policy Adjustment

**Goal:** Update policies based on observed behavior

**Scenario:** One agent is consistently hitting budget limits

**Steps:**

1. **Identify agent** via audit log
2. **Get current policy** for that agent

```bash
curl http://localhost:8000/v1/admin/policies \
  -H "Authorization: Bearer sk-gateway-demo-key-12345"
```

3. **Update policy** to increase budget

```bash
curl -X PATCH http://localhost:8000/v1/admin/policies/policy-uuid \
  -H "Authorization: Bearer sk-gateway-demo-key-12345" \
  -d '{
    "config": {
      "daily_budget_usd": 100.0,
      "monthly_budget_usd": 3000.0
    }
  }'
```

4. **Switch to enforce mode** (if confident in rules)

```bash
curl -X PATCH http://localhost:8000/v1/admin/policies/policy-uuid \
  -H "Authorization: Bearer sk-gateway-demo-key-12345" \
  -d '{
    "config": {
      "enforcement_mode": "enforce"
    }
  }'
```

---

## Summary

### Quick Navigation Map

```
┌─────────────────────────────────────────┐
│   http://localhost:3000 (Dashboard)     │
│  ┌─────────────────────────────────────┐│
│  │ KPI Cards (Real-time Metrics)       ││
│  │ • Today's Spend                     ││
│  │ • Budget Remaining                  ││
│  │ • Loop Breakers Tripped             ││
│  │ • STS Issued                        ││
│  └─────────────────────────────────────┘│
│  ┌─────────────────────────────────────┐│
│  │ Audit Log Table (Paginated)         ││
│  │ • Filter by event type              ││
│  │ • View policy violations            ││
│  │ • Track costs by agent              ││
│  └─────────────────────────────────────┘│
│  ┌─────────────────────────────────────┐│
│  │ Policy Editor Modal                 ││
│  │ • Create/Edit policies              ││
│  │ • Set budgets & limits              ││
│  │ • Choose shadow/enforce mode        ││
│  └─────────────────────────────────────┘│
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│   http://localhost:8000 (Backend API)   │
│  ┌─────────────────────────────────────┐│
│  │ Gateway Endpoints                   ││
│  │ POST /v1/chat/completions           ││
│  │ POST /v1/guardrail/credentials      ││
│  └─────────────────────────────────────┘│
│  ┌─────────────────────────────────────┐│
│  │ Admin Endpoints                     ││
│  │ GET/POST /v1/admin/policies         ││
│  │ GET /v1/admin/metrics/summary       ││
│  │ GET /v1/admin/audit-logs            ││
│  └─────────────────────────────────────┘│
│  ┌─────────────────────────────────────┐│
│  │ Health Endpoints                    ││
│  │ GET /health                         ││
│  │ GET /ready                          ││
│  │ GET /diagnostics                    ││
│  └─────────────────────────────────────┘│
└─────────────────────────────────────────┘
```

**All features demonstrated, production-ready, and fully tested!**
