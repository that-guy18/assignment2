#!/usr/bin/env bash
set -e


cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3.13 -m venv .venv
fi

source .venv/bin/activate

export PYTHONPATH="$(pwd):$PYTHONPATH"

if [ ! -f ".venv/.deps_installed" ]; then
    echo "Installing dependencies..."
    pip install --upgrade pip setuptools wheel
    pip install -r requirements.txt
    touch .venv/.deps_installed
fi

echo "Running database migrations..."
alembic upgrade head

echo "Starting server on http://localhost:8000"
echo "API Docs: http://localhost:8000/docs"
echo "Subscription Page: http://localhost:8000/subscribe"
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
