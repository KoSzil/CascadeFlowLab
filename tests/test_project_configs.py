from pathlib import Path

import yaml

from cascadeflow.config import load_config


def test_all_configs_parse_and_have_three_fidelities():
    root = Path(__file__).resolve().parents[1]
    for path in sorted((root / "configs").glob("*.yaml")):
        cfg = load_config(path)
        assert set(cfg["fidelities"]) == {"coarse", "medium", "fine"}, path
        assert cfg["campaign"]["max_iterations"] >= 1


def test_docker_compose_has_required_services():
    root = Path(__file__).resolve().parents[1]
    compose = yaml.safe_load((root / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]
    assert {"db", "demo", "notebook", "openfoam-demo"} <= set(services)
    assert services["db"]["healthcheck"]
    assert "service_healthy" in str(services["demo"]["depends_on"])
    assert "service_healthy" in str(services["openfoam-demo"]["depends_on"])
