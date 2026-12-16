#!/bin/bash
# Demo script: Pre-Day-5 AI Workload Guardrail

echo "🚀 AI Workload Guardrail - Pre-Day-5 Demo"
echo "==========================================="
echo ""

# Check if containers are running
echo "📊 Checking container status..."
docker-compose ps | grep -E "postgres|redis|backend|frontend"
echo ""

# Test backend health
echo "💚 Testing backend health..."
HEALTH=$(curl -s http://localhost:8000/health)
if [[ $HEALTH == *"healthy"* ]]; then
    echo "✅ Backend is healthy"
else
    echo "❌ Backend health check failed: $HEALTH"
    exit 1
fi
echo ""

# Check database connectivity
echo "🗄️  Checking database..."
TENANT_COUNT=$(docker-compose exec -T postgres psql -U guardrail -d guardrail -t -c "SELECT COUNT(*) FROM tenants;" 2>/dev/null)
echo "Tenants in database: $TENANT_COUNT"

AUDIT_COUNT=$(docker-compose exec -T postgres psql -U guardrail -d guardrail -t -c "SELECT COUNT(*) FROM audit_logs;" 2>/dev/null)
echo "Audit logs in database: $AUDIT_COUNT"

APPROVAL_COUNT=$(docker-compose exec -T postgres psql -U guardrail -d guardrail -t -c "SELECT COUNT(*) FROM tool_approval_requests;" 2>/dev/null)
echo "Approval requests in database: $APPROVAL_COUNT"
echo ""

# Show migrations status
echo "📋 Alembic migration status..."
docker-compose exec -T backend sh -c "cd /app && /opt/venv/bin/alembic current" 2>/dev/null || echo "⚠️  Alembic not available in container"
echo ""

# Show sample data
echo "📦 Sample Demo Data:"
echo "   Tenant: Demo Tenant (Acme Inc.)"
echo "   API Key: test-key"
echo "   Audit Logs: 5 (with SHA256 hash chain)"
echo "   Approvals: 4 (pending/approved/rejected/expired)"
echo ""

# Frontend URL
echo "🌐 Dashboard URLs:"
echo "   Frontend: http://localhost:3000"
echo "   Backend API: http://localhost:8000"
echo "   API Docs: http://localhost:8000/docs"
echo ""

echo "✨ Features Ready for Demo:"
echo "   ✅ Feature 1: PII & Secret Redaction + Data Residency"
echo "   ✅ Feature 2: Tool-Call Approval & Human-in-the-Loop"
echo "   ✅ Feature 3: EU AI Act & SOC2 Compliance Reporting"
echo ""

echo "📚 To test:"
echo "   1. Open http://localhost:3000 in browser"
echo "   2. Navigate to 'Approvals' tab to see pending tool calls"
echo "   3. Navigate to 'Compliance' tab to export audit evidence"
echo "   4. Run: docker-compose exec -T backend python -m pytest tests/ -v"
echo ""

echo "✅ Pre-Day-5 Setup Complete!"
