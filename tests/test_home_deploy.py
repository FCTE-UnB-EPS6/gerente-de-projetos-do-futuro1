"""Exercita atualização e recuperação sem acesso a um host Docker."""

import importlib.util
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

source = Path(__file__).resolve().parents[1] / "deploy" / "home" / "deploy.py"
spec = importlib.util.spec_from_file_location("gpf_home_deploy", source)
assert spec is not None and spec.loader is not None
home = importlib.util.module_from_spec(spec)
spec.loader.exec_module(home)
prefix = "ghcr.io/fcte-unb-eps6/gerente-de-projetos-do-futuro1@sha256:"
old = prefix + "a" * 64
new = prefix + "b" * 64
up = ("up", "-d", "--wait", "--wait-timeout", "75", "--pull", "never", "api")


@pytest.fixture
def state(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[Mock, Mock]:
    compose = Mock()
    previous = Mock(return_value=old)
    monkeypatch.setattr(home, "compose", compose)
    monkeypatch.setattr(home, "previous_image", previous)
    monkeypatch.setattr(home, "ROOT", tmp_path)
    return compose, previous


def test_deploy_uses_digest_and_waits_for_health(state: tuple[Mock, Mock]) -> None:
    compose, _ = state
    home.promote("homologacao", new)
    assert [call.args for call in compose.call_args_list] == [
        ("homologacao", new, "pull", "api"),
        ("homologacao", new, *up),
    ]


def test_unhealthy_release_rolls_back_to_previous_digest(state: tuple[Mock, Mock]) -> None:
    compose, _ = state
    compose.side_effect = ["", subprocess.CalledProcessError(1, "compose"), ""]
    with pytest.raises(subprocess.CalledProcessError):
        home.promote("producao", new)
    compose.assert_called_with("producao", old, *up)


def test_unhealthy_first_deploy_stops_only_gpf(state: tuple[Mock, Mock]) -> None:
    compose, previous = state
    previous.return_value = None
    compose.side_effect = ["", subprocess.CalledProcessError(1, "compose"), ""]
    with pytest.raises(subprocess.CalledProcessError):
        home.promote("homologacao", new)
    compose.assert_called_with("homologacao", new, "stop", "api")


def test_failed_pull_does_not_restart_running_service(state: tuple[Mock, Mock]) -> None:
    compose, _ = state
    compose.side_effect = subprocess.CalledProcessError(1, "compose")
    with pytest.raises(subprocess.CalledProcessError):
        home.promote("producao", new)
    compose.assert_called_once_with("producao", new, "pull", "api")


@pytest.mark.parametrize("invalid", ["gpf:latest", "ghcr.io/outro/gpf@" + old.split("@")[1]])
def test_rejects_image_outside_repository_or_without_digest(state: tuple[Mock, Mock], invalid: str) -> None:
    compose, previous = state
    with pytest.raises(ValueError, match="SHA-256"):
        home.promote("producao", invalid)
    compose.assert_not_called()
    previous.assert_not_called()
