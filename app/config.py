"""YAML configuration with environment-variable overrides."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

import yaml

DEFAULT_ORIGINALS_DIR = Path("data/originals")
DEFAULT_APP_STATE_DIR = Path("data/app-state")


class ConfigError(ValueError):
    """Raised when the application configuration is invalid."""


@dataclass(frozen=True)
class AppConfig:
    """Resolved paths used by the application."""

    originals_dir: Path
    app_state_dir: Path
    config_path: Path | None = None

    @property
    def database_path(self) -> Path:
        """The disposable SQLite database lives in the app-state directory."""

        return self.app_state_dir / "knowledge.db"


def _read_yaml(path: Path) -> dict:
    try:
        with path.open(encoding="utf-8") as stream:
            value = yaml.safe_load(stream)
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {path}: {exc}") from exc

    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ConfigError(f"Configuration in {path} must be a mapping")
    return value


def _resolve_path(value: object, base_dir: Path, setting: str) -> Path:
    if value is None or not str(value).strip():
        raise ConfigError(f"{setting} must not be empty")

    path = Path(os.path.expanduser(str(value)))
    if not path.is_absolute():
        path = base_dir / path
    return path.resolve()


def load_config(
    config_path: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> AppConfig:
    """Load configuration and return absolute, resolved paths.

    ``CONFIG_PATH`` (or the explicit ``config_path`` argument) selects a YAML
    file. If neither is supplied, ``config.yaml`` is used when it exists.
    ``ORIGINALS_DIR`` and ``APP_STATE_DIR`` override the corresponding YAML
    values. Relative YAML paths are resolved relative to that YAML file;
    relative environment overrides are resolved relative to the current
    working directory.
    """

    env = os.environ if environ is None else environ
    explicit_path = config_path is not None or "CONFIG_PATH" in env
    selected_path = config_path or env.get("CONFIG_PATH")
    if selected_path is None and Path("config.yaml").is_file():
        selected_path = Path("config.yaml")

    path: Path | None = None
    values: dict = {}
    if selected_path is not None:
        path = Path(selected_path).expanduser().resolve()
        if not path.is_file():
            if explicit_path:
                raise ConfigError(f"Configuration file not found: {path}")
            path = None
        else:
            values = _read_yaml(path)

    # Also accept a ``paths`` mapping for callers that prefer grouping paths;
    # top-level keys remain the canonical configuration format.
    grouped_paths = values.get("paths", {})
    if grouped_paths is not None and not isinstance(grouped_paths, dict):
        raise ConfigError("paths must be a mapping")
    grouped_paths = grouped_paths or {}

    originals_value = values.get(
        "originals_dir", grouped_paths.get("originals_dir", DEFAULT_ORIGINALS_DIR)
    )
    app_state_value = values.get(
        "app_state_dir", grouped_paths.get("app_state_dir", DEFAULT_APP_STATE_DIR)
    )

    # Use separate bases when one value comes from YAML and the other from the
    # environment. The common case (both from the same source) stays simple.
    config_base = path.parent if path is not None else Path.cwd()
    cwd = Path.cwd()
    originals_base = cwd if "ORIGINALS_DIR" in env else config_base
    app_state_base = cwd if "APP_STATE_DIR" in env else config_base
    if "ORIGINALS_DIR" in env:
        originals_value = env["ORIGINALS_DIR"]
    if "APP_STATE_DIR" in env:
        app_state_value = env["APP_STATE_DIR"]

    return AppConfig(
        originals_dir=_resolve_path(originals_value, originals_base, "originals_dir"),
        app_state_dir=_resolve_path(app_state_value, app_state_base, "app_state_dir"),
        config_path=path,
    )


# A short alias is useful to callers that prefer ``Config`` in type annotations.
Config = AppConfig
