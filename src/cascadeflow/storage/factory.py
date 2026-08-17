from __future__ import annotations

import os

from cascadeflow.storage.memory import MemoryStore
from cascadeflow.storage.postgres import PostgresStore


def make_store(cfg: dict):
    mode = str(cfg.get("mode", "memory")).lower()
    if mode == "postgres":
        # Environment wins so the same YAML works on the host and inside Docker.
        url = os.getenv("CASCADEFLOW_DATABASE_URL") or cfg.get("url")
        if not url:
            raise ValueError("PostgreSQL storage requires CASCADEFLOW_DATABASE_URL or storage.url")
        return PostgresStore(
            str(url),
            startup_timeout_s=float(cfg.get("startup_timeout_s", 45.0)),
        )
    if mode == "memory":
        return MemoryStore()
    raise ValueError(f"unknown storage mode: {mode}")
