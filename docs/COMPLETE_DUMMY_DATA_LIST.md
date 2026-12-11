# COMPLETE DUMMY CODE & DATA REPLACEMENT LIST

**All items that need to be replaced before production deployment**

---

## 🔴 CRITICAL (DO FIRST) - 8 Items

### 1. DATABASE CONNECTION STRING
- **File:** `backend/app/core/config.py`
- **Line:** 9
- **Current:** `database_url: str = "postgresql+asyncpg://guardrail:guardrail@localhost:5432/guardrail"`
- **Replace With:** Use environment variable
- **In Production:** 
  ```
  GUARDRAIL_DATABASE_URL=postgresql+asyncpg://prod_user:${DB_PASSWORD}@prod-rds.amazonaws.com:5432/guardrail_prod
  ```
- **Why:** Localhost doesn't exist in production
- **How to Test:** `echo $GUARDRAIL_DATABASE_URL`

---

### 2. REDIS CONNECTION STRING
- **File:** `backend/app/core/config.py`
- **Line:** 10
- **Current:** `redis_url: str = "redis://localhost:6379/0"`
- **Replace With:** Use environment variable
- **In Production:**
  ```
  GUARDRAIL_REDIS_URL=redis://:${REDIS_PASSWORD}@prod-elasticache.cache.amazonaws.com:6379/0
  ```
- **Why:** Localhost doesn't exist in production, need AWS ElastiCache
- **How to Test:** `redis-cli -u $GUARDRAIL_REDIS_URL ping`

---

### 3. UPSTREAM API KEY
- **File:** `backend/app/core/config.py`
- **Line:** 11
- **Current:** `upstream_api_key: str = ""`
- **Replace With:** Secret stored in AWS Secrets Manager
- **In Production:**
  ```
  # Retrieve from Secrets Manager:
  GUARDRAIL_UPSTREAM_API_KEY=$(aws secretsmanager get-secret-value \
    --secret-id openai-api-key \
    --query SecretString \
    --output text)
  ```
- **Why:** API keys are credentials, never commit to code
- **Options:** 
  - AWS Secrets Manager (recommended)
  - HashiCorp Vault
  - Environment variable (less secure)
- **Never:** Hardcode, default value, or placeholder

---

### 4. FRONTEND API KEY FALLBACK
- **File:** `frontend/src/lib/api.ts`
- **Line:** 4
- **Current:** `const API_KEY = process.env.NEXT_PUBLIC_API_KEY || 'demo-key';`
- **Replace With:** Fail on missing config
- **Code:**
  ```typescript
  const API_KEY = process.env.NEXT_PUBLIC_API_KEY || '';
  if (!API_KEY) {
    throw new Error('NEXT_PUBLIC_API_KEY environment variable is required. Set it in .env.local');
  }
  ```
- **Why:** 'demo-key' won't work in production, fail fast
- **In Production:** `NEXT_PUBLIC_API_KEY=prod-gateway-key-xyz`

---

### 5. FRONTEND API URL FALLBACK
- **File:** `frontend/src/lib/api.ts`
- **Line:** 3
- **Current:** `const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';`
- **Replace With:** Fail on missing config
- **Code:**
  ```typescript
  const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || '';
  if (!API_BASE_URL) {
    throw new Error('NEXT_PUBLIC_API_URL environment variable is required. Set it in .env.local');
  }
  ```
- **Why:** localhost doesn't work in production
- **In Production:** `NEXT_PUBLIC_API_URL=https://guardrail.example.com`

---

### 6. DATABASE PASSWORD IN DOCKER COMPOSE
- **File:** `docker-compose.yml`
- **Section:** PostgreSQL environment
- **Current:** 
  ```yaml
  POSTGRES_PASSWORD: postgres
  ```
- **Replace With:** Environment variable
- **Code:**
  ```yaml
  POSTGRES_PASSWORD: ${DB_PASSWORD:-postgres}  # Default to 'postgres' for local dev only
  ```
- **In Production:** Create `.env.production` with:
  ```
  DB_PASSWORD=generate-strong-random-password-here
  ```
- **Why:** Password should not be in git-tracked file
- **How:** `export DB_PASSWORD=$(openssl rand -base64 32)` before docker-compose up

---

### 7. MISSING RATE LIMITING
- **File:** `backend/app/main.py`
- **Missing:** No rate limit protection
- **Add:** Rate limiting middleware
- **Code:**
  ```python
  from slowapi import Limiter
  from slowapi.util import get_remote_address
  
  limiter = Limiter(key_func=get_remote_address)
  app.state.limiter = limiter
  
  # In gateway.py:
  @router.post("/v1/chat/completions")
  @limiter.limit("100/minute")
  async def chat_completions(request: Request, ...):
      ...
  ```
- **Install:** Add `slowapi>=0.1.9` to `pyproject.toml`
- **Why:** Prevents DDoS and accidental abuse
- **In Production:** Adjust limits based on tier (free: 10/min, pro: 1000/min)

---

### 8. REDUNDANT ARCHIVED DOCUMENTATION
- **Files:** 9 documents in `docs/ARCHIVED/`
- **Delete:**
  ```bash
  rm -rf docs/ARCHIVED/
  ```
- **Or individually:**
  ```bash
  rm docs/ARCHIVED/QUICKSTART.md
  rm docs/ARCHIVED/START_HERE.md
  rm docs/ARCHIVED/COMPLETION_CHECKLIST.md
  rm docs/ARCHIVED/DEPLOYMENT_INDEX.md
  rm docs/ARCHIVED/PROJECT_STATUS.md
  rm docs/ARCHIVED/DEPLOYMENT_QUICK_REFERENCE.md
  rm docs/ARCHIVED/IMPLEMENTATION_SUMMARY.md
  rm docs/ARCHIVED/DEPLOYMENT_ASSETS.md
  rm docs/ARCHIVED/VERIFICATION.md
  ```
- **Why:** Duplicate/outdated content confuses users
- **Keep:** Only docs/00-QUICKSTART.md, FAQ.md, TROUBLESHOOTING.md, etc.

---

## 🟡 MEDIUM PRIORITY - 7 Items

### 9. SLACK WEBHOOK URL
- **File:** `backend/app/core/config.py`
- **Line:** 14
- **Current:** `slack_webhook_url: str = ""`
- **In Production:** Use Secrets Manager
- **Implementation:**
  ```python
  slack_webhook_url: str = Field(
      default="",
      description="Slack incoming webhook URL from Secrets Manager"
  )
  # Set env: GUARDRAIL_SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
  ```
- **How to Get:** Create incoming webhook in Slack workspace
- **Why:** Webhook URLs are sensitive, store in Secrets Manager

---

### 10. AWS REGION HARDCODE
- **File:** `backend/app/core/config.py`
- **Line:** 12
- **Current:** `aws_region: str = "us-east-1"`
- **Replace With:**
  ```python
  aws_region: str = Field(
      default="us-east-1",
      description="AWS region for STS and other services"
  )
  # Allow env override: GUARDRAIL_AWS_REGION=us-west-2
  ```
- **Why:** Different regions have different services
- **In Production:** Set region matching your infrastructure

---

### 11. LOOP DETECTION TTL
- **File:** `backend/app/core/config.py`
- **Line:** 15
- **Current:** `loop_ttl_seconds: int = 60`
- **Replace With:**
  ```python
  loop_ttl_seconds: int = Field(
      default=60,
      ge=10,
      le=3600,
      description="Circuit breaker time window in seconds"
  )
  # Allow: GUARDRAIL_LOOP_TTL_SECONDS=120
  ```
- **Why:** Different SLAs need different values
- **In Production:** Adjust based on agent behavior patterns

---

### 12. MAX IDENTICAL CALLS THRESHOLD
- **File:** `backend/app/core/config.py`
- **Line:** 16
- **Current:** `max_identical_calls: int = 3`
- **Replace With:**
  ```python
  max_identical_calls: int = Field(
      default=3,
      ge=1,
      le=100,
      description="Max identical calls before circuit break"
  )
  # Allow: GUARDRAIL_MAX_IDENTICAL_CALLS=5
  ```
- **Why:** Different risk tolerances
- **In Production:** Tune based on experience

---

### 13. STS SESSION TTL
- **File:** `backend/app/core/config.py`
- **Line:** 13
- **Current:** `sts_session_ttl_seconds: int = 900`
- **Replace With:**
  ```python
  sts_session_ttl_seconds: int = Field(
      default=900,  # 15 minutes
      ge=300,       # Min 5 minutes
      le=3600,      # Max 1 hour
      description="AWS STS session duration in seconds"
  )
  # Allow: GUARDRAIL_STS_SESSION_TTL_SECONDS=1800
  ```
- **Why:** Security vs convenience tradeoff
- **In Production:** 15 min recommended (900s)

---

### 14. UPSTREAM BASE URL
- **File:** `backend/app/core/config.py`
- **Line:** 11
- **Current:** `upstream_base_url: str = "https://api.openai.com/v1"`
- **Make Configurable:**
  ```python
  upstream_base_url: str = Field(
      default="https://api.openai.com/v1",
      description="OpenAI-compatible API endpoint"
  )
  # Allow: GUARDRAIL_UPSTREAM_BASE_URL=https://api.anthropic.com/v1
  ```
- **Why:** Support multiple providers (OpenAI, Bedrock, etc.)
- **In Production:** Match your LLM provider

---

### 15. MISSING ENVIRONMENT VALIDATION
- **File:** `backend/app/core/validation.py` (NEW)
- **Create New File:**
  ```python
  """Configuration validation for production."""
  from app.core.config import settings
  import logging
  
  logger = logging.getLogger(__name__)
  
  def validate_production_config():
      """Validate all required env vars are set."""
      errors = []
      
      if not settings.database_url:
          errors.append("GUARDRAIL_DATABASE_URL is required")
      
      if not settings.redis_url:
          errors.append("GUARDRAIL_REDIS_URL is required")
      
      if not settings.upstream_api_key:
          errors.append("GUARDRAIL_UPSTREAM_API_KEY is required")
      
      if errors:
          logger.error(f"Configuration validation failed: {errors}")
          raise RuntimeError("\n".join(errors))
      
      logger.info("Configuration validation passed ✓")
  ```
- **Call in main.py:** `validate_production_config()` on startup
- **Why:** Fail fast on bad configuration

---

## 🟢 NICE-TO-HAVE - 7 Items

### 16. STRUCTURED LOGGING
- **File:** `backend/app/core/logging.py` (NEW)
- **Why:** JSON logs for log aggregation (ELK, CloudWatch)
- **Priority:** Medium (for observability)

### 17. REQUEST ID MIDDLEWARE
- **File:** `backend/app/middleware/request_id.py` (NEW)
- **Why:** Trace requests across services
- **Priority:** Medium (for debugging)

### 18. PROMETHEUS METRICS
- **Files:** `backend/app/services/metrics.py` (NEW)
- **Why:** Monitor application health
- **Priority:** Low (use CloudWatch for MVP)

### 19. GRACEFUL SHUTDOWN
- **File:** `backend/app/main.py`
- **Why:** Drain connections on shutdown
- **Priority:** Low (nice to have)

### 20. ENVIRONMENT-SPECIFIC CONFIG
- **Files:** `config_dev.py`, `config_prod.py`, `config_test.py`
- **Why:** Different settings per environment
- **Priority:** Low (can use env vars)

### 21. DATABASE BACKUPS (Terraform)
- **File:** `infra/main.tf`
- **Why:** Data protection
- **Priority:** High for production

### 22. ENCRYPTION (Terraform)
- **File:** `infra/main.tf`
- **Why:** Security requirement
- **Priority:** High for production

---

## 📋 ENVIRONMENT FILES TO CREATE

### File 1: `backend/.env.example`
```bash
# Required in production
GUARDRAIL_DATABASE_URL=postgresql+asyncpg://user:password@host:5432/db
GUARDRAIL_REDIS_URL=redis://host:6379/0
GUARDRAIL_UPSTREAM_API_KEY=sk-your-api-key-here
GUARDRAIL_SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/WEBHOOK/URL

# Optional with defaults
GUARDRAIL_AWS_REGION=us-east-1
GUARDRAIL_STS_SESSION_TTL_SECONDS=900
GUARDRAIL_LOOP_TTL_SECONDS=60
GUARDRAIL_MAX_IDENTICAL_CALLS=3
GUARDRAIL_UPSTREAM_BASE_URL=https://api.openai.com/v1
```

### File 2: `frontend/.env.local.example` (UPDATE)
```bash
# Required in production
NEXT_PUBLIC_API_URL=https://guardrail.example.com
NEXT_PUBLIC_API_KEY=your-gateway-api-key-here
```

### File 3: `.env.production` (DO NOT COMMIT)
```bash
# Production overrides
DATABASE_URL=postgresql+asyncpg://prod_user:${DB_PASSWORD}@prod-db.rds.amazonaws.com:5432/guardrail_prod
REDIS_URL=redis://:${REDIS_PASSWORD}@prod-cache.cache.amazonaws.com:6379/0
UPSTREAM_API_KEY=${OPENAI_API_KEY}  # From Secrets Manager
SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}  # From Secrets Manager
```

### File 4: `backend/pyproject.toml` (UPDATE)
Change:
```toml
# FROM:
requires-python = ">=3.11"

# TO:
requires-python = ">=3.12"
```

Also lock versions:
```toml
dependencies = [
  "fastapi==0.110.1",  # Was >=0.110
  "httpx==0.27.0",     # Was unpinned
  "pydantic==2.6.0",   # Was >=2.6
  "sqlalchemy==2.0.25", # Was >=2.0
  "redis==5.0.1",      # Was >=5
  "boto3==1.34.1",     # Was unpinned
  "litellm==1.35.1",   # Was unpinned
]
```

---

## 🔧 CODE CHANGES SUMMARY

| Item | File | Lines | Type | Complexity | Effort |
|------|------|-------|------|------------|--------|
| 1 | config.py | 9 | Config | Low | 5 min |
| 2 | config.py | 10 | Config | Low | 5 min |
| 3 | config.py | 11 | Config | Low | 5 min |
| 4 | api.ts | 4 | Config | Low | 10 min |
| 5 | api.ts | 3 | Config | Low | 10 min |
| 6 | docker-compose.yml | 1 | Config | Low | 5 min |
| 7 | main.py | +10 | Code | Medium | 30 min |
| 8 | docs/ | 9 files | Cleanup | Low | 5 min |
| 9 | config.py | 14 | Config | Low | 5 min |
| 10 | config.py | 12 | Config | Low | 5 min |
| 11 | config.py | 15 | Config | Low | 5 min |
| 12 | config.py | 16 | Config | Low | 5 min |
| 13 | config.py | 13 | Config | Low | 5 min |
| 14 | config.py | 11 | Config | Low | 5 min |
| 15 | validation.py | +30 | Code | Low | 20 min |
| 16-22 | Various | +200 | Code | High | 3-4 hours |

**Total Implementation Time:** 5-7 hours for all items

---

## ✅ PRODUCTION DEPLOYMENT CHECKLIST

Before going live, verify:

```
PRE-DEPLOYMENT
[ ] All 8 critical items implemented
[ ] All env vars documented and set
[ ] No localhost references in code
[ ] No demo values remaining
[ ] All tests passing (67/67)
[ ] Security review completed
[ ] Load test passed

CONFIGURATION
[ ] .env.example created and complete
[ ] .gitignore includes .env files
[ ] Secrets Manager configured
[ ] Database backups enabled
[ ] Redis persistence configured

SECURITY
[ ] API keys stored in Secrets Manager
[ ] Database passwords encrypted
[ ] Rate limiting enabled
[ ] Request validation present
[ ] CORS properly configured
[ ] No sensitive data in logs

MONITORING
[ ] CloudWatch alarms configured
[ ] Log aggregation setup
[ ] Metrics export working
[ ] Error tracking enabled
[ ] Alert channels tested

DEPLOYMENT
[ ] CI/CD pipeline ready
[ ] Blue-green deployment setup
[ ] Rollback procedure tested
[ ] Database migration strategy ready
[ ] Runbooks created

POST-DEPLOYMENT
[ ] All alerts cleared
[ ] Performance baseline established
[ ] Dashboard populated
[ ] Team trained
[ ] On-call rotation active
```

---

## 🎯 PRIORITY EXECUTION ORDER

### Week 1 - Critical Path (40 hours total)
1. Items 1-8 (critical): 2 hours
2. Items 9-15 (medium): 3 hours
3. Environment files: 1 hour
4. Testing: 2 hours
5. Terraform updates: 2 hours

### Week 2 - Polish
6. Items 16-22 (nice-to-have): 4 hours
7. Runbooks & documentation: 2 hours
8. Performance testing: 2 hours
9. Security audit: 2 hours
10. Deployment drill: 1 hour

---

## 🚀 QUICK START FOR PRODUCTION

```bash
# 1. Update config
vi backend/app/core/config.py  # Fix items 1-6, 9-14

# 2. Add validation
cp backend/app/core/validation.py.template backend/app/core/validation.py

# 3. Update frontend
vi frontend/src/lib/api.ts  # Fix items 4-5

# 4. Create env files
cp backend/.env.example backend/.env.local
cp frontend/.env.local.example frontend/.env.local
# Fill in actual values

# 5. Update dependencies
sed -i 's/requires-python = ">3.11"/requires-python = ">=3.12"/' backend/pyproject.toml

# 6. Test
cd backend && pytest tests/ -v

# 7. Deploy
docker build -t guardrail:prod .
# ... push to ECR and deploy via Terraform
```

---

**Document:** COMPLETE_DUMMY_DATA_LIST.md  
**Total Items:** 22 (8 critical + 7 medium + 7 nice-to-have)  
**Estimated Effort:** 5-7 hours for production-ready  
**Last Updated:** December 10, 2024  
**Status:** Ready for implementation ✅
