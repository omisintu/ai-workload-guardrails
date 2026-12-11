# PRODUCTION MIGRATION CHECKLIST

**Replace all dummy code/data with actual production values**

---

## 🔴 CRITICAL ITEMS (Must Fix Before Production)

### Backend Configuration

#### 1. Database URL (config.py)
**Current (Dummy):**
```python
database_url: str = "postgresql+asyncpg://guardrail:guardrail@localhost:5432/guardrail"
```

**Replace With:**
```python
database_url: str = Field(default="", description="PostgreSQL async connection URL")
# In production, set env var: DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/db
```

**When:** Before AWS deployment
**Where:** `backend/app/core/config.py` line 9
**How:** Use AWS Secrets Manager or environment variable

---

#### 2. Redis URL (config.py)
**Current (Dummy):**
```python
redis_url: str = "redis://localhost:6379/0"
```

**Replace With:**
```python
redis_url: str = Field(default="", description="Redis connection URL")
# In production: REDIS_URL=redis://:password@elasticache-host:6379/0
```

**When:** Before AWS deployment
**Where:** `backend/app/core/config.py` line 10
**How:** Use ElastiCache endpoint or managed Redis

---

#### 3. Upstream API Key (config.py)
**Current (Dummy):**
```python
upstream_api_key: str = ""
```

**Replace With:**
```python
upstream_api_key: str = Field(default="", description="OpenAI/Bedrock API key")
# NEVER hardcode. Set: UPSTREAM_API_KEY=sk-...
```

**When:** At deployment time
**Where:** `backend/app/core/config.py` line 11
**How:** 
- AWS Secrets Manager (recommended)
- Environment variable
- HashiCorp Vault

---

#### 4. Slack Webhook URL (config.py)
**Current (Dummy):**
```python
slack_webhook_url: str = ""
```

**Replace With:**
```python
slack_webhook_url: str = Field(default="", description="Slack incoming webhook URL")
# Set: SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
```

**When:** When alerts configured
**Where:** `backend/app/core/config.py` line 14
**How:** AWS Secrets Manager

---

### Frontend Configuration

#### 5. API Key Fallback (api.ts)
**Current (Dummy):**
```typescript
const API_KEY = process.env.NEXT_PUBLIC_API_KEY || 'demo-key';
```

**Replace With:**
```typescript
const API_KEY = process.env.NEXT_PUBLIC_API_KEY || '';

if (!API_KEY) {
  throw new Error('NEXT_PUBLIC_API_KEY environment variable is required');
}
```

**When:** Before deployment
**Where:** `frontend/src/lib/api.ts` line 4
**How:** Require explicit configuration, fail fast if missing

---

#### 6. API Base URL Fallback (api.ts)
**Current (Dummy):**
```typescript
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
```

**Replace With:**
```typescript
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || '';

if (!API_BASE_URL) {
  throw new Error('NEXT_PUBLIC_API_URL environment variable is required');
}
```

**When:** Before deployment
**Where:** `frontend/src/lib/api.ts` line 3
**How:** Require explicit configuration

---

### Infrastructure

#### 7. Database Password (docker-compose.yml)
**Current (Dummy):**
```yaml
environment:
  POSTGRES_PASSWORD: postgres
  POSTGRES_DB: guardrail
```

**Replace With:**
```yaml
# Use secrets for production
environment:
  POSTGRES_PASSWORD: ${DB_PASSWORD}  # From env or secrets file
  POSTGRES_DB: ${DB_NAME:-guardrail}
```

**When:** At deployment
**Where:** `docker-compose.yml`
**How:** Use `.env` file or AWS Secrets Manager

---

#### 8. AWS Region Hardcode (config.py)
**Current (Dummy):**
```python
aws_region: str = "us-east-1"
```

**Replace With:**
```python
aws_region: str = Field(default="us-east-1", description="AWS region")
# Allow override: AWS_REGION=us-west-2
```

**When:** Before deployment
**Where:** `backend/app/core/config.py` line 12
**How:** Environment variable with default

---

---

## 🟡 MEDIUM PRIORITY (Should Fix Before Production)

### Backend Code Hardcodes

#### 9. Upstream Base URL (config.py)
**Current:**
```python
upstream_base_url: str = "https://api.openai.com/v1"
```

**Should Support:**
```python
upstream_base_url: str = Field(
    default="https://api.openai.com/v1",
    description="OpenAI-compatible API base URL"
)
# Allow: UPSTREAM_BASE_URL=https://api.anthropic.com/v1 for Bedrock
```

**When:** When supporting multiple providers
**Where:** `backend/app/core/config.py` line 11

---

#### 10. Loop Detection TTL (config.py)
**Current:**
```python
loop_ttl_seconds: int = 60
```

**Should Be:**
```python
loop_ttl_seconds: int = Field(
    default=60,
    ge=10,
    le=3600,
    description="Circuit breaker TTL in seconds"
)
# Allow: LOOP_TTL_SECONDS=120
```

**When:** When fine-tuning needed
**Where:** `backend/app/core/config.py` line 15

---

#### 11. Max Identical Calls (config.py)
**Current:**
```python
max_identical_calls: int = 3
```

**Should Be:**
```python
max_identical_calls: int = Field(
    default=3,
    ge=1,
    le=100,
    description="Max identical calls before circuit break"
)
# Allow: MAX_IDENTICAL_CALLS=5
```

**When:** When fine-tuning needed
**Where:** `backend/app/core/config.py` line 16

---

#### 12. STS Session TTL (config.py)
**Current:**
```python
sts_session_ttl_seconds: int = 900
```

**Should Be Configurable:**
```python
sts_session_ttl_seconds: int = Field(
    default=900,
    ge=300,
    le=3600,
    description="AWS STS session TTL in seconds (5-60 min)"
)
# Allow: STS_SESSION_TTL_SECONDS=1800
```

**When:** Based on security policy
**Where:** `backend/app/core/config.py` line 13

---

### Documentation Cleanup

#### 13. Remove ARCHIVED Docs
**Files to Delete:**
- `docs/ARCHIVED/QUICKSTART.md` (duplicate of 00-QUICKSTART)
- `docs/ARCHIVED/START_HERE.md` (overlaps with INDEX)
- `docs/ARCHIVED/COMPLETION_CHECKLIST.md` (not needed)
- `docs/ARCHIVED/DEPLOYMENT_INDEX.md` (redundant)
- `docs/ARCHIVED/PROJECT_STATUS.md` (outdated)
- `docs/ARCHIVED/DEPLOYMENT_QUICK_REFERENCE.md` (covered)
- `docs/ARCHIVED/IMPLEMENTATION_SUMMARY.md` (historical)
- `docs/ARCHIVED/DEPLOYMENT_ASSETS.md` (redundant)
- `docs/ARCHIVED/VERIFICATION.md` (covered in testing guide)

**Action:** `rm -rf docs/ARCHIVED`

---

#### 14. Merge DOCUMENTATION_STATUS into INDEX
**Current:** Separate 314-line file
**Action:** Merge content into `docs/INDEX.md` as "Project Organization" section
**Keep:** 
- docs/00-QUICKSTART.md
- docs/FAQ.md
- docs/TROUBLESHOOTING.md
- docs/CONTRIBUTING.md
- docs/INDEX.md (merged)
- README.md

---

---

## 🟢 LOW PRIORITY (Nice to Have)

### Code Quality

#### 15. Add Logging Configuration
**Currently:** No structured logging
**Add:**
```python
# backend/app/core/logging.py (new file)
import logging
import json

class JSONFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({
            "timestamp": record.created,
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
            "request_id": getattr(record, "request_id", None)
        })
```

**When:** For production observability
**Files to Update:**
- `backend/app/core/logging.py` (create)
- `backend/app/main.py` (configure)
- All service files (use logger)

---

#### 16. Add Request ID Middleware
**Currently:** No request tracing
**Add:**
```python
# backend/app/middleware/request_id.py (new file)
import uuid
from fastapi import Request

async def request_id_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    # Add to response headers
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response
```

**When:** For debugging and tracing
**Where:** `backend/app/main.py` app config

---

#### 17. Add Prometheus Metrics
**Currently:** No metrics export
**Add:**
```python
# backend/app/services/metrics.py (new file)
from prometheus_client import Counter, Histogram

requests_total = Counter(
    'guardrail_requests_total',
    'Total requests',
    ['method', 'endpoint', 'status']
)

request_duration = Histogram(
    'guardrail_request_duration_seconds',
    'Request duration',
    ['method', 'endpoint']
)
```

**When:** For monitoring
**Add Dependency:** `prometheus-client>=0.21.0`

---

#### 18. Add Graceful Shutdown
**Currently:** No cleanup on shutdown
**Add:**
```python
# In main.py lifespan
async def lifespan(app: FastAPI):
    # ... startup ...
    yield
    # Shutdown
    logger.info("Shutting down...")
    await db_engine.dispose()
    await redis_client.close()
    logger.info("Shutdown complete")
```

**When:** Before production
**Where:** `backend/app/main.py`

---

#### 19. Add Environment-Specific Configs
**Currently:** Single config file
**Add:**
```python
# backend/app/core/config_dev.py
# backend/app/core/config_prod.py
# backend/app/core/config_test.py
```

**When:** For environment separation
**How:** Inheritance from base Settings class

---

#### 20. Add Rate Limiting
**Currently:** No rate limit protection
**Add Dependency:** `slowapi>=0.1.9`

```python
from slowapi import Limiter

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.post("/v1/chat/completions")
@limiter.limit("100/minute")
async def chat_completions(...):
    ...
```

**When:** For DDoS protection
**Where:** `backend/app/main.py`

---

---

## 📋 ENVIRONMENT FILES TO CREATE

### 1. Backend Environment Template

**File:** `backend/.env.example`
```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/guardrail
# Or for AWS RDS:
# DATABASE_URL=postgresql+asyncpg://user:pass@your-db.rds.amazonaws.com:5432/db

# Cache
REDIS_URL=redis://localhost:6379/0
# Or for AWS ElastiCache:
# REDIS_URL=redis://your-elasticache.cache.amazonaws.com:6379/0

# API Configuration
UPSTREAM_BASE_URL=https://api.openai.com/v1
UPSTREAM_API_KEY=sk-your-api-key-here
AWS_REGION=us-east-1

# Alerting
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/WEBHOOK/URL

# Advanced (optional)
LOOP_TTL_SECONDS=60
MAX_IDENTICAL_CALLS=3
STS_SESSION_TTL_SECONDS=900
```

**Location:** `backend/.env.example`
**Action:** Create this file, add to git

---

### 2. Frontend Environment Template

**File:** `frontend/.env.example` (update existing)
```bash
# API Configuration (required)
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_API_KEY=your-gateway-api-key

# In production:
# NEXT_PUBLIC_API_URL=https://guardrail.example.com
# NEXT_PUBLIC_API_KEY=<from AWS Secrets Manager>
```

**Location:** `frontend/.env.example`
**Action:** Already exists, verify it's complete

---

### 3. Production Docker Environment

**File:** `.env.production` (new)
```bash
# Production-specific overrides
ENVIRONMENT=production
LOG_LEVEL=INFO
DEBUG=false

# Database
DATABASE_URL=postgresql+asyncpg://prod_user:${DB_PASSWORD}@prod-db.rds.amazonaws.com:5432/guardrail_prod

# Redis
REDIS_URL=redis://:${REDIS_PASSWORD}@prod-cache.cache.amazonaws.com:6379/0

# API
UPSTREAM_API_KEY=${OPENAI_API_KEY}

# Slack
SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}
```

**Location:** `.env.production` (at root)
**Action:** Create this file, DO NOT commit to git

---

---

## 🔧 MISSING FILES TO CREATE

### 1. Backend Environment Validation
**File:** `backend/app/core/validation.py` (new)
```python
from pydantic import Field, validator
from app.core.config import settings

def validate_production_config():
    """Validate that all production env vars are set."""
    errors = []
    
    if not settings.database_url:
        errors.append("DATABASE_URL is required")
    
    if not settings.redis_url:
        errors.append("REDIS_URL is required")
    
    if not settings.upstream_api_key:
        errors.append("UPSTREAM_API_KEY is required")
    
    if errors:
        raise ValueError(f"Configuration errors: {'; '.join(errors)}")

# Call on startup:
# validate_production_config()
```

**When:** Before deployment
**Where:** Add to `main.py` lifespan

---

### 2. Requirements/Dependencies Lock
**File:** `backend/requirements-lock.txt` (new)
Lock all dependencies to specific versions for reproducibility.

**How:** 
```bash
pip freeze > backend/requirements-lock.txt
# OR use pip-tools
pip install pip-tools
pip-compile backend/pyproject.toml
```

---

### 3. CI/CD Pipeline
**File:** `.github/workflows/deploy.yml` (new)
- Build and test
- Security scanning
- Deploy to ECS
- Run smoke tests

---

### 4. Environment-Specific Compose Files
**Files:**
- `docker-compose.yml` (development) ✅ exists
- `docker-compose.prod.yml` (production)

---

---

## ✅ PRODUCTION DEPLOYMENT CHECKLIST

After replacing all dummy data, verify:

- [ ] All env vars documented in `.env.example`
- [ ] No hardcoded secrets in code
- [ ] All config from environment variables
- [ ] Error messages don't expose internal details
- [ ] Logging configured for production
- [ ] Rate limiting enabled
- [ ] Request IDs propagated
- [ ] Metrics exported (Prometheus format)
- [ ] Database backups configured
- [ ] Redis persistence configured
- [ ] AWS IAM roles least-privilege
- [ ] TLS/HTTPS everywhere
- [ ] Secrets Manager in use
- [ ] CloudWatch alarms configured
- [ ] ECS auto-scaling configured
- [ ] Database read replicas for HA
- [ ] Redis cluster for HA
- [ ] Blue-green deployment ready
- [ ] Rollback procedure documented
- [ ] Performance baselines established
- [ ] Load test results reviewed

---

## 📊 TIMELINE

**Recommend:** 2-3 days for production hardening

**Week 1:** Critical items (1-8) + documentation cleanup
**Week 2:** Medium priority (9-14) + testing
**Week 3:** Final validation + deployment

---

## 🎯 PRIORITY ORDER FOR EXECUTION

1. **IMMEDIATE** (Day 1):
   - Fix database URL (item 1)
   - Fix Redis URL (item 2)
   - Fix API key (item 3)
   - Delete ARCHIVED docs (item 13)

2. **URGENT** (Day 1-2):
   - Remove 'demo-key' fallback (item 5)
   - Remove 'localhost' fallback (item 6)
   - Create `.env.example` (backend)
   - Add validation (item 20 reference)

3. **IMPORTANT** (Day 2-3):
   - Configure all env vars (items 4, 7, 8)
   - Add logging (item 15)
   - Add monitoring (item 17)
   - Create CI/CD pipeline

4. **NICE-TO-HAVE** (Week 2):
   - Request ID middleware (item 16)
   - Graceful shutdown (item 18)
   - Prometheus metrics (item 17)
   - Environment separation (item 19)

---

**Next:** Follow the priority order above for production readiness.

---

**Last Updated:** December 10, 2024
**Status:** Ready for implementation ✅
