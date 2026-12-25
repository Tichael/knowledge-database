from pathlib import Path

import pytest

from app.config import ConfigError, load_config


def test_yaml_paths_are_resolved_relative_to_config_file(tmp_path: Path):
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        "originals_dir: ./originals\napp_state_dir: ./state\n", encoding="utf-8"
    )

    config = load_config(config_file, environ={})

    assert config.originals_dir == tmp_path / "originals"
    assert config.app_state_dir == tmp_path / "state"
    assert config.database_path == tmp_path / "state" / "knowledge.db"
    assert config.config_path == config_file.resolve()


def test_environment_overrides_yaml_and_relative_env_paths(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        "originals_dir: ./yaml-originals\napp_state_dir: ./yaml-state\n",
        encoding="utf-8",
    )

    config = load_config(
        config_file,
        environ={
            "ORIGINALS_DIR": "env-originals",
            "APP_STATE_DIR": str(tmp_path / "env-state"),
        },
    )

    assert config.originals_dir == tmp_path / "env-originals"
    assert config.app_state_dir == tmp_path / "env-state"


def test_config_path_can_come_from_environment(tmp_path: Path):
    config_file = tmp_path / "settings.yaml"
    config_file.write_text("originals_dir: /srv/originals\n", encoding="utf-8")

    config = load_config(environ={"CONFIG_PATH": str(config_file)})

    assert config.originals_dir == Path("/srv/originals")
    assert config.app_state_dir == tmp_path / "data" / "app-state"


def test_missing_explicit_config_is_an_error(tmp_path: Path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "missing.yaml", environ={})


def test_defaults_do_not_require_a_config_file(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    config = load_config(environ={})

    assert config.originals_dir == tmp_path / "data" / "originals"
    assert config.app_state_dir == tmp_path / "data" / "app-state"
    assert config.config_path is None
