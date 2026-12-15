"""Every setting the backend reads from the environment, in one place, with its default.

.env.example documents them for people; this module is where the code reads them. Each value is
read from the environment when it is used, so a test that sets a variable, or a restart with a
new .env, takes effect. Modules that keep a value as a constant (the model paths, for example)
copy it once at import, as they did before.
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models"


def _text(name: str, default: str = "") -> str:
    return os.getenv(name, default)


def _path(name: str, default: Path) -> Path:
    # An empty value means "use the default", as for any unset variable.
    return Path(os.getenv(name) or default)


def _on(name: str, default: bool = True) -> bool:
    # Only "0" turns a setting off, so an unset or misspelt value keeps the safe default.
    return os.getenv(name, "1" if default else "0") != "0"


class Settings:
    # The database (backend/app/database/init.sql creates and seeds `ase3`).
    @property
    def mysql(self) -> dict:
        return {
            "host": _text("MYSQL_HOST", "127.0.0.1"),
            "port": int(_text("MYSQL_PORT", "3306")),
            "user": _text("MYSQL_USER", "ase"),
            "password": _text("MYSQL_PASSWORD", "ase"),
            "database": _text("MYSQL_DATABASE", "ase3"),
        }

    # Sessions and roles.
    @property
    def session_cookie_secure(self) -> bool:
        """Send the session cookie over HTTPS only. Set SESSION_COOKIE_SECURE=0 for local HTTP."""
        return _on("SESSION_COOKIE_SECURE")

    @property
    def sign_reviewers(self) -> set[str]:
        """Usernames (comma-separated, any case) who always review sign corrections."""
        return {
            name.strip().casefold() for name in _text("SIGN_REVIEWERS").split(",") if name.strip()
        }

    # Storage and links.
    @property
    def tablet_storage_dir(self) -> Path:
        """Where uploaded images are kept; back it up with the database."""
        return _path("TABLET_STORAGE_DIR", ROOT / "storage" / "tablets")

    @property
    def public_url(self) -> str:
        """The site's address for permalinks and exports (no trailing slash); empty: relative."""
        return _text("PUBLIC_URL").rstrip("/")

    @property
    def benchmark_history_dir(self) -> Path:
        return _path("BENCHMARK_HISTORY_DIR", ROOT / "benchmark" / "history")

    # The models.
    @property
    def preload_models(self) -> bool:
        """Load the models in the background at startup (the tests turn it off)."""
        return _on("PRELOAD_MODELS")

    @property
    def sign_detector_weights(self) -> Path:
        return _path("SIGN_DETECTOR_WEIGHTS", MODELS / "linear_a_signs.pt")

    @property
    def sign_classifier_weights(self) -> Path:
        return _path("SIGN_CLASSIFIER_WEIGHTS", MODELS / "linear_a_classifier.pt")

    @property
    def sign_reader_config(self) -> Path:
        return _path("SIGN_READER_CONFIG", MODELS / "linear_a_reader.json")

    @property
    def inference_threads(self) -> int:
        return int(_text("INFERENCE_THREADS", "2"))

    @property
    def glyph_embeddings(self) -> Path:
        return _path("GLYPH_EMBEDDINGS", MODELS / "glyph_embeddings.npz")

    @property
    def disagreement_file(self) -> Path:
        return _path("DISAGREEMENT_FILE", MODELS / "disagreement.json")


settings = Settings()
