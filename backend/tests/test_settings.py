"""backend/app/settings.py: defaults, overrides, and values read when used."""

from backend.app.settings import MODELS, ROOT, settings


def test_defaults(monkeypatch):
    for name in ("MYSQL_PORT", "SESSION_COOKIE_SECURE", "SIGN_REVIEWERS", "TABLET_STORAGE_DIR"):
        monkeypatch.delenv(name, raising=False)
    assert settings.mysql["port"] == 3306
    assert settings.session_cookie_secure is True
    assert settings.sign_reviewers == set()
    assert settings.tablet_storage_dir == ROOT / "storage" / "tablets"
    assert settings.sign_detector_weights == MODELS / "linear_a_signs.pt"


def test_the_environment_is_read_when_a_value_is_used(monkeypatch):
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "0")
    monkeypatch.setenv("SIGN_REVIEWERS", " Anouk, dev ,,")
    monkeypatch.setenv("PUBLIC_URL", "https://linear-a.example.org/")
    assert settings.session_cookie_secure is False
    assert settings.sign_reviewers == {"anouk", "dev"}
    assert settings.public_url == "https://linear-a.example.org"


def test_an_empty_path_means_the_default(monkeypatch, tmp_path):
    monkeypatch.setenv("BENCHMARK_HISTORY_DIR", "")
    assert settings.benchmark_history_dir == ROOT / "benchmark" / "history"
    monkeypatch.setenv("BENCHMARK_HISTORY_DIR", str(tmp_path))
    assert settings.benchmark_history_dir == tmp_path
