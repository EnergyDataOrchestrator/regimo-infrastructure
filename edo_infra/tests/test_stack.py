"""Unit tests for the runtime stack module (edo_infra.stack).

All mock tests: the ``ps``/``docker ps`` outputs are canned strings, so no
Docker daemon and no real processes are needed. The signal path is stubbed to
record instead of kill.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

import click
import pytest
from click.testing import CliRunner

from edo_infra import stack


DOCKER_PS = "\n".join([
    '{"Names": "edo-fresh-kafka-1", "Image": "confluentinc/cp-kafka:7.5.0", "Status": "Up 13 days"}',
    '{"Names": "edo-fresh-socket-ux-1", "Image": "edo-fresh-socket-ux", "Status": "Up 7 hours"}',
    '{"Names": "edo-fuseki-proto", "Image": "edo-fuseki-proto:jena-5.1.0-full", "Status": "Up 2 weeks (healthy)"}',
    '{"Names": "some-foreign-container", "Image": "nginx", "Status": "Up 1 hour"}',
])

PS_AX = "\n".join([
    "  89829 /Users/me/edo-fresh/infrastructure/Servers/rdmo-app/env/bin/python manage.py runserver",
    "  85272 python manage.py runserver",
    "  98336 /Users/me/old-edo/components/socket-ux/.venv/bin/python .venv/bin/uvicorn socket_ux.api:app --port 8090",
    "  12345 /usr/sbin/cfprefsd",
])


@dataclass
class FakeResult:
    """Stand-in for subprocess.CompletedProcess."""

    returncode: int = 0
    stdout: str = ""
    stderr: str = ""


@pytest.fixture()
def fake_processes(monkeypatch):
    """Canned docker ps + ps output, plus a recorded compose-call log."""
    calls: list[list[str]] = []

    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:3] == ["docker", "ps", "--format"]:
            return FakeResult(stdout=DOCKER_PS)
        if cmd[:2] == ["ps", "ax"]:
            return FakeResult(stdout=PS_AX)
        return FakeResult()

    monkeypatch.setattr(stack, "_run", fake_run)
    return calls


def test_classify_container_maps_known_names():
    assert stack.classify_container("edo-fresh-kafka-1") == "kafka"
    assert stack.classify_container("edo-fresh-regimo-core-trigger-1") == "regimo-core-trigger"
    assert stack.classify_container("edo-fuseki-proto") == "fuseki"
    assert stack.classify_container("some-foreign-container") is None
    assert stack.classify_container("edo-fresh-x") is None  # no compose suffix


def test_compose_target_routes_to_the_owning_file():
    assert stack.compose_target("kafka") == (stack.ROOT_COMPOSE_FILE, "kafka")
    assert stack.compose_target("fuseki") == (stack.FUSEKI_COMPOSE_FILE, "fuseki")


def test_discover_lists_docker_and_host_components(fake_processes):
    components = {c.name: c for c in stack.discover()}
    # docker components, foreign containers filtered out
    assert set(components) == {"kafka", "socket-ux", "fuseki", "rdmo-app", "socket-ux-host"}
    assert components["kafka"].kind == "docker"
    assert components["kafka"].status == "Up 13 days"
    assert components["fuseki"].detail.startswith("container edo-fuseki-proto")
    # host components: runserver detected via its rdmo-app signature
    assert components["rdmo-app"].kind == "host"
    assert components["rdmo-app"].managed is True
    # stray uvicorn dev servers are listed but unmanaged
    assert components["socket-ux-host"].managed is False


def test_find_error_names_the_running_components(fake_processes):
    with pytest.raises(click.ClickException) as excinfo:
        stack.find("novacrate")
    assert "novacrate" in str(excinfo.value)
    assert "kafka" in str(excinfo.value)  # the running list helps


def test_stop_delegates_to_the_owning_compose_file(fake_processes):
    message = stack.stop("fuseki")
    compose_cmd = [c for c in fake_processes if c[:2] == ["docker", "compose"]][-1]
    assert compose_cmd[3] == str(stack.FUSEKI_COMPOSE_FILE)
    assert compose_cmd[-2:] == ["stop", "fuseki"]
    assert "stopped fuseki" in message


def test_stop_sends_sigterm_to_host_processes(fake_processes, monkeypatch):
    sent: list[tuple[int, int]] = []
    monkeypatch.setattr(stack, "_signal", lambda pid, sig: sent.append((pid, sig)))
    stack.stop("rdmo-app")
    # only the parent process matches the rdmo-app signature; the bare
    # ``python manage.py runserver`` child carries no identifying path
    assert {pid for pid, _ in sent} == {89829}
    assert all(sig == 15 for _, sig in sent)


def test_start_rdmo_app_launches_detached_runserver(fake_processes, monkeypatch):
    monkeypatch.setattr(stack, "_host_pids", lambda name: [])  # not running yet
    message = stack.start("rdmo-app")
    assert "started rdmo-app" in message
    assert "runserver.log" in message
    sh_cmds = [cmd for cmd in fake_processes if cmd[0] == "sh"]
    assert sh_cmds and "nohup" in sh_cmds[0][2] and "manage.py runserver" in sh_cmds[0][2]


def test_start_refuses_unmanaged_host_component(fake_processes):
    with pytest.raises(click.ClickException, match="start story"):
        stack.start("socket-ux-host")


def test_start_docker_component_uses_compose_up(fake_processes):
    message = stack.start("kafka")
    compose_cmd = [c for c in fake_processes if c[:2] == ["docker", "compose"]][-1]
    assert compose_cmd[-3:] == ["up", "-d", "kafka"]
    assert "started kafka" in message


def test_compose_services_reads_root_services():
    services = stack.compose_services(stack.ROOT_COMPOSE_FILE)
    assert "novacrate-pigeon" in services
    assert "kafka" in services
    assert "default" not in services  # network block, not a service


def test_start_stopped_docker_component_uses_compose_up(fake_processes):
    # novacrate-pigeon is a compose service but is not in the canned docker ps
    message = stack.start("novacrate-pigeon")
    compose_cmd = [c for c in fake_processes if c[:2] == ["docker", "compose"]][-1]
    assert compose_cmd[-3:] == ["up", "-d", "novacrate-pigeon"]
    assert compose_cmd[3] == str(stack.ROOT_COMPOSE_FILE)
    assert "started novacrate-pigeon" in message


def test_start_unknown_docker_component_is_rejected_before_compose(fake_processes):
    with pytest.raises(click.ClickException, match="not a docker compose service"):
        stack.start("does-not-exist")
    assert not [c for c in fake_processes if c[:2] == ["docker", "compose"]]


def test_restart_host_component_is_stop_then_start(fake_processes, monkeypatch):
    sequence: list[str] = []
    monkeypatch.setattr(stack, "stop", lambda name: sequence.append(f"stop:{name}") or "stopped")
    monkeypatch.setattr(stack, "start", lambda name: sequence.append(f"start:{name}") or "started")
    stack.restart("rdmo-app")
    assert sequence == ["stop:rdmo-app", "start:rdmo-app"]


def test_cli_stack_list_renders_components(fake_processes):
    from edo_infra.cli import cli

    result = CliRunner().invoke(cli, ["stack", "list"])
    assert result.exit_code == 0
    assert "kafka" in result.output
    assert "fuseki" in result.output
    assert "rdmo-app" in result.output
    assert "unmanaged" in result.output  # the stray uvicorn is flagged


def test_cli_stack_stop_rejects_unknown_component(fake_processes):
    from edo_infra.cli import cli

    result = CliRunner().invoke(cli, ["stack", "stop", "does-not-exist"])
    assert result.exit_code != 0
    assert "not running" in result.output
