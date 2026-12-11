# TROUBLESHOOTING.md

**Common issues and fixes**

---

## Connection & Infrastructure Issues

### PostgreSQL Connection Refused
**Problem:** `psycopg2.OperationalError: could not connect to server`

**Solutions:**
1. Check if container is running:
   ```bash
   docker ps | grep postgres
   ```
2. If not running, start it:
   ```bash
   docker-compose up -d postgres
   # Wait 5-10 seconds for PostgreSQL to be ready
   ```
3. Verify connection manually:
   ```bash
   psql postgresql://postgres:postgres@localhost:5432/guardrail
   ```
4. If that fails, check logs:
   ```bash
   docker logs postgres
   ```
5. Nuclear option (deletes data):
   ```bash
   docker-compose down -v
   docker-compose up -d
   # Then reset database: see below
   ```

---

### Redis Connection Failed
**Problem:** `ConnectionError: Error -2 connecting to localhost:6379`

**Solutions:**
1. Check if Redis is running:
   ```bash
   docker ps | grep redis
   ```
2. Test Redis connection:
   ```bash
   redis-cli ping
   # Should return: PONG
   ```
3. If not responding, restart:
   ```bash
   docker-compose restart redis
   ```
4. Check Redis logs:
   ```bash
   docker logs redis
   ```
5. If still failing:
   ```bash
   docker-compose down
   docker-compose up -d redis
   # Wait 3 seconds
   redis-cli ping
   ```

---

### "Port Already in Use"
**Problem:** `OSError: [Errno 48] Address already in use`

**Which port?**
- Backend (8000): `lsof -i :8000`
- Frontend (3000): `lsof -i :3000`
- PostgreSQL (5432): `lsof -i :5432`
- Redis (6379): `lsof -i :6379`

**Solutions:**
1. Find the process:
   ```bash
   lsof -i :8000  # Replace 8000 with your port
   ```
2. Kill it (if it's not critical):
   ```bash
   kill 12345  # Replace 12345 with PID from lsof
   ```
3. Or use a different port:
   ```bash
   uvicorn app.main:app --reload --port 8001
   # Then update client base_url to :8001
   ```

---

## Database Issues

### "Database Does Not Exist"
**Problem:** `FATAL: database "guardrail" does not exist`

**Solutions:**
1. Check what databases exist:
   ```bash
   psql -U postgres -h localhost -c "\l"
   ```
2. If `guardrail` DB missing, create it:
   ```bash
   cd backend
   python -c "from app.db import init_db; import asyncio; asyncio.run(init_db())"
   ```
3. Or use SQL directly:
   ```bash
   psql -U postgres -h localhost
   # In psql prompt:
   CREATE DATABASE guardrail;
   \q
   ```

---

### "Relation Does Not Exist" (Tables Missing)
**Problem:** `psycopg2.errors.UndefinedTable: relation "api_keys" does not exist`

**Solutions:**
1. Run migrations:
   ```bash
   cd backend
   export DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/guardrail
   python -c "from app.db import init_db; import asyncio; asyncio.run(init_db())"
   ```
2. Verify tables were created:
   ```bash
   psql -U postgres -h localhost -d guardrail -c "\dt"
   # Should list: api_keys, audit_logs, policies, tenants
   ```
3. If still missing, check app.models.db.py imports all models

---

### Reset Database Completely
**Warning:** This deletes all data!

```bash
# Option 1: Keep container running but wipe data
docker-compose down -v
docker-compose up -d
sleep 10
# Then reinitialize:
cd backend
python -c "from app.db import init_db; import asyncio; asyncio.run(init_db())"

# Option 2: Full reset including Docker volumes
docker system prune -a
docker-compose up -d
# Then same init_db step
```

---

## Backend Issues

### "Module Not Found" (FastAPI/Pydantic/etc)
**Problem:** `ModuleNotFoundError: No module named 'fastapi'`

**Solutions:**
1. Activate virtual environment:
   ```bash
   cd backend
   source .venv/bin/activate  # macOS/Linux
   # or
   .venv\Scripts\activate  # Windows
   ```
2. Reinstall dependencies:
   ```bash
   pip install -e ".[dev]"
   ```
3. Verify pip list:
   ```bash
   pip list | grep -E "fastapi|pydantic|redis"
   # Should show versions
   ```
4. If still broken, start fresh:
   ```bash
   rm -rf .venv
   python -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   ```

---

### "Pydantic Validation Error"
**Problem:** `ValidationError: 2 validation errors for Config`

**Solutions:**
1. Check your .env file has all required variables:
   ```bash
   # Required:
   export DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/guardrail
   export REDIS_URL=redis://localhost:6379
   export GATEWAY_API_KEY=demo-gateway-key-12345  # For testing
   export SLACK_WEBHOOK_URL=""  # Can be empty for local testing
   ```
2. Verify settings load:
   ```bash
   cd backend
   python -c "from app.core.config import settings; print(settings.database_url)"
   # Should print your DB URL
   ```

---

### "Async Event Loop Already Running"
**Problem:** `RuntimeError: asyncio.run() cannot be called from a running event loop`

**Solutions:**
1. Don't use asyncio.run() in IPython/Jupyter:
   ```python
   # Instead of:
   # asyncio.run(main())
   
   # Use:
   # (IPython has event loop running)
   await main()
   ```
2. If in a script, make sure only one event loop:
   ```python
   import asyncio
   # Ensure this runs only once:
   asyncio.run(main())
   # Don't wrap it again
   ```

---

### Tests Fail: "Could Not Connect to Redis"
**Problem:** Test suite fails on `guardrail_state` tests

**Solutions:**
1. Make sure Redis is running:
   ```bash
   docker ps | grep redis
   ```
2. Run tests in correct environment:
   ```bash
   cd backend
   export REDIS_URL=redis://localhost:6379
   pytest tests/test_guardrail_state.py -v
   ```
3. If Redis not available, some tests use `fakeredis`:
   ```bash
   # Verify fakeredis is installed:
   pip list | grep fakeredis
   # If missing:
   pip install fakeredis[lua]
   ```

---

### Tests Timeout
**Problem:** `pytest.PytestUnraisableExceptionWarning` or hanging tests

**Solutions:**
1. Run with timeout:
   ```bash
   pytest tests/ -v --timeout=30
   # (requires pytest-timeout: pip install pytest-timeout)
   ```
2. Run specific test file:
   ```bash
   pytest tests/test_policy_engine.py -v
   # To isolate the issue
   ```
3. Check for infinite loops in your test code

---

## Frontend Issues

### "npm ERR! code ERESOLVE"
**Problem:** Dependency conflict during `npm install`

**Solutions:**
1. Clear cache:
   ```bash
   cd frontend
   npm cache clean --force
   ```
2. Use legacy peer deps:
   ```bash
   npm install --legacy-peer-deps
   ```
3. Full reset:
   ```bash
   rm -rf node_modules package-lock.json .next
   npm install
   ```

---

### "Cannot Find Module 'next'"
**Problem:** `Error: Cannot find module 'next'`

**Solutions:**
1. Install dependencies:
   ```bash
   cd frontend
   npm install
   ```
2. Check node version:
   ```bash
   node --version  # Should be 18+
   ```
3. If old Node, upgrade it

---

### Frontend Can't Connect to Backend
**Problem:** Dashboard shows "Failed to load metrics" or similar

**Solutions:**
1. Verify backend is running:
   ```bash
   curl http://localhost:8000/health
   # Should return JSON with status: "ok"
   ```
2. Check CORS settings in backend/app/main.py:
   ```python
   # Should have:
   app.add_middleware(
       CORSMiddleware,
       allow_origins=["http://localhost:3000", "*"],
   )
   ```
3. Check frontend API calls use correct base URL:
   ```typescript
   // In frontend/src/lib/api.ts
   const BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
   ```

---

### "Tailwind CSS Not Working" (No Styles)
**Problem:** Dashboard loads but has no styling

**Solutions:**
1. Rebuild Tailwind:
   ```bash
   cd frontend
   npm run build
   ```
2. Check tailwind.config.js exists and is valid:
   ```bash
   cat tailwind.config.js
   # Should reference src/**/*.{js,ts,jsx,tsx}
   ```
3. Restart dev server:
   ```bash
   npm run dev
   ```

---

## API Issues

### "Invalid API Key" (401 Unauthorized)
**Problem:** Gateway returns `401 Unauthorized`

**Solutions:**
1. Check you're sending the key:
   ```python
   client = AsyncOpenAI(
       api_key="demo-gateway-key-12345",  # Must match GATEWAY_API_KEY env var
       base_url="http://localhost:8000/v1",
   )
   ```
2. Verify backend has the key set:
   ```bash
   cd backend
   export GATEWAY_API_KEY=demo-gateway-key-12345
   # Then restart backend
   ```
3. Check request headers:
   ```bash
   curl -H "Authorization: Bearer demo-gateway-key-12345" \
        http://localhost:8000/health
   ```

---

### "429 Too Many Requests" (Budget Exceeded)
**Problem:** Gateway rejects request with 429

**Solutions:**
1. This is working correctly! Means budget limit hit.
2. Check policy:
   ```bash
   # In another terminal:
   curl http://localhost:8000/v1/metrics/summary \
        -H "Authorization: Bearer demo-gateway-key-12345"
   # Will show today's spend and budget
   ```
3. Reset budget (requires admin key):
   ```bash
   # Reset via database:
   psql -U postgres -h localhost -d guardrail
   # In psql:
   UPDATE policies SET daily_budget_usd = 1000;
   # Or delete audit logs to reset counters
   ```

---

### "Streaming Response Stuck"
**Problem:** SSE stream from `/v1/chat/completions?stream=true` hangs

**Solutions:**
1. Test with simpler request:
   ```bash
   curl -X POST http://localhost:8000/v1/chat/completions \
        -H "Authorization: Bearer demo-gateway-key-12345" \
        -H "Content-Type: application/json" \
        -H "X-Tenant-ID: demo" \
        -H "X-Agent-ID: test" \
        -H "X-Session-ID: s1" \
        -d '{"model":"gpt-4","messages":[{"role":"user","content":"hi"}]}'
   ```
2. Check OpenAI API key is valid (if not mocked)
3. Check upstream (OpenAI) is responding:
   ```bash
   curl https://api.openai.com/v1/models \
        -H "Authorization: Bearer $OPENAI_API_KEY"
   ```
4. Check Redis for stuck reservations:
   ```bash
   redis-cli
   # In redis-cli:
   KEYS "*reservation*"
   # Flush if needed:
   FLUSHDB
   ```

---

## Slack Alerts Not Working

### "No Alerts Received"
**Problem:** Even when circuits trip, no Slack message

**Solutions:**
1. Check webhook URL is set:
   ```bash
   export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
   # Then restart backend
   ```
2. Test webhook manually:
   ```bash
   curl -X POST $SLACK_WEBHOOK_URL \
        -H "Content-Type: application/json" \
        -d '{"text":"test"}'
   ```
3. Check notifier deduplication cache (5-min window):
   ```bash
   redis-cli
   # In redis-cli:
   KEYS "*slack*"
   # Look for dedup cache entries
   ```

---

## AWS Integration Issues

### "AssumeRole Failed" (STS Credentials Endpoint)
**Problem:** `POST /v1/aws/credentials` returns 403

**Solutions:**
1. Check AWS credentials are configured:
   ```bash
   export AWS_ACCESS_KEY_ID=...
   export AWS_SECRET_ACCESS_KEY=...
   # or use ~/.aws/credentials
   ```
2. Test boto3 directly:
   ```python
   import boto3
   sts = boto3.client('sts', region_name='us-east-1')
   print(sts.get_caller_identity())
   # Should print your account ID
   ```
3. Check role ARN is whitelisted in policy:
   ```bash
   curl http://localhost:8000/v1/metrics/summary | jq '.policies[0].allowed_aws_role_arns'
   ```
4. Ensure role trust relationship allows your principal

---

## Performance Issues

### "High Latency" on Gateway Requests
**Problem:** `/v1/chat/completions` takes >5 seconds

**Solutions:**
1. Check Redis latency:
   ```bash
   redis-cli --latency
   # Should be <1ms on local
   ```
2. Check database latency:
   ```bash
   cd backend
   python -c "
   import asyncio
   from app.db import get_db
   async def test():
       async for session in get_db():
           result = await session.execute('SELECT 1')
           print(f'DB latency OK: {result}')
           break
   asyncio.run(test())
   "
   ```
3. Check if OpenAI/Bedrock is slow
4. Profile with:
   ```bash
   pip install py-spy
   py-spy record -o profile.svg -- uvicorn app.main:app
   # Then make a request and check profile.svg
   ```

---

### "Memory Leaks" (Memory Growing)
**Problem:** Process memory keeps increasing

**Solutions:**
1. Check for unclosed connections:
   - Verify async context managers are used
   - Check for circular references
2. Profile memory:
   ```bash
   pip install tracemalloc
   # Then instrument code with tracemalloc
   ```
3. Force garbage collection:
   ```bash
   cd backend
   python -c "
   import gc
   gc.collect()
   print(f'Objects: {len(gc.get_objects())}')
   "
   ```

---

## Debugging Tips

### Enable Debug Logging
```bash
# In backend/.env or export:
export LOG_LEVEL=DEBUG

# Then backend will show detailed logs
# Check src/app/core/config.py for log configuration
```

### Use Python Debugger
```python
# In your code:
import pdb; pdb.set_trace()

# Or use breakpoint():
breakpoint()
# Then use: n (next), s (step), c (continue), p variable_name
```

### Check Full Request/Response
```bash
# Terminal 1: Start backend with verbose logging
export LOG_LEVEL=DEBUG
uvicorn app.main:app --reload

# Terminal 2: Use httpie for better output
pip install httpie
http -v POST localhost:8000/v1/chat/completions \
  Authorization:"Bearer demo-gateway-key-12345" \
  X-Tenant-ID:demo \
  X-Agent-ID:test \
  X-Session-ID:s1 \
  < payload.json
```

---

## Getting Help

1. **Check logs first:**
   ```bash
   docker logs postgres
   docker logs redis
   # Terminal output of running process
   ```

2. **Review the technical guide:** [02-TECHNICAL-GUIDE.md](./02-TECHNICAL-GUIDE.md)

3. **Check test examples:** `backend/tests/` has working examples of every feature

4. **Search known issues:** See [FAQ.md](./FAQ.md)

---

**Last resort:** Nuke and restart:
```bash
# Stop everything
docker-compose down -v

# Remove Python venv
cd backend && rm -rf .venv .pytest_cache

# Remove frontend cache
cd frontend && rm -rf node_modules .next

# Start fresh
# Then follow 00-QUICKSTART.md from the top
```
