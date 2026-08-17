#!/usr/bin/env bash
set -euo pipefail
docker compose up -d db
docker compose --profile openfoam build openfoam-demo
docker compose --profile openfoam run --rm --no-deps openfoam-demo cascadeflow doctor --config configs/openfoam_v14.yaml --database --llm --openfoam
docker compose --profile openfoam run --rm --no-deps openfoam-demo python scripts/openfoam_smoke.py
docker compose --profile openfoam run --rm --no-deps openfoam-demo cascadeflow run --config configs/openfoam_v14.yaml
