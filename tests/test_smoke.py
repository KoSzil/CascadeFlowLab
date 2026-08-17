from pathlib import Path

from cascadeflow.config import load_config
from cascadeflow.orchestration.runner import CampaignRunner


def test_smoke_campaign(tmp_path):
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "configs" / "smoke.yaml")
    cfg["output_dir"] = str(tmp_path)
    cfg["run_id"] = "pytest_smoke"
    out = CampaignRunner(cfg).run()
    assert (out / "population.json").exists()
    assert (out / "history.csv").exists()
    assert (out / "convergence.png").exists()
