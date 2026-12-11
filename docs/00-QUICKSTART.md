# 00 - Quick Start Guide

**Get the guardrail running locally in 1 minute.**

---

## ⚡ 1-Minute Setup

### Prerequisites
```bash
python --version    # 3.12+
node --version      # 18+
docker --version    # Docker Desktop or server
```

### Step 1: Start Infrastructure (10 seconds)
```bash
docker-compose up -d
# Starts PostgreSQL 16 and Redis 7
```

### Step 2: Setup Backend (30 seconds)
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -e ".[dev]"
```

### Step 3: Verify Installation (10 seconds)
```bash
pytest tests/ -v
# Expected output: 67 passed in 0.74s ✅
```

### Step 4: Start Backend (5 seconds)
```bash
export DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/guardrail
export REDIS_URL=redis://localhost:6379
uvicorn app.main:app --reload &
# Running at http://localhost:8000
```

### Step 5: Start Frontend (5 seconds)
```bash
cd ../frontend
npm install
npm run dev &
# Running at http://localhost:3000
```

### Done! ✅

- **Backend API**: http://localhost:8000
- **Dashboard**: http://localhost:3000
- **Health Check**: `curl http://localhost:8000/health`

---

## 🧪 Quick Test

### Test OpenAI SDK Integration
```python
# In Python interpreter or script
from openai import AsyncOpenAI

client = AsyncOpenAI(
    api_key="demo-gateway-key-12345",
    base_url="http://localhost:8000/v1",
)

client.default_headers.update({
    "X-Tenant-ID": "demo-tenant",
    "X-Agent-ID": "demo-agent",
    "X-Session-ID": "session-001",
})

# Note: Will fail with 401 unless you configure OpenAI key
# See 03-USER-GUIDE.md for full setup
```

### Test Loop Detection Demo
```bash
# Terminal 1: Make sure backend is running (from step 4)
# Terminal 2:
cd scripts
python demo_runaway_agent.py
# Shows circuit breaker activating on repeated identical requests
```

---

## 🛠️ Common Commands

### View Logs
```bash
# Backend logs (if running in foreground)
# Just check terminal

# Or if running in background:
docker logs -f container_name

# Database logs
docker logs -f postgres
# Cache logs
docker logs -f redis
```

### Stop Everything
```bash
# Stop backend & frontend (Ctrl+C in their terminals)
# Stop infrastructure
docker-compose down

# Or stop specific container
docker stop postgres
docker stop redis
```

### Reset Database
```bash
# Remove all data
docker-compose down -v

# Restart
docker-compose up -d
```

### Run Specific Tests
```bash
cd backend

# Policy engine tests (10 tests)
pytest tests/test_policy_engine.py -v

# Budget enforcement tests (25 tests, concurrency)
pytest tests/test_guardrail_state.py -v

# Gateway tests (15 tests)
pytest tests/test_gateway.py -v

# STS tests (7 tests)
pytest tests/test_sts_guardrail.py -v

# Admin API tests (7 tests)
pytest tests/test_admin.py -v

# Slack notifier tests (9 tests)
pytest tests/test_notifier.py -v
```

### Check Coverage
```bash
cd backend
pytest tests/ --cov=app --cov-report=html
# Open htmlcov/index.html in browser
```

---

## 🔧 Troubleshooting

### "Connection refused" on PostgreSQL
```bash
# Check if container is running
docker ps | grep postgres

# Restart
docker-compose down
docker-compose up -d
```

### "Redis connection failed"
```bash
# Check Redis is running
docker ps | grep redis

# Test connection
redis-cli ping  # Should return PONG
```

### "Port already in use"
```bash
# Find what's using port 8000
lsof -i :8000

# Or change port in uvicorn command
uvicorn app.main:app --reload --port 8001
```

### "Module not found" error
```bash
# Reinstall dependencies
cd backend
pip install -e ".[dev]" --force-reinstall
```

### Frontend won't start
```bash
# Clear cache and reinstall
cd frontend
rm -rf node_modules .next
npm install
npm run dev
```

---

## 📖 Next Steps

After local setup works:

1. **Learn how to use it**: See [01-GETTING-STARTED.md](./01-GETTING-STARTED.md)
2. **Deep dive architecture**: See [02-TECHNICAL-GUIDE.md](./02-TECHNICAL-GUIDE.md)
3. **Deploy to AWS**: See [05-DEPLOYMENT-GUIDE.md](./05-DEPLOYMENT-GUIDE.md)
4. **Test thoroughly**: See [06-DEMO-AND-TESTING.md](./06-DEMO-AND-TESTING.md)

---

## ⏱️ Timing

- Prerequisites check: 1 min
- Infrastructure startup: 10 sec
- Backend install: 30 sec
- Tests run: 10 sec
- Backend startup: 5 sec
- Frontend startup: 5 sec

**Total: ~2 minutes** (first time, with downloads)

---

**Stuck?** See [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) or [FAQ.md](./FAQ.md)
