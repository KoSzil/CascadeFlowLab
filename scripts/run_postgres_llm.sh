#!/usr/bin/env bash
set -euo pipefail
docker compose up -d db
export CASCADEFLOW_DATABASE_URL="${CASCADEFLOW_DATABASE_URL:-postgresql://cascadeflow:cascadeflow@localhost:5432/cascadeflow}"
python -m cascadeflow.cli run --config configs/demo_postgres_llm.yaml
