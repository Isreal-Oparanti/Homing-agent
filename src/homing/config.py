"""Settings, read from .env and the environment. See .env.example for every key."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TOKEN_BUDGET = 2_000_000


@dataclass(frozen=True)
class Settings:
    home: Path
    model_base_url: str
    model_api_key: str
    model_sort: str
    model_judge: str
    token_budget: int
    timezone: str
    telegram_bot_token: str
    student_telegram_id: str
    data_dir: Path | None

    @property
    def db_path(self) -> Path:
        return self.home / "homing.db"

    @property
    def library_dir(self) -> Path:
        return self.home / "library"

    @property
    def traces_dir(self) -> Path:
        return self.home / "traces"

    @property
    def calendar_path(self) -> Path:
        return self.home / "calendar.ics"

    @property
    def stop_file(self) -> Path:
        return self.home / "STOP"


def read_env_file(path: Path) -> dict[str, str]:
    """KEY=value lines. Blank lines and # comments are skipped; surrounding quotes are dropped."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_settings(
    env_file: Path | None = Path(".env"), environ: Mapping[str, str] | None = None
) -> Settings:
    """The environment wins over .env, so a judge can override one key without editing files."""
    values = read_env_file(env_file) if env_file else {}
    values.update({k: v for k, v in (os.environ if environ is None else environ).items() if v})

    def get(key: str, default: str = "") -> str:
        return values.get(key, default).strip()

    budget = get("HOMING_TOKEN_BUDGET")
    data_dir = get("HOMING_DATA_DIR")
    return Settings(
        home=Path(get("HOMING_HOME", ".homing")),
        model_base_url=get("MODEL_BASE_URL", "https://api.meta.ai/v1"),
        model_api_key=get("MODEL_API_KEY"),
        model_sort=get("MODEL_SORT", "muse-spark-1.3"),  # eval E1: Ember missed 3 of 14 deadlines
        model_judge=get("MODEL_JUDGE", "muse-spark-1.3"),
        token_budget=int(budget) if budget.isdigit() else DEFAULT_TOKEN_BUDGET,
        timezone=get("HOMING_TIMEZONE", "Africa/Lagos"),
        telegram_bot_token=get("TELEGRAM_BOT_TOKEN"),
        student_telegram_id=get("HOMING_STUDENT_TELEGRAM_ID"),
        data_dir=Path(data_dir) if data_dir else None,
    )
