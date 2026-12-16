#!/bin/bash
# Startup script for backend container: runs migrations, seeds data, then starts FastAPI

set -e

# Wait for PostgreSQL to be ready
echo "⏳ Waiting for PostgreSQL to be ready..."
max_attempts=30
attempt=0
while [ $attempt -lt $max_attempts ]; do
    if pg_isready -h postgres -U guardrail -d guardrail 2>/dev/null; then
        echo "✅ PostgreSQL is ready"
        break
    fi
    attempt=$((attempt + 1))
    sleep 1
done

if [ $attempt -eq $max_attempts ]; then
    echo "❌ Failed to connect to PostgreSQL after $max_attempts attempts"
    exit 1
fi

# Run database migrations
echo "🔄 Running Alembic migrations..."
cd /app && alembic upgrade head || {
    echo "⚠️ Migrations failed, but continuing startup..."
}

# Seed demo data
echo "🌱 Seeding demo data..."
python /app/scripts/seed_demo_data.py "postgresql+asyncpg://guardrail:guardrail@postgres:5432/guardrail" || {
    echo "⚠️ Seeding failed (database might already be seeded), but continuing startup..."
}

# Start FastAPI with uvicorn
echo "🚀 Starting FastAPI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
