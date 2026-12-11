# CONTRIBUTING.md

**How to contribute to the AI Workload Guardrail project**

---

## Code of Conduct

We are committed to providing a welcoming and inspiring community. All contributors are expected to:
- Be respectful and inclusive
- Provide constructive feedback
- Help others grow and learn

---

## Getting Started

### Prerequisites
- Python 3.12+
- Node.js 18+
- Docker Desktop
- Git

### Fork & Clone
```bash
# Fork on GitHub, then:
git clone https://github.com/YOUR_USERNAME/ai-workload-guardrail.git
cd ai-workload-guardrail

# Add upstream remote
git remote add upstream https://github.com/original-repo/ai-workload-guardrail.git
```

### Setup Local Environment
```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Frontend
cd ../frontend
npm install

# Infrastructure
# (Terraform only needed for AWS deployment)
```

### Start Docker Infrastructure
```bash
docker-compose up -d
```

---

## Development Workflow

### 1. Create a Feature Branch
```bash
git checkout -b feat/your-feature-name
# or
git checkout -b fix/your-bug-fix
# or
git checkout -b docs/your-doc-update
```

Branch naming:
- `feat/` for new features
- `fix/` for bug fixes
- `docs/` for documentation
- `refactor/` for code improvements
- `test/` for test additions

### 2. Make Changes
- Keep commits focused and atomic
- Write descriptive commit messages
- Reference issues in commits: `Fixes #123`

### 3. Test Your Changes

#### Backend Tests
```bash
cd backend

# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_policy_engine.py -v

# Run with coverage
pytest tests/ --cov=app --cov-report=html

# Run specific test
pytest tests/test_policy_engine.py::test_enforce_mode -vv
```

#### Frontend Tests (if applicable)
```bash
cd frontend

# Run type checking
npm run type-check

# Run linting
npm run lint

# (Add more as tests are developed)
```

### 4. Code Style

#### Backend (Python)
We follow PEP 8 with some exceptions:
- Line length: 100 characters
- Use type hints on all functions
- Use `Literal` for string enums
- Async-first approach

Run formatter:
```bash
cd backend
black . --line-length 100
isort .
pylint app --max-line-length=100
```

#### Frontend (TypeScript)
- Use TypeScript for all files
- Follow Prettier formatting
- Use Tailwind for styling

```bash
cd frontend
npm run format
npm run lint
```

### 5. Write Tests

**Always include tests for:**
- New features (happy path + edge cases)
- Bug fixes (reproduce the bug in a test first)
- Regressions (prevent re-occurrence)

Test examples:
```python
# tests/test_my_feature.py
import pytest

def test_my_feature_basic():
    """Test the happy path."""
    result = my_function("input")
    assert result == "expected"

def test_my_feature_edge_case():
    """Test edge case."""
    result = my_function("")
    assert result is None

@pytest.mark.asyncio
async def test_async_my_feature():
    """Test async behavior."""
    result = await async_function()
    assert result.status == "ok"
```

### 6. Document Your Changes

If adding a new feature:
1. Update docstrings (Google style):
   ```python
   def my_function(x: int) -> str:
       """Do something with an integer.
       
       Args:
           x: The input integer.
           
       Returns:
           A string representation.
           
       Raises:
           ValueError: If x is negative.
       """
   ```

2. Update relevant docs in `/docs/`:
   - [01-GETTING-STARTED.md](./01-GETTING-STARTED.md) for user-facing features
   - [02-TECHNICAL-GUIDE.md](./02-TECHNICAL-GUIDE.md) for architecture
   - [06-DEMO-AND-TESTING.md](./06-DEMO-AND-TESTING.md) for new tests

3. Update `README.md` if the change affects project overview

### 7. Commit & Push
```bash
# Make sure tests pass
pytest tests/ -v

# Commit with clear message
git commit -m "feat: add loop detection circuit breaker

- Implements Redis-backed loop detection
- Tracks identical payloads with 60s TTL
- Trips session on max_identical_calls threshold
- Includes comprehensive test coverage (15 new tests)

Fixes #42"

# Push to your fork
git push origin feat/your-feature-name
```

---

## Pull Request Process

### 1. Create Pull Request
- Go to GitHub and create a PR
- Use a clear title: `feat: add X feature` or `fix: resolve Y bug`
- Include description of changes and testing
- Reference related issues: `Closes #123`

### 2. PR Template
```markdown
## Description
Brief description of changes.

## Motivation
Why are these changes needed?

## Testing
How have you tested this?
- [ ] Unit tests added/updated
- [ ] Integration tests pass
- [ ] Manual testing on feature
- [ ] All existing tests pass

## Screenshots (if UI changes)
(Add before/after screenshots if applicable)

## Checklist
- [ ] Code follows style guidelines
- [ ] Documentation updated
- [ ] No new warnings generated
- [ ] Tests added/updated
- [ ] All tests pass locally
- [ ] Commit messages are clear
```

### 3. Respond to Feedback
- Be respectful of reviewer comments
- Ask clarifying questions if needed
- Push new commits to address feedback (don't rewrite history)
- Acknowledge when issue is resolved

### 4. Merge
Once approved and tests pass:
- Maintainers will merge your PR
- Your work will be live! 🎉

---

## Areas to Contribute

### High Priority 🔴
- Bug fixes (check issues labeled `bug`)
- Performance improvements
- Security enhancements
- Test coverage expansion

### Medium Priority 🟡
- Documentation improvements
- Code refactoring
- Dependency updates
- Example scripts

### Low Priority 🟢
- UI/UX polish
- Configuration options
- Minor code cleanup
- Typo fixes

---

## Common Contributions

### Adding a New Feature

1. **Understand requirements** (ask in issue first)
2. **Design lightly** (comment in issue with approach)
3. **Implement incrementally** (small PRs are better)
4. **Test thoroughly** (cover happy paths + edges)
5. **Document** (docstrings + user guide)
6. **Submit PR** (reference the issue)

**Example:** Adding a new middleware
```python
# app/middleware/my_middleware.py
from fastapi import Request

async def my_middleware(request: Request, call_next):
    """Custom middleware to do X.
    
    Args:
        request: Incoming request
        call_next: Next middleware/handler
        
    Returns:
        Response after middleware processing
    """
    # Process request
    response = await call_next(request)
    # Process response
    return response

# Then in app/main.py:
app.add_middleware(MyMiddleware)
```

### Fixing a Bug

1. **Reproduce locally** (write a failing test first)
2. **Fix the issue** (minimal changes)
3. **Verify test now passes**
4. **Check no regressions** (run full test suite)
5. **Submit PR with test**

**Example:** Bug fix PR
```bash
git checkout -b fix/budget-not-reconciling

# Write test that reproduces bug
# (test fails initially)

# Fix the bug
# (test now passes)

# Verify no regressions
pytest tests/ -v

# Commit
git commit -m "fix: reconcile budget correctly on streaming errors

The budget reconciliation wasn't triggering on SSE stream disconnections.
Now uses finally block to ensure reconciliation runs regardless of error.

Fixes #89"
```

### Improving Documentation

1. **Identify gap** (unclear section? missing topic?)
2. **Update or add docs** (clear, concise)
3. **Add examples** (if relevant)
4. **Submit PR** (ask in issue first if major reorg)

**Example:**
```bash
git checkout -b docs/clarify-budget-limits

# Edit docs/01-GETTING-STARTED.md
# Add section explaining budget hierarchy
# Add examples for per-tenant vs per-agent limits

git add docs/01-GETTING-STARTED.md
git commit -m "docs: clarify budget limit hierarchy and examples

- Explain daily, monthly, and per-session budgets
- Add examples for multi-tenant, multi-agent setup
- Fix typo in deployment section"

git push origin docs/clarify-budget-limits
```

### Adding Tests

1. **Identify coverage gap** (feature with no tests? edge case?)
2. **Write focused test** (one behavior per test)
3. **Verify test fails first** (then implement feature)
4. **Verify test passes** (after feature is done)
5. **Submit PR** (reference test file in commit)

**Example:**
```python
# tests/test_guardrail_state.py

@pytest.mark.asyncio
async def test_budget_reserve_handles_zero_budget():
    """Test that zero budget immediately rejects requests."""
    state = GuardrailState(redis_url="redis://localhost")
    
    allowed, reason, _ = await state.reserve_budget(
        tenant_id="test",
        agent_id="agent1",
        session_id="sess1",
        estimated_cost_usd=0.01,
        limits={"daily_budget": 0, "monthly_budget": 0}
    )
    
    assert not allowed
    assert "budget" in reason.lower()
```

---

## Git Conventions

### Commit Message Format
```
<type>(<scope>): <subject>

<body>

<footer>
```

**Type:**
- `feat`: A new feature
- `fix`: A bug fix
- `docs`: Documentation only change
- `style`: Changes that don't affect code meaning
- `refactor`: A code change that improves structure
- `perf`: A code change that improves performance
- `test`: Adding or updating tests
- `chore`: Changes to build process, dependencies, etc.

**Scope:**
- `gateway`: Changes to `/backend/app/api/gateway.py`
- `policy`: Changes to policy engine
- `budget`: Changes to guardrail state/budget
- `sts`: Changes to STS integration
- `admin`: Changes to admin API
- `notifier`: Changes to Slack alerting
- `frontend`: Changes to Next.js dashboard
- `infra`: Changes to Terraform
- `deps`: Dependency updates

**Subject:**
- Use imperative mood ("add" not "added")
- Don't capitalize first letter
- No period at end
- Limit to 50 characters

**Body:**
- Explain what and why (not how)
- Wrap at 72 characters
- Separate from subject with blank line

**Footer:**
- Reference issues: `Closes #123`
- Acknowledge co-authors: `Co-Authored-By: Name <email>`

### Example Commits
```
feat(gateway): add timeout middleware

Add a request timeout middleware to prevent long-running requests
from blocking the gateway. Default timeout is 30 seconds and is
configurable via environment variable REQUEST_TIMEOUT_SECONDS.

Fixes #45
```

```
fix(budget): handle negative reconciliation correctly

Previous implementation didn't refund when actual cost was lower
than estimated. This caused budget overages in tracking.

Now correctly applies the difference back to available budget.

Closes #67
```

---

## Code Review Checklist

When reviewing PRs, check:

### Functionality
- [ ] Does it do what the PR claims?
- [ ] Are there any obvious bugs?
- [ ] Edge cases handled?
- [ ] Error handling present?

### Code Quality
- [ ] Follows style guide?
- [ ] Type hints present?
- [ ] No unnecessary complexity?
- [ ] Functions reasonably scoped?

### Testing
- [ ] Tests added/updated?
- [ ] Test coverage adequate?
- [ ] Tests are focused and isolated?
- [ ] All tests pass?

### Documentation
- [ ] Docstrings updated?
- [ ] User guide updated if needed?
- [ ] Comments explain "why" not "what"?
- [ ] No outdated references?

### Performance
- [ ] Any performance regressions?
- [ ] Database queries optimized?
- [ ] Unnecessary loops removed?

---

## Contributor Recognition

We recognize contributors in:
- `CONTRIBUTORS.md` file
- Release notes
- Project README

**To be added, just contribute!**

---

## Questions?

- **Code questions**: Ask in PR or issue
- **Process questions**: Check this file or the main README
- **Ideas**: Create a GitHub issue with label `enhancement`

---

## License

By contributing, you agree that your contributions will be licensed under the same license as the project (check LICENSE file).

---

**Thank you for contributing! 🚀**

We're excited to have you as part of the community.
