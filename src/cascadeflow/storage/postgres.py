from __future__ import annotations

import json
import time

import numpy as np

from cascadeflow.domain.types import ChannelParams, FidelitySpec, HistoryRow, PlannerDecision, SimulationResult
from cascadeflow.storage.base import ExperimentStore


_SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS runs (
        run_id TEXT PRIMARY KEY,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        config JSONB NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS simulations (
        id BIGSERIAL PRIMARY KEY,
        run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
        iteration INTEGER NOT NULL,
        param_key TEXT NOT NULL,
        height_m DOUBLE PRECISION NOT NULL,
        pressure_drop_kin DOUBLE PRECISION NOT NULL,
        fidelity_name TEXT NOT NULL,
        fidelity_level INTEGER NOT NULL,
        nx INTEGER NOT NULL,
        ny INTEGER NOT NULL,
        residual_tolerance DOUBLE PRECISION NOT NULL,
        relative_cost DOUBLE PRECISION NOT NULL,
        backend TEXT NOT NULL,
        converged BOOLEAN NOT NULL,
        sample_y JSONB NOT NULL,
        velocity JSONB NOT NULL,
        target_mismatch DOUBLE PRECISION NOT NULL,
        case_path TEXT NOT NULL DEFAULT '',
        metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        UNIQUE(run_id, param_key, fidelity_name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS planner_decisions (
        id BIGSERIAL PRIMARY KEY,
        run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
        iteration INTEGER NOT NULL,
        selected_code TEXT NOT NULL,
        selected_option JSONB NOT NULL,
        rationale TEXT NOT NULL,
        raw_samples JSONB NOT NULL,
        used_fallback BOOLEAN NOT NULL,
        reward DOUBLE PRECISION,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        UNIQUE(run_id, iteration)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS campaign_history (
        run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
        iteration INTEGER NOT NULL,
        stage TEXT NOT NULL,
        simulation_calls INTEGER NOT NULL,
        best_predicted_mismatch DOUBLE PRECISION NOT NULL,
        best_observed_mismatch DOUBLE PRECISION NOT NULL,
        mean_uncertainty DOUBLE PRECISION NOT NULL,
        selected_option TEXT NOT NULL,
        selected_fidelity TEXT NOT NULL,
        reward DOUBLE PRECISION NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY(run_id, iteration)
    )
    """,
    "CREATE INDEX IF NOT EXISTS simulations_run_idx ON simulations(run_id, iteration)",
    "CREATE INDEX IF NOT EXISTS decisions_run_idx ON planner_decisions(run_id, iteration)",
]


class PostgresStore(ExperimentStore):
    def __init__(self, database_url: str, startup_timeout_s: float = 45.0):
        self.database_url = database_url
        self.startup_timeout_s = max(float(startup_timeout_s), 1.0)

    def _connect(self):
        import psycopg

        return psycopg.connect(self.database_url, connect_timeout=5)

    def init(self) -> None:
        deadline = time.monotonic() + self.startup_timeout_s
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            try:
                with self._connect() as conn:
                    with conn.cursor() as cur:
                        for statement in _SCHEMA_STATEMENTS:
                            cur.execute(statement)
                return
            except Exception as exc:  # database container may still be starting
                last_error = exc
                time.sleep(1.0)
        raise RuntimeError(
            f"PostgreSQL was not ready within {self.startup_timeout_s:.0f}s: {last_error}"
        ) from last_error

    def ping(self) -> bool:
        try:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    return cur.fetchone()[0] == 1
        except Exception:
            return False

    def reset_run(self, run_id: str) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM runs WHERE run_id=%s", (run_id,))

    def save_run(self, run_id: str, config: dict) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO runs(run_id, config) VALUES (%s, %s::jsonb) "
                    "ON CONFLICT(run_id) DO UPDATE SET config=EXCLUDED.config",
                    (run_id, json.dumps(config)),
                )

    def save_simulation(self, run_id: str, iteration: int, result: SimulationResult, mismatch: float) -> None:
        f = result.fidelity
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO simulations(
                        run_id, iteration, param_key, height_m, pressure_drop_kin,
                        fidelity_name, fidelity_level, nx, ny, residual_tolerance,
                        relative_cost, backend, converged, sample_y, velocity,
                        target_mismatch, case_path, metadata
                    ) VALUES (
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s::jsonb
                    )
                    ON CONFLICT(run_id, param_key, fidelity_name) DO NOTHING
                    """,
                    (
                        run_id, int(iteration), result.params.key(), result.params.height_m,
                        result.params.pressure_drop_kin, f.name, f.level, f.nx, f.ny,
                        f.residual_tolerance, f.relative_cost, result.backend, result.converged,
                        json.dumps(result.sample_y.tolist()), json.dumps(result.velocity.tolist()),
                        float(mismatch), result.case_path, json.dumps(result.metadata or {}),
                    ),
                )

    def load_simulations(self, run_id: str) -> list[SimulationResult]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT height_m, pressure_drop_kin, fidelity_name, fidelity_level,
                           nx, ny, residual_tolerance, relative_cost, backend, converged,
                           sample_y, velocity, case_path, metadata
                    FROM simulations WHERE run_id=%s ORDER BY iteration, id
                    """,
                    (run_id,),
                )
                rows = cur.fetchall()
        out: list[SimulationResult] = []
        for row in rows:
            f = FidelitySpec(str(row[2]), int(row[3]), int(row[4]), int(row[5]), float(row[6]), float(row[7]))
            out.append(SimulationResult(
                params=ChannelParams(float(row[0]), float(row[1])),
                fidelity=f,
                sample_y=np.asarray(row[10], dtype=float),
                velocity=np.asarray(row[11], dtype=float),
                backend=str(row[8]),
                converged=bool(row[9]),
                case_path=str(row[12] or ""),
                metadata=dict(row[13] or {}),
            ))
        return out

    def save_decision(self, run_id: str, iteration: int, decision: PlannerDecision, reward: float | None = None) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO planner_decisions(
                        run_id, iteration, selected_code, selected_option, rationale,
                        raw_samples, used_fallback, reward
                    ) VALUES (%s,%s,%s,%s::jsonb,%s,%s::jsonb,%s,%s)
                    ON CONFLICT(run_id, iteration) DO UPDATE SET
                        selected_code=EXCLUDED.selected_code,
                        selected_option=EXCLUDED.selected_option,
                        rationale=EXCLUDED.rationale,
                        raw_samples=EXCLUDED.raw_samples,
                        used_fallback=EXCLUDED.used_fallback,
                        reward=EXCLUDED.reward
                    """,
                    (
                        run_id, int(iteration), decision.selected_code,
                        json.dumps(decision.option.compact()), decision.rationale,
                        json.dumps(decision.raw_samples), decision.used_fallback,
                        None if reward is None else float(reward),
                    ),
                )

    def load_recent_rewards(self, run_id: str, n: int = 5) -> list[float]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT reward FROM planner_decisions WHERE run_id=%s AND reward IS NOT NULL ORDER BY iteration DESC LIMIT %s",
                    (run_id, int(n)),
                )
                rows = cur.fetchall()
        return [float(r[0]) for r in reversed(rows)]

    def save_history(self, run_id: str, row: HistoryRow) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO campaign_history(
                        run_id, iteration, stage, simulation_calls, best_predicted_mismatch,
                        best_observed_mismatch, mean_uncertainty, selected_option,
                        selected_fidelity, reward
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT(run_id, iteration) DO UPDATE SET
                        stage=EXCLUDED.stage,
                        simulation_calls=EXCLUDED.simulation_calls,
                        best_predicted_mismatch=EXCLUDED.best_predicted_mismatch,
                        best_observed_mismatch=EXCLUDED.best_observed_mismatch,
                        mean_uncertainty=EXCLUDED.mean_uncertainty,
                        selected_option=EXCLUDED.selected_option,
                        selected_fidelity=EXCLUDED.selected_fidelity,
                        reward=EXCLUDED.reward
                    """,
                    (
                        run_id, row.iteration, row.stage, row.simulation_calls,
                        row.best_predicted_mismatch, row.best_observed_mismatch,
                        row.mean_uncertainty, row.selected_option,
                        row.selected_fidelity, row.reward,
                    ),
                )

    def load_history(self, run_id: str) -> list[HistoryRow]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT iteration, stage, simulation_calls, best_predicted_mismatch,
                           best_observed_mismatch, mean_uncertainty, selected_option,
                           selected_fidelity, reward
                    FROM campaign_history WHERE run_id=%s ORDER BY iteration
                    """,
                    (run_id,),
                )
                rows = cur.fetchall()
        return [HistoryRow(*row) for row in rows]

    def last_iteration(self, run_id: str) -> int:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COALESCE(MAX(iteration), 0) FROM planner_decisions WHERE run_id=%s",
                    (run_id,),
                )
                return int(cur.fetchone()[0])
