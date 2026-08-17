from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from cascadeflow.config import load_config
from cascadeflow.orchestration.runner import CampaignRunner
from cascadeflow.planning.tiny_llm import TinySampledLLMPlanner
from cascadeflow.simulation.openfoam_v14 import OpenFOAMV14ChannelBackend
from cascadeflow.storage.factory import make_store
from cascadeflow.storage.postgres import PostgresStore
from cascadeflow.storage.snapshot import save_population


def _doctor(args) -> int:
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    print("CascadeFlowLab import: OK")
    failures: list[str] = []
    cfg = load_config(args.config) if args.config else None

    if args.database:
        if cfg is None:
            failures.append("--database requires --config")
        else:
            try:
                store = make_store(cfg.get("storage", {"mode": "memory"}))
                store.init()
                if isinstance(store, PostgresStore) and not store.ping():
                    raise RuntimeError("SELECT 1 failed")
                print("Database: OK")
            except Exception as exc:
                failures.append(f"Database: {type(exc).__name__}: {exc}")

    if args.llm:
        if cfg is None:
            failures.append("--llm requires --config")
        else:
            pcfg = cfg.get("planner", {})
            if pcfg.get("mode") != "llm":
                failures.append("Planner in the selected config is not mode=llm")
            else:
                try:
                    planner = TinySampledLLMPlanner(
                        model_name=pcfg.get("model_name", "HuggingFaceTB/SmolLM2-135M-Instruct"),
                        samples=1,
                        max_new_tokens=4,
                        require_model=True,
                    )
                    name = planner.healthcheck()
                    print(f"Tiny LLM: OK ({name})")
                except Exception as exc:
                    failures.append(f"Tiny LLM: {type(exc).__name__}: {exc}")

    if args.openfoam:
        if OpenFOAMV14ChannelBackend.available():
            print("OpenFOAM commands: OK (blockMesh + foamRun)")
        else:
            failures.append("OpenFOAM commands not found in PATH (blockMesh + foamRun required)")

    if failures:
        print("\nDoctor found problems:", file=sys.stderr)
        for item in failures:
            print(f"- {item}", file=sys.stderr)
        return 2
    print("Doctor: all requested checks passed")
    return 0


def _export_population(args) -> int:
    cfg = load_config(args.config)
    store = make_store(cfg.get("storage", {"mode": "memory"}))
    store.init()
    run_id = args.run_id or str(cfg.get("run_id", cfg.get("run_name", "channel_demo")))
    results = store.load_simulations(run_id)
    if not results:
        raise RuntimeError(f"no stored simulations found for run_id={run_id!r}")
    output = Path(args.output)
    save_population(results, output)
    print(f"Exported {len(results)} simulations to {output}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="CascadeFlowLab staged surrogate-assisted CFD campaign")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run or resume a campaign")
    run.add_argument("--config", required=True)
    run.add_argument("--resume", action="store_true", help="load stored simulations/history and continue")

    doctor = sub.add_parser("doctor", help="verify selected runtime integrations")
    doctor.add_argument("--config")
    doctor.add_argument("--database", action="store_true")
    doctor.add_argument("--llm", action="store_true")
    doctor.add_argument("--openfoam", action="store_true")

    export = sub.add_parser("export-population", help="export a PostgreSQL population to portable JSON")
    export.add_argument("--config", required=True)
    export.add_argument("--run-id")
    export.add_argument("--output", required=True)

    args = parser.parse_args()
    if args.command == "run":
        cfg = load_config(args.config)
        out = CampaignRunner(cfg).run(resume=args.resume)
        print(f"Artifacts written to: {out}")
        return
    if args.command == "doctor":
        raise SystemExit(_doctor(args))
    if args.command == "export-population":
        raise SystemExit(_export_population(args))


if __name__ == "__main__":
    main()
