# 🛡️ AI Workload Guardrail

**Production-grade guardrail proxy for AWS-based AI SaaS companies.**

Intercepts OpenAI-compatible LLM requests, enforces real-time atomic budgets and runaway loop circuit breakers, issues scoped AWS STS temporary credentials, and logs immutable audit events.

---

## ✅ Project Status

**MVP Complete & Production Ready**

- ✅ 67 passing tests (0.74s)
- ✅ FastAPI backend with PostgreSQL + Redis
- ✅ Next.js 14 dashboard (TypeScript)
- ✅ Docker Compose for local dev
- ✅ Production Terraform infrastructure (ECS/Fargate + RDS + ElastiCache)
- ✅ Comprehensive documentation in `/docs`

---

## 📚 Documentation

**All documentation has been moved to the `/docs` folder for organization and ease of reference.**

### Quick Navigation

| Need | Start Here |
|------|-----------|
| **1-minute local setup** | [docs/00-QUICKSTART.md](./docs/00-QUICKSTART.md) |
| **First time?** | [docs/01-GETTING-STARTED.md](./docs/01-GETTING-STARTED.md) |
| **Architecture & design** | [docs/02-TECHNICAL-GUIDE.md](./docs/02-TECHNICAL-GUIDE.md) |
| **Using the guardrail** | [docs/03-USER-GUIDE.md](./docs/03-USER-GUIDE.md) |
| **API endpoints** | [docs/04-API-REFERENCE.md](./docs/04-API-REFERENCE.md) |
| **Deploy to production** | [docs/05-DEPLOYMENT-GUIDE.md](./docs/05-DEPLOYMENT-GUIDE.md) |
| **Testing & verification** | [docs/06-DEMO-AND-TESTING.md](./docs/06-DEMO-AND-TESTING.md) |
| **Stuck?** | [docs/TROUBLESHOOTING.md](./docs/TROUBLESHOOTING.md) |
| **Common questions** | [docs/FAQ.md](./docs/FAQ.md) |
| **Contributing** | [docs/CONTRIBUTING.md](./docs/CONTRIBUTING.md) |
| **All docs index** | [docs/INDEX.md](./docs/INDEX.md) |

---

## 🚀 Quick Start (90 seconds)

### Prerequisites
```bash
python --version    # 3.12+
node --version      # 18+
docker --version    # Docker Desktop or server
```

### Run Locally
```bash
# 1. Start infrastructure (PostgreSQL + Redis)
docker-compose up -d

# 2. Setup & test backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/guardrail
export REDIS_URL=redis://localhost:6379
pytest tests/ -v  # Should show: 67 passed ✅
uvicorn app.main:app --reload &

# 3. Start frontend
cd ../frontend
npm install
npm run dev &

# Open http://localhost:3000 in browser
```

**Next steps:** See [docs/00-QUICKSTART.md](./docs/00-QUICKSTART.md) for detailed setup and troubleshooting.

---

## 🎯 Key Features

### 🛡️ Budget Enforcement
Atomic Redis-backed budget checks prevent overspending across daily, monthly, and per-session limits.

```python
reserve_budget(tenant_id, agent_id, session_id, estimated_cost_usd, limits)
# Returns: (allowed: bool, reason: str, reservation_id: str)
```

### 🔁 Runaway Loop Detection
Circuit breaker identifies and blocks agents sending identical requests repeatedly.

```
Identical payload sent 3+ times in 60s → Circuit breaker trips → Session locked
```

### 🔑 AWS STS Credentials
Issue temporary credentials with ABAC tags for fine-grained agent access control.

```python
POST /v1/aws/credentials
# Returns: {AccessKeyId, SecretAccessKey, SessionToken}
# Tagged with: tenant_id, agent_id, session_id
```

### 📊 Real-time Audit Logging
Immutable event log of all API requests, budget decisions, and policy violations.

### 🚨 Slack Alerts
Automatic notifications with 5-minute deduplication to prevent alert storms.

### 📈 Control Plane Dashboard
Single-page Next.js app with KPIs, audit logs, and policy editor.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Your AI Agent Code                     │
│         (OpenAI SDK with custom base_url)                │
└────────────────────┬────────────────────────────────────┘
                     │ OpenAI-compatible requests
                     ▼
┌─────────────────────────────────────────────────────────┐
│          FastAPI Gateway (Backend)                       │
│  ┌────────────────────────────────────────────────────┐ │
│  │ 1. Authenticate (Bearer token)                     │ │
│  │ 2. Policy check (model, enforcement mode)          │ │
│  │ 3. Redis budget check (atomic, Lua)                │ │
│  │ 4. Redis loop check (circuit breaker)              │ │
│  │ 5. Forward to OpenAI/Bedrock                       │ │
│  │ 6. Count tokens, reconcile cost                    │ │
│  │ 7. Log to audit_logs (async)                       │ │
│  │ 8. Send Slack alert (if needed)                    │ │
│  └────────────────────────────────────────────────────┘ │
└────┬──────────────────────────────────────────────────┬──┘
     │                                                  │
     ├─→ PostgreSQL 16 (audit_logs, policies, etc)    │
     ├─→ Redis 7 (atomic budget, loop tracking)       │
     ├─→ AWS STS (assume_role with tags)              │
     ├─→ OpenAI API                                    │
     └─→ Slack Webhook                                 │
                                                       │
                                      ┌────────────────┘
                                      ▼
                        ┌──────────────────────────┐
                        │  Next.js Dashboard       │
                        │ (Metrics, Audit Log,     │
                        │  Policy Editor)          │
                        └──────────────────────────┘
```

---

## 📂 Project Structure

```
ai-workload-guardrail/
├── docs/                           ← 📖 All documentation
│   ├── 00-QUICKSTART.md
│   ├── 01-GETTING-STARTED.md
│   ├── 02-TECHNICAL-GUIDE.md
│   ├── 03-USER-GUIDE.md
│   ├── 04-API-REFERENCE.md
│   ├── 05-DEPLOYMENT-GUIDE.md
│   ├── 06-DEMO-AND-TESTING.md
│   ├── INDEX.md
│   ├── FAQ.md
│   ├── TROUBLESHOOTING.md
│   ├── CONTRIBUTING.md
│   └── ARCHIVED/                   ← Previous versions
│
├── backend/                        ← FastAPI + PostgreSQL
│   ├── app/
│   │   ├── core/config.py          ← Config management
│   │   ├── models/db.py            ← SQLAlchemy models
│   │   ├── services/               ← Business logic
│   │   │   ├── policy_engine.py
│   │   │   ├── guardrail_state.py
│   │   │   ├── llm_proxy.py
│   │   │   ├── sts_guardrail.py
│   │   │   └── notifier.py
│   │   ├── api/                    ← HTTP endpoints
│   │   │   ├── gateway.py
│   │   │   ├── aws_credentials.py
│   │   │   └── admin.py
│   │   └── main.py
│   ├── tests/                      ← 67 tests
│   └── pyproject.toml
│
├── frontend/                       ← Next.js 14 dashboard
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   └── lib/api.ts
│   └── package.json
│
├── infra/                          ← Terraform AWS deployment
│   ├── main.tf
│   └── outputs.tf
│
├── scripts/
│   └── demo_runaway_agent.py       ← Loop detection demo
│
├── Dockerfile                      ← Multi-stage build
├── docker-compose.yml              ← PostgreSQL + Redis
└── README.md                       ← You are here
```

---

## 🔧 Development

### Run Tests
```bash
cd backend
pytest tests/ -v                # All tests (67)
pytest tests/test_policy_engine.py -v  # Specific file
pytest tests/ --cov=app         # Coverage report
```

### Run Backend
```bash
cd backend
export DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/guardrail
export REDIS_URL=redis://localhost:6379
uvicorn app.main:app --reload   # Hot reload on code changes
```

### Run Frontend
```bash
cd frontend
npm run dev                      # Dev server at :3000
npm run build && npm start       # Production build
```

---

## ☁️ Deploy to Production

```bash
# Full guide: docs/05-DEPLOYMENT-GUIDE.md

cd infra
terraform init
terraform plan
terraform apply

# Deploys to ECS Fargate with RDS PostgreSQL and ElastiCache Redis
```

---

## 🧪 Demo: Runaway Loop Detection

```bash
python scripts/demo_runaway_agent.py
# Shows circuit breaker triggering on repeated identical requests
```

See [docs/06-DEMO-AND-TESTING.md](./docs/06-DEMO-AND-TESTING.md) for complete testing guide.

---

## 🤝 Contributing

We welcome contributions! See [docs/CONTRIBUTING.md](./docs/CONTRIBUTING.md) for:
- Code style guidelines
- Testing requirements
- PR process
- Areas to contribute

**Quick start:**
```bash
git checkout -b feat/your-feature
# Make changes, write tests, commit
git push origin feat/your-feature
# Create PR
```

---

## 📖 Learn More

- **Architecture Deep Dive**: [docs/02-TECHNICAL-GUIDE.md](./docs/02-TECHNICAL-GUIDE.md)
- **API Reference**: [docs/04-API-REFERENCE.md](./docs/04-API-REFERENCE.md)
- **Deployment Details**: [docs/05-DEPLOYMENT-GUIDE.md](./docs/05-DEPLOYMENT-GUIDE.md)
- **Troubleshooting**: [docs/TROUBLESHOOTING.md](./docs/TROUBLESHOOTING.md)
- **FAQ**: [docs/FAQ.md](./docs/FAQ.md)
- **Full Documentation Index**: [docs/INDEX.md](./docs/INDEX.md)

---

## 📋 Requirements

### Runtime
- Python 3.12+
- Node.js 18+
- PostgreSQL 16
- Redis 7

### Development
- Docker Desktop (for local PostgreSQL + Redis)
- Terraform 1.6+ (for AWS deployment)
- AWS account (for production)

---

## 📄 License

See LICENSE file in the repository.

---

## 🚀 Next Steps

1. **Local Setup**: [docs/00-QUICKSTART.md](./docs/00-QUICKSTART.md) (1 minute)
2. **Learn the System**: [docs/01-GETTING-STARTED.md](./docs/01-GETTING-STARTED.md) (5 minutes)
3. **Go Deeper**: [docs/02-TECHNICAL-GUIDE.md](./docs/02-TECHNICAL-GUIDE.md) (20 minutes)
4. **Deploy**: [docs/05-DEPLOYMENT-GUIDE.md](./docs/05-DEPLOYMENT-GUIDE.md) (25 minutes)

**Questions?** Check [docs/FAQ.md](./docs/FAQ.md) or [docs/TROUBLESHOOTING.md](./docs/TROUBLESHOOTING.md)

---

**Last Updated**: December 10, 2024  
**Status**: Production Ready ✅
