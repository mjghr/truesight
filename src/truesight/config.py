"""Central configuration, loaded from environment / ``.env``.

All settings are namespaced with the ``DOTA__`` prefix so they never collide
with unrelated environment variables. Importing :data:`settings` anywhere gives
a single validated, typed config object — secrets never get hardcoded.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings.

    Values come from environment variables (prefix ``DOTA__``) or a local
    ``.env`` file. Example: ``DOTA__REQUESTS_PER_MINUTE=30``.
    """

    model_config = SettingsConfigDict(
        env_prefix="DOTA__",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- OpenDota API ---
    opendota_base_url: str = "https://api.opendota.com/api"
    opendota_api_key: str = ""
    requests_per_minute: int = Field(default=60, gt=0)

    # --- Storage (used from Phase 1 onward) ---
    database_url: str = "postgresql://dota:dota@localhost:5432/dota"

    # --- Reproducibility ---
    random_seed: int = 42


def get_settings() -> Settings:
    """Return application settings.

    Kept as a function (not just a module global) so tests can build settings
    with overrides without mutating global state.
    """
    return Settings()


settings = get_settings()
