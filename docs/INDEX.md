# AI Workload Guardrail - Documentation Index

**Complete production-grade guardrail proxy for AWS-based AI SaaS companies.**

---

## 📚 Documentation Structure

### Quick Reference
- **[00-QUICKSTART.md](./00-QUICKSTART.md)** - 1-minute local setup guide
- **[FAQ.md](./FAQ.md)** - Frequently asked questions

### Core Documentation
- **[TROUBLESHOOTING.md](./TROUBLESHOOTING.md)** - Comprehensive issue diagnosis and fixes
- **[CONTRIBUTING.md](./CONTRIBUTING.md)** - How to contribute to the project
- **[INDEX.md](./INDEX.md)** - This file (navigation hub)

### Additional Resources

For complete documentation including technical guides, deployment instructions, and API references, please see **[docs/ARCHIVED](./ARCHIVED/)** folder which contains:
- 01-GETTING-STARTED.md - Project overview & features
- 02-TECHNICAL-GUIDE.md - Architecture & implementation details
- 03-USER-GUIDE.md - How to use the guardrail
- 04-API-REFERENCE.md - Complete API endpoint documentation
- 05-DEPLOYMENT-GUIDE.md - AWS production deployment
- 06-DEMO-AND-TESTING.md - Testing & verification guides

---

## 🎯 Choose Your Path

### 👤 I'm new to this project
1. Start: [00-QUICKSTART.md](./00-QUICKSTART.md) (1 min)
2. Learn: [FAQ.md](./FAQ.md) (15 min)
3. Troubleshoot: [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) if needed

### 👨‍💻 I need comprehensive technical documentation
See the [ARCHIVED](./ARCHIVED/) folder for:
- Architecture deep dives
- Complete API reference
- Production deployment guides
- Full testing & verification guides

### 🤝 I want to contribute
1. Read: [CONTRIBUTING.md](./CONTRIBUTING.md) (15 min)
2. Setup: [00-QUICKSTART.md](./00-QUICKSTART.md) (1 min)
3. Make changes and submit PR

### 🆘 I need help
1. Check: [TROUBLESHOOTING.md](./TROUBLESHOOTING.md)
2. Ask: [FAQ.md](./FAQ.md)
3. Review: Error sections in TROUBLESHOOTING

---

## 📋 Document Overview

| Document | Location | Purpose | Read Time |
|----------|----------|---------|-----------|
| 00-QUICKSTART.md | Active | Local development setup | 1 min |
| TROUBLESHOOTING.md | Active | Common issues & solutions | 15 min |
| FAQ.md | Active | Frequently asked questions | 15 min |
| CONTRIBUTING.md | Active | How to contribute | 15 min |
| 01-GETTING-STARTED.md | ARCHIVED | Project overview & features | 5 min |
| 02-TECHNICAL-GUIDE.md | ARCHIVED | Architecture & implementation | 20 min |
| 03-USER-GUIDE.md | ARCHIVED | Using the guardrail | 15 min |
| 04-API-REFERENCE.md | ARCHIVED | API endpoints & examples | 20 min |
| 05-DEPLOYMENT-GUIDE.md | ARCHIVED | Production deployment | 25 min |
| 06-DEMO-AND-TESTING.md | ARCHIVED | Testing & verification | 15 min |

---

## 🎓 Key Concepts

### Quick Reference
- **Budget Enforcement**: Atomic checks prevent overspending (daily/monthly/session limits)
- **Loop Detection**: Circuit breaker identifies and blocks runaway agents
- **Multi-Tenancy**: Tenant/agent/session isolation with header-driven context
- **Shadow Mode**: Policy violations logged but requests allowed (testing mode)
- **OpenAI Compatible**: Drop-in replacement for OpenAI API base_url
- **AWS STS**: Temporary credentials with ABAC tags (tenant_id, agent_id, session_id)

### Technology Stack
- **Backend**: Python 3.12+, FastAPI, SQLAlchemy async, Pydantic v2
- **Database**: PostgreSQL 16 (audit logs)
- **Cache**: Redis 7 (atomic budget management via Lua)
- **Cloud**: AWS ECS Fargate, RDS Aurora, ElastiCache, ALB
- **Frontend**: Next.js 14, TypeScript, Tailwind CSS (dashboard)
- **Testing**: pytest (67 tests, 0.74s runtime)

---

## ✅ Project Status

**MVP Complete & Production Ready** ✅

- Backend: 2,130 LOC, 67 tests passing
- Frontend: 1,200 LOC, Next.js 14 dashboard
- Tests: All passing (0.74s runtime)
- Deployment: Terraform infrastructure included
- Documentation: Comprehensive guides in `/docs` (consolidated, no duplicates)

---

## 🚀 Quick Links

### Setup & Testing
```bash
# Local development (1 minute)
docker-compose up -d
cd backend && pytest tests/ -v
cd ../frontend && npm run dev
```

### Production Deployment
```bash
# See 05-DEPLOYMENT-GUIDE.md for detailed steps
cd infra
terraform init
terraform plan
terraform apply
```

### Demo Loop Detection
```bash
# See 06-DEMO-AND-TESTING.md
python scripts/demo_runaway_agent.py
```

---

## 📂 Project Structure

```
ai-workload-guardrail/
├── docs/                        ← You are here
│   ├── 00-QUICKSTART.md
│   ├── 01-GETTING-STARTED.md
│   ├── 02-TECHNICAL-GUIDE.md
│   ├── 03-USER-GUIDE.md
│   ├── 04-API-REFERENCE.md
│   ├── 05-DEPLOYMENT-GUIDE.md
│   ├── 06-DEMO-AND-TESTING.md
│   ├── TROUBLESHOOTING.md
│   ├── FAQ.md
│   └── INDEX.md                 ← You are reading this
│
├── backend/                     ← FastAPI + PostgreSQL
│   ├── app/
│   │   ├── core/config.py      ← Pydantic settings
│   │   ├── models/db.py        ← SQLAlchemy models
│   │   ├── services/           ← Policy, budget, LLM proxy
│   │   ├── api/                ← Gateway, STS, admin endpoints
│   │   └── main.py             ← FastAPI app
│   ├── tests/                  ← 67 tests
│   └── pyproject.toml
│
├── frontend/                    ← Next.js 14 dashboard
│   ├── src/
│   │   ├── app/
│   │   ├── components/         ← KPI cards, audit log, policy editor
│   │   └── lib/api.ts          ← Typed API client
│   └── package.json
│
├── infra/                       ← Terraform AWS deployment
│   ├── main.tf                 ← ECS, RDS, Redis, ALB, IAM
│   ├── outputs.tf
│   └── DEPLOYMENT.md           ← Terraform reference
│
├── scripts/                     ← Utilities
│   └── demo_runaway_agent.py   ← Loop detection demo
│
├── Dockerfile                   ← Multi-stage build
├── docker-compose.yml          ← PostgreSQL 16 + Redis 7
└── README.md                   ← Legacy (see docs/ instead)
```

---

## 💡 Tips

**Before you start:**
- Ensure Python 3.12+ and Node 18+ are installed
- Docker required for PostgreSQL and Redis
- AWS account needed for production deployment

**Common tasks:**
- Setting up locally: See [00-QUICKSTART.md](./00-QUICKSTART.md)
- Deploying to AWS: See [05-DEPLOYMENT-GUIDE.md](./05-DEPLOYMENT-GUIDE.md)
- Testing loop detection: See [06-DEMO-AND-TESTING.md](./06-DEMO-AND-TESTING.md)
- Integrating with OpenAI SDK: See [03-USER-GUIDE.md](./03-USER-GUIDE.md)

**Stuck?**
- Check [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) for common issues
- Review [FAQ.md](./FAQ.md) for common questions

---

**Last Updated**: December 10, 2024  
**Status**: Production Ready ✅  
**Next**: Choose a path above and start reading!
