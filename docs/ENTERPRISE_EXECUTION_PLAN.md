# 🚀 ENTERPRISE-GRADE EXECUTION PLAN
## AI Workload Guardrail MVP → Production Demo in 1 Week

**Timeline:** 5 days × 15 hours/day = 75 hours available  
**Target:** All 22 items complete + deployed to AWS us-east-1  
**Demo Ready:** End of Day 5

---

## 📋 PRE-FLIGHT CHECKLIST (Do This First - 30 minutes)

### Setup Requirements
- [ ] Python venv created: `python3 -m venv venv && source venv/bin/activate`
- [ ] Backend deps installed: `cd backend && pip install -e ".[dev]"`
- [ ] Frontend already ready: `cd frontend && npm install` (already done ✅)
- [ ] AWS credentials configured: `aws configure` (use your new account)
- [ ] Terraform updated: `brew upgrade terraform` (optional but recommended)
- [ ] Git initialized: `git config user.email` and `git config user.name`

### Local Testing Ready
- [ ] Run backend tests: `cd backend && pytest`
- [ ] Run frontend build: `cd frontend && npm run build`
- [ ] Docker ready: `docker --version` and running

---

## 📅 5-DAY EXECUTION TIMELINE

### DAY 1 (Monday) - Foundation & Critical Items 1-8
**Goal:** Get all critical items fixed + tests passing  
**Time:** 15 hours (3 shifts: 5+5+5)

#### Shift 1 (Hours 1-5): Setup + Items 1-3
- [ ] 0:00-0:30: Create Python venv and install deps
- [ ] 0:30-1:00: Review PRODUCTION_MIGRATION.md Items 1-3
- [ ] 1:00-2:30: **Implement Item 1:** Fix DATABASE_URL hardcoding
  - Edit: backend/app/core/config.py:9
  - Add: `DATABASE_URL = Field(..., validation_alias="DATABASE_URL")`
  - Test: `pytest tests/test_config.py`
- [ ] 2:30-4:00: **Implement Item 2:** Fix REDIS_URL hardcoding
  - Edit: backend/app/core/config.py:10
  - Test: Verify no localhost in config
- [ ] 4:00-5:00: **Implement Item 3:** API key → Secrets Manager
  - Create: `backend/app/services/secrets_manager.py`
  - Add: AWS Secrets Manager integration
  - Test: `pytest tests/test_secrets.py`
- [ ] 5:00: Commit to git: `git add . && git commit -m "fix: items 1-3 config hardcoding"`

#### Shift 2 (Hours 6-10): Items 4-6 + Testing
- [ ] 5:00-5:30: Review Items 4-6
- [ ] 5:30-6:30: **Implement Item 4:** Frontend demo key fallback
  - Edit: frontend/src/lib/api.ts:4
  - Change: Remove `|| 'demo-key'` fallback
  - Add: Clear error message if missing
  - Test: `npm run build && npm test`
- [ ] 6:30-7:30: **Implement Item 5:** Frontend localhost fallback
  - Edit: frontend/src/lib/api.ts:3
  - Change: Remove `|| 'localhost:8000'` fallback
  - Test: `npm run build`
- [ ] 7:30-8:30: **Implement Item 6:** Docker-compose DB password
  - Edit: docker-compose.yml (PostgreSQL section)
  - Change: `POSTGRES_PASSWORD: "${DB_PASSWORD}"`
  - Create: `.env.example` with DB_PASSWORD placeholder
  - Test: `docker-compose config | grep POSTGRES_PASSWORD`
- [ ] 8:30-10:00: Run full test suite
  - Backend: `pytest -v`
  - Frontend: `npm run build`
  - Docker: `docker-compose up --no-start && docker-compose down`
- [ ] 10:00: Commit: `git add . && git commit -m "fix: items 4-6 credential & env hardcoding"`

#### Shift 3 (Hours 11-15): Items 7-8 + Verification
- [ ] 10:00-11:30: **Implement Item 7:** Add rate limiting
  - Edit: backend/app/main.py
  - Add: `slowapi` middleware
  - Configure: 100 req/min per IP
  - Test: `pytest tests/test_rate_limit.py`
- [ ] 11:30-12:30: **Implement Item 8:** Delete docs/ARCHIVED
  - Execute: `rm -rf docs/ARCHIVED/`
  - Create: `.gitignore` entry
  - Verify: `git status | grep -c ARCHIVED` should be 0
- [ ] 12:30-13:00: Create `.env.example`
  - Copy template from PRODUCTION_MIGRATION.md
  - Document all required env vars
  - Commit it to git ✅
- [ ] 13:00-15:00: Full verification
  - All 67 tests passing: `pytest`
  - Frontend builds: `cd frontend && npm run build`
  - Docker starts: `docker-compose up -d && docker-compose logs`
  - Cleanup: `docker-compose down`
  - Commit: `git add . && git commit -m "fix: items 7-8 rate limiting & docs cleanup - PHASE 1 COMPLETE"`

**End of Day 1 Status:**
- ✅ All 8 critical items complete
- ✅ All 67 tests passing
- ✅ Ready for local deployment test
- ✅ `.env.example` created

---

### DAY 2 (Tuesday) - Medium Priority Items 9-15
**Goal:** Complete production-grade setup  
**Time:** 15 hours

#### Shift 1 (Hours 16-20): Items 9-11
- [ ] 0:00-1:00: Review PRODUCTION_MIGRATION.md Items 9-15
- [ ] 1:00-2:30: **Item 9:** Slack webhook configurable
  - Edit: backend/app/services/notifier.py
  - Add: `SLACK_WEBHOOK_URL = Field(..., validation_alias="SLACK_WEBHOOK_URL")`
  - Test: `pytest tests/test_notifier.py`
- [ ] 2:30-3:30: **Item 10:** AWS region hardcoded
  - Edit: backend/app/core/config.py
  - Add: `AWS_REGION = Field(..., validation_alias="AWS_REGION", default="us-east-1")`
  - Test: Config validation
- [ ] 3:30-5:00: **Item 11:** Loop TTL hardcoded
  - Edit: backend/app/services/guardrail_state.py
  - Add: `LOOP_DETECTION_TTL_SECONDS = Field(..., validation_alias="LOOP_DETECTION_TTL_SECONDS", default=60)`
  - Test: `pytest tests/test_guardrail_state.py`
- [ ] 5:00: Commit: `git add . && git commit -m "fix: items 9-11 webhook & AWS config"`

#### Shift 2 (Hours 21-25): Items 12-14
- [ ] 5:00-6:00: **Item 12:** Max identical calls
  - Edit: backend/app/core/config.py
  - Add: `MAX_IDENTICAL_CALLS = Field(..., default=3)`
  - Test: Loop detection tests
- [ ] 6:00-7:30: **Item 13:** STS token TTL
  - Edit: backend/app/core/config.py
  - Add: `STS_SESSION_DURATION_SECONDS = Field(..., default=900)`
  - Verify: Capped at 900 max
  - Test: `pytest tests/test_sts_guardrail.py`
- [ ] 7:30-9:00: **Item 14:** Upstream base URL
  - Edit: backend/app/core/config.py
  - Add: `UPSTREAM_LLM_BASE_URL = Field(..., validation_alias="UPSTREAM_LLM_BASE_URL")`
  - Support: OpenAI & Bedrock endpoints
  - Test: `pytest tests/test_llm_proxy.py`
- [ ] 9:00-9:30: Commit: `git add . && git commit -m "fix: items 12-14 TTL & URL config"`

#### Shift 3 (Hours 26-30): Item 15 + Validation
- [ ] 9:30-11:00: **Item 15:** Environment validation
  - Create: `backend/app/core/validation.py`
  - Add: Startup checks for required env vars
  - Add: Clear error messages on missing config
  - Test: `pytest tests/test_validation.py`
- [ ] 11:00-12:00: Update `.env.example` with all items 9-15
- [ ] 12:00-13:30: Full test suite
  - Backend: `pytest -v --tb=short`
  - Frontend: `npm run build`
  - Docker validation: `docker-compose config`
- [ ] 13:30-15:00: Documentation update
  - Update README.md with env var requirements
  - Create DEPLOYMENT.md if missing
  - Commit: `git add . && git commit -m "fix: items 9-15 all configs - PHASE 2 COMPLETE"`

**End of Day 2 Status:**
- ✅ Items 1-15 complete (production-grade)
- ✅ All env vars configurable
- ✅ All tests passing
- ✅ Ready for AWS deployment

---

### DAY 3 (Wednesday) - Nice-to-Have Items 16-19 + AWS Prep
**Goal:** Add enterprise features + prepare AWS deployment  
**Time:** 15 hours

#### Shift 1 (Hours 31-35): Items 16-17
- [ ] 0:00-2:00: **Item 16:** Structured logging
  - Add: Python logging framework (structlog)
  - Configure: JSON output for CloudWatch
  - Test: `pytest tests/test_logging.py`
- [ ] 2:00-4:00: **Item 17:** Request ID middleware
  - Add: Request ID generation & propagation
  - Configure: UUID per request
  - Test: Verify in logs
- [ ] 4:00-5:00: Commit: `git add . && git commit -m "feat: items 16-17 logging & request IDs"`

#### Shift 2 (Hours 36-40): Items 18-19 + AWS Account Setup
- [ ] 5:00-6:30: **Item 18:** Prometheus metrics
  - Add: `prometheus-client` package
  - Export: Request count, latency, budget metrics
  - Test: `curl localhost:9090/metrics`
- [ ] 6:30-8:00: **Item 19:** Graceful shutdown
  - Add: Signal handlers (SIGTERM, SIGINT)
  - Drain: Active connections on shutdown
  - Test: Kill signal handling
- [ ] 8:00-10:00: AWS Account Preparation
  - Create IAM user for Terraform with permissions
  - Set up AWS credentials locally
  - Create S3 bucket for Terraform state (optional)
  - Test: `aws sts get-caller-identity`
- [ ] 10:00: Commit: `git add . && git commit -m "feat: items 18-19 metrics & graceful shutdown"`

#### Shift 3 (Hours 41-45): Item 20 + Terraform Review
- [ ] 10:00-11:30: **Item 20:** Environment-specific configs
  - Create: `backend/.env.local`, `.env.staging`, `.env.production`
  - Create: `frontend/.env.local`, `.env.staging`, `.env.production`
  - Test: Config loading for each env
- [ ] 11:30-13:00: Terraform Infrastructure Review
  - Review: infra/main.tf for all resources
  - Verify: ECS, ALB, RDS, ElastiCache, Secrets Manager
  - Identify: Any missing security groups or IAM roles
- [ ] 13:00-15:00: Terraform Plan for AWS
  - Initialize: `cd infra && terraform init`
  - Plan: `terraform plan -out=tfplan` (review changes)
  - Identify: Any modifications needed
  - Commit: `git add . && git commit -m "feat: item 20 environment configs - PHASE 3A COMPLETE"`

**End of Day 3 Status:**
- ✅ Items 1-20 complete (enterprise features)
- ✅ Logging, metrics, graceful shutdown ready
- ✅ AWS account prepared
- ✅ Terraform plan reviewed

---

### DAY 4 (Thursday) - Items 21-22 + AWS Deployment
**Goal:** Complete Terraform infrastructure items + initial AWS deployment  
**Time:** 15 hours

#### Shift 1 (Hours 46-50): Items 21-22
- [ ] 0:00-2:00: **Item 21:** Database backup Terraform config
  - Edit: infra/main.tf (RDS section)
  - Add: Automated backups (daily, 30-day retention)
  - Add: Multi-AZ for high availability
  - Test: `terraform plan` validates syntax
- [ ] 2:00-4:00: **Item 22:** At-rest encryption Terraform
  - Edit: infra/main.tf (RDS & ElastiCache)
  - Add: KMS encryption keys
  - Add: Encryption at rest for all data stores
  - Add: TLS/SSL for data in transit
  - Test: `terraform plan` validates changes
- [ ] 4:00-5:00: Commit: `git add . && git commit -m "feat: items 21-22 backups & encryption - ALL 22 ITEMS COMPLETE"`

#### Shift 2 (Hours 51-55): AWS Infrastructure Deployment
- [ ] 5:00-6:00: Final Terraform Review
  - Review: All 22 items implemented
  - Verify: Variables.tf has all required inputs
  - Check: Outputs.tf has deployment info
- [ ] 6:00-7:30: Terraform Apply (Dry Run)
  - Run: `terraform plan -out=tfplan`
  - Review: All resources to be created
  - Verify: Security groups, IAM roles, etc.
- [ ] 7:30-9:00: **DEPLOY TO AWS**
  - Run: `terraform apply tfplan`
  - Monitor: Resource creation (10-20 min)
  - Capture: Output values (ALB DNS, DB endpoint, etc.)
- [ ] 9:00-10:00: Verify AWS Resources
  - Check: ECS cluster created
  - Check: RDS database running
  - Check: ElastiCache Redis running
  - Check: ALB endpoints working
  - Test: `curl https://[ALB_DNS]/health` (may fail - expected)
- [ ] 10:00: Commit: `git add . && git commit -m "deploy: initial AWS infrastructure deployed"`

#### Shift 3 (Hours 56-60): Build & Push Docker Image
- [ ] 10:00-11:00: Build Docker Image
  - Create/Review: `Dockerfile` in project root
  - Build: `docker build -t guardrail:latest .`
  - Test: `docker run guardrail:latest pytest`
- [ ] 11:00-12:30: Push to AWS ECR
  - Create ECR repo: `aws ecr create-repository --repository-name guardrail`
  - Login: `aws ecr get-login-password | docker login --username AWS --password-stdin [ECR_URI]`
  - Tag: `docker tag guardrail:latest [ECR_URI]/guardrail:latest`
  - Push: `docker push [ECR_URI]/guardrail:latest`
- [ ] 12:30-13:30: Update ECS Task Definition
  - Edit: Terraform for ECR image URI
  - Run: `terraform apply` to update ECS
  - Monitor: ECS service deployment
- [ ] 13:30-15:00: AWS Validation
  - Check: ECS tasks running
  - Check: CloudWatch logs for errors
  - Test: ALB endpoint responds
  - Commit: `git add . && git commit -m "deploy: docker image pushed & ECS updated"`

**End of Day 4 Status:**
- ✅ All 22 items implemented
- ✅ Terraform infrastructure deployed to AWS us-east-1
- ✅ ECS service running with 2+ instances
- ✅ RDS, ElastiCache, Secrets Manager ready

---

### DAY 5 (Friday) - Final Testing & Demo Preparation
**Goal:** End-to-end testing + production-ready demo  
**Time:** 15 hours

#### Shift 1 (Hours 61-65): End-to-End Testing
- [ ] 0:00-2:00: Backend Integration Tests
  - Run: `pytest tests/ -v --tb=short`
  - Verify: All 67+ tests passing
  - Check: Coverage report
  - Fix: Any failing tests
- [ ] 2:00-3:30: Frontend Integration Tests
  - Run: `npm run build`
  - Run: `npm test` (if tests exist)
  - Verify: No hardcoded values in bundle
  - Build: Production bundle
- [ ] 3:30-5:00: Gateway Testing (AWS)
  - Create test API key in Secrets Manager
  - Test: POST /v1/chat/completions with mock LLM
  - Verify: Budget tracking working
  - Verify: Loop detection working
  - Verify: Audit logs being written to RDS

#### Shift 2 (Hours 66-70): Dashboard & Frontend Deployment
- [ ] 5:00-6:00: Frontend Environment Setup
  - Create: `frontend/.env.production`
  - Add: NEXT_PUBLIC_API_URL = [ALB_DNS]
  - Add: NEXT_PUBLIC_API_KEY = [test key from Secrets Manager]
  - Build: `npm run build`
- [ ] 6:00-7:30: Deploy Frontend (optional: use S3 + CloudFront)
  - Option A: Deploy via ECS (simpler)
  - Option B: Deploy to S3 + CloudFront (CDN)
  - Test: Dashboard loads and connects to gateway
- [ ] 7:30-9:00: Demo Data & Testing
  - Create: 2-3 test policies in database
  - Create: Test API keys
  - Simulate: Valid requests (should pass)
  - Simulate: Budget-exceeded requests (should block)
  - Simulate: Loop detection (should block after 3 identical)
  - Capture: Screenshots of dashboard
- [ ] 9:00-10:00: Monitoring & Alerts
  - Verify: CloudWatch alarms configured
  - Verify: Slack notifications working
  - Test: Trigger an alert
  - Verify: Alert appears in Slack

#### Shift 3 (Hours 71-75): Documentation & Demo Prep
- [ ] 10:00-11:30: Final Documentation
  - Update: README.md with AWS deployment steps
  - Create: DEMO.md with step-by-step demo guide
  - Create: TROUBLESHOOTING_AWS.md for common issues
  - Document: All env vars required
- [ ] 11:30-13:00: Demo Script Preparation
  - Write: `scripts/demo_runaway_agent.py` (if not exists)
  - Test: Demo script runs successfully
  - Record: Screenshots/video of key features
  - Document: Feature walkthrough
- [ ] 13:00-14:00: Final Verification Checklist
  - [ ] All 22 items implemented ✅
  - [ ] All tests passing ✅
  - [ ] AWS infrastructure deployed ✅
  - [ ] Dashboard accessible ✅
  - [ ] API gateway responding ✅
  - [ ] Database populated with test data ✅
  - [ ] Monitoring/alerts working ✅
  - [ ] Documentation complete ✅
- [ ] 14:00-15:00: Final Commit & Demo Prep
  - Commit: `git add . && git commit -m "deploy: production-ready demo in AWS us-east-1 - ENTERPRISE COMPLETE"`
  - Tag: `git tag -a v1.0-enterprise -m "Enterprise-grade deployment complete"`
  - Create: Demo presentation slides
  - Export: Architecture diagram

**End of Day 5 Status:**
- ✅ ALL 22 ITEMS COMPLETE & DEPLOYED
- ✅ AWS infrastructure running in us-east-1
- ✅ Dashboard accessible via ALB
- ✅ API gateway responding to requests
- ✅ Monitoring, logging, alerts working
- ✅ Demo ready for stakeholders
- ✅ Production-grade documentation

---

## 🎯 SUCCESS CRITERIA (Verify at End)

### Code Quality
- [ ] All 67+ tests passing: `pytest -v`
- [ ] Frontend builds without errors: `npm run build`
- [ ] No hardcoded secrets in git: `git log -S "localhost" --all --oneline | wc -l` = 0
- [ ] No "demo-key" in code: `grep -r "demo-key" . --exclude-dir=.git | wc -l` = 0

### AWS Deployment
- [ ] ECS cluster created: `aws ecs describe-clusters --region us-east-1`
- [ ] RDS database running: `aws rds describe-db-instances --region us-east-1`
- [ ] ElastiCache Redis running: `aws elasticache describe-cache-clusters --region us-east-1`
- [ ] ALB responding: `curl https://[ALB_DNS]/health` returns 200

### Security
- [ ] All secrets in Secrets Manager (not in env)
- [ ] Database encrypted at rest
- [ ] ElastiCache encrypted at rest
- [ ] IAM roles follow least-privilege
- [ ] No hardcoded API keys anywhere

### Documentation
- [ ] README.md updated with AWS deployment
- [ ] DEMO.md created with walkthrough
- [ ] TROUBLESHOOTING_AWS.md created
- [ ] `.env.example` complete
- [ ] Git tag created for release

---

## 🚨 If You Get Stuck

**Day 1 (Critical items):** Most important - if stuck, ask questions immediately
**Day 2 (Medium items):** Less critical - can skip to Day 3 if needed
**Day 3-5 (Advanced items):** Can reduce scope if running out of time

**Minimum viable for 1-week demo:**
- Complete Days 1-2 (Phase 1 & 2)
- Deploy basic Terraform (Day 4 Shift 2)
- Do manual testing instead of full Day 5

---

## 📞 HOW TO PROCEED

1. **Print this plan** or keep it open in another window
2. **Start with the checklist** at the top (30 minutes)
3. **Day 1 Shift 1:** Items 1-3 (focus, no distractions)
4. **Report back after Day 1** - I'll help troubleshoot any issues
5. **Continue Day 2-5** following the timeline

---

**Ready to start? Let me know when you've completed the PRE-FLIGHT CHECKLIST and I'll help with Day 1.**

