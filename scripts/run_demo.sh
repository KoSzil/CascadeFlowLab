#!/usr/bin/env bash
set -euo pipefail
# Linux/macOS Docker-first equivalent of the Windows fast demo.
docker compose up -d db
docker compose --profile demo build demo
docker compose --profile demo run --rm --no-deps demo cascadeflow doctor --config configs/demo.yaml --database --llm
docker compose --profile demo run --rm --no-deps demo cascadeflow run --config configs/demo.yaml
