from pathlib import Path

from health.paths import CAMPAIGN_ID, default_live_dir, default_publish_runs_root, find_repo_root


def test_campaign_id():
    assert CAMPAIGN_ID == "health-logging"


def test_default_live_dir():
    assert default_live_dir().name == "health-logging"
    assert "fluorcam-data" in str(default_live_dir())
    assert "live" in default_live_dir().parts


def test_find_repo_root_from_gateway(tmp_path: Path, monkeypatch):
    repo = tmp_path / "FluorCam"
    (repo / "data" / "campaigns" / "health-logging" / "runs").mkdir(parents=True)
    (repo / "instrument" / "gateway").mkdir(parents=True)
    monkeypatch.chdir(repo / "instrument" / "gateway")
    assert find_repo_root() == repo.resolve()


def test_default_publish_runs_root_uses_repo(monkeypatch, tmp_path: Path):
    repo = tmp_path / "FluorCam"
    runs = repo / "data" / "campaigns" / "health-logging" / "runs"
    runs.mkdir(parents=True)
    monkeypatch.setenv("FLUORCAM_REPO_ROOT", str(repo))
    assert default_publish_runs_root() == runs.resolve()
