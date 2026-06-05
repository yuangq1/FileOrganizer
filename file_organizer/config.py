"""Configuration management for File Organizer.

Stores settings in ~/.file_organizer/config.json
Reads DEEPSEEK_API_KEY from .env file or environment.
"""

import json
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


# Path to config directory and file
CONFIG_DIR = Path.home() / ".file_organizer"
CONFIG_FILE = CONFIG_DIR / "config.json"

# Default vault location
DEFAULT_VAULT = Path.home() / "FileVault"


class Config:
    """Manages persistent configuration for File Organizer."""

    def __init__(self):
        self._data: dict = {}
        self._load()

    # ------------------------------------------------------------------
    # Public properties
    # ------------------------------------------------------------------

    @property
    def is_initialized(self) -> bool:
        """Whether the user has run 'init' successfully."""
        return CONFIG_FILE.exists() and bool(self._data.get("vault_path"))

    @property
    def vault_path(self) -> Path:
        """Path to the main FileVault folder."""
        raw = self._data.get("vault_path", str(DEFAULT_VAULT))
        return Path(raw).expanduser().resolve()

    @property
    def trash_path(self) -> Path:
        """Path to the soft-delete trash folder inside the vault."""
        return self.vault_path / ".trash"

    @property
    def index_db_path(self) -> Path:
        """Path to the SQLite index database."""
        return self.vault_path / ".index.db"

    @property
    def api_key(self) -> Optional[str]:
        """DeepSeek API key from environment."""
        # Try loading from project .env first, then from home config .env
        load_dotenv()
        load_dotenv(CONFIG_DIR / ".env")
        return os.getenv("DEEPSEEK_API_KEY")

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def initialize(self, vault_path: str, api_key: str) -> None:
        """Run first-time setup: persist vault path and API key.

        Args:
            vault_path: Absolute or relative path to the vault folder.
            api_key: DeepSeek API key to store in config-level .env.
        """
        vault = Path(vault_path).expanduser().resolve()

        # Persist config
        self._data["vault_path"] = str(vault)
        self._save()

        # Ensure config directory exists
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)

        # Write API key to config-level .env
        env_path = CONFIG_DIR / ".env"
        env_path.write_text(f"DEEPSEEK_API_KEY={api_key}\n", encoding="utf-8")

        # Create vault structure
        vault.mkdir(parents=True, exist_ok=True)
        self.trash_path.mkdir(parents=True, exist_ok=True)

    def update_vault_path(self, new_path: str) -> None:
        """Change the vault location."""
        self._data["vault_path"] = str(Path(new_path).expanduser().resolve())
        self._save()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _load(self) -> None:
        """Load config from disk, or set empty defaults."""
        if CONFIG_FILE.exists():
            try:
                self._data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                self._data = {}
        else:
            self._data = {}

    def _save(self) -> None:
        """Persist current config to disk."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
