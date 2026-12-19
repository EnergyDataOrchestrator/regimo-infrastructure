"""Runtime stack management — list, stop, start, restart the running components.

``edo-infra stack …`` answers the steward's standing question: *which software
from this project is running in the background right now?* Two kinds of
components exist:

* **docker** — the compose stack at the edo root (``docker-compose.yml``:
  Kafka bus layer, schema-registry, socket-ux, NovaCrate, bus-view, the
  regimo-core trigger/recorder pair, socket-instrument) and the Fuseki graph
  database (``infrastructure/fuseki-proto``, container ``edo-fuseki-proto``).
  Stop/start/restart delegate to ``docker compose`` with the owning file, so
  the commands behave exactly like hand-typed compose calls.
* **host** — processes running directly on the development machine, detected
  by command-line signature via ``ps``: the local RDMO instance
  (``Servers/rdmo-app``'s ``manage.py runserver``, port 8000) and stray
  ``uvicorn socket_ux`` dev servers (listed for visibility; only the RDMO
  instance has a managed ``start`` — the uvicorn servers belong to whatever
  terminal started them and are reported as unmanaged).

Discovery is read-only; every mutation goes through the component's own
manager (compose file or process signal) — this module never touches Docker
objects by raw container id.
"""

from __future__ import annotations

import json
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import click

from .paths import EDO_ROOT, INFRA_DIR

#: the compose stack at the edo checkout root (bus, sockets, core, NovaCrate)
ROOT_COMPOSE_FILE = EDO_ROOT / "docker-compose.yml"
#: the Fuseki graph database compose (own project, fixed container name)
FUSEKI_COMPOSE_FILE = INFRA_DIR / "fuseki-proto" / "docker-compose.yml"
#: container name of the Fuseki service (see the compose file's container_name)
FUSEKI_CONTAINER = "edo-fuseki-proto"
#: compose project name of the root stack (the edo checkout directory name)
ROOT_PROJECT_PREFIX = "edo-fresh-"


@dataclass
class Component:
    """One running piece of project software."""

    name: str
    kind: str  # "docker" | "host"
    detail: str  # human-readable origin (compose service, process cmdline …)
    status: str
    managed: bool = True  # host processes without a start story are unmanaged


# -- subprocess plumbing (thin, so tests can monkeypatch) ---------------------


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True)


def _docker_ps() -> list[dict[str, str]]:
    """All Docker containers as parsed ``docker ps`` JSON rows (running only)."""
    result = _run(["docker", "ps", "--format", "{{json .}}"])
    if result.returncode != 0:
        raise click.ClickException(
            "docker is not reachable: " + (result.stderr.strip() or "unknown error"))
    rows: list[dict[str, str]] = []
    for line in result.stdout.splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _host_processes() -> list[tuple[int, str]]:
    """``(pid, command)`` of all processes (one ``ps`` call)."""
    result = _run(["ps", "ax", "-o", "pid=,command="])
    processes: list[tuple[int, str]] = []
    for line in result.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        pid, _, command = line.partition(" ")
        if pid.isdigit():
            processes.append((int(pid), command))
    return processes


# -- discovery ----------------------------------------------------------------


def classify_container(container_name: str) -> str | None:
    """The component name of a container, or ``None`` when it is not ours.

    ``edo-fresh-<service>-1`` → ``<service>`` (the root compose project),
    ``edo-fuseki-proto`` → ``fuseki``.
    """
    if container_name == FUSEKI_CONTAINER:
        return "fuseki"
    if container_name.startswith(ROOT_PROJECT_PREFIX) and container_name.endswith("-1"):
        return container_name[len(ROOT_PROJECT_PREFIX):-2]
    return None


def compose_target(component: str) -> tuple[Path, str] | None:
    """The ``(compose_file, service)`` that manages a docker component."""
    if component == "fuseki":
        return FUSEKI_COMPOSE_FILE, "fuseki"
    return ROOT_COMPOSE_FILE, component


def compose_services(compose_file: Path = ROOT_COMPOSE_FILE) -> list[str]:
    """Service names declared under ``services:`` in a compose file.

    Read with a deliberately small line parser (no PyYAML dependency):
    service keys are the two-space indented ``name:`` entries of the
    top-level ``services:`` block.
    """
    try:
        lines = compose_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    services: list[str] = []
    in_services = False
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line[0].isspace():
            in_services = stripped == "services:"
            continue
        if not in_services:
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent != 2 or ":" not in stripped:
            continue
        key = stripped.split(":", 1)[0].strip()
        if key:
            services.append(key)
    return services


def is_compose_service(component: str) -> bool:
    """Whether a component name is a service of its owning compose file."""
    target = compose_target(component)
    if target is None:
        return False
    compose_file, service = target
    return service in compose_services(compose_file)


def _host_matches(command: str) -> tuple[str, str] | None:
    """Component name + detail for a host process command line (or None)."""
    if "manage.py runserver" in command and "rdmo-app" in command:
        return "rdmo-app", command
    if "uvicorn" in command and "socket_ux" in command:
        return "socket-ux-host", command
    return None


def discover() -> list[Component]:
    """Every running project component, docker first, then host processes."""
    components: list[Component] = []
    seen: set[str] = set()

    for row in sorted(_docker_ps(), key=lambda r: r.get("Names", "")):
        name = classify_container(row.get("Names", ""))
        if name is None:
            continue
        seen.add(name)
        components.append(Component(
            name=name,
            kind="docker",
            detail=f"container {row.get('Names', '?')} · image {row.get('Image', '?')}",
            status=row.get("Status", "?"),
        ))

    for pid, command in _host_processes():
        match = _host_matches(command)
        if match is None:
            continue
        name, detail = match
        if name in seen:
            continue  # the dockerised component wins; a stray host twin is noise
        seen.add(name)
        # The dev uvicorn servers have no start story here — listed, unmanaged.
        managed = name == "rdmo-app"
        components.append(Component(
            name=name,
            kind="host",
            detail=f"pid {pid} · {detail}",
            status="running (host process)",
            managed=managed,
        ))

    return components


def find(name: str) -> Component:
    """One component by name; a loud click error when it is not running."""
    for component in discover():
        if component.name == name:
            return component
    running = ", ".join(c.name for c in discover()) or "(nothing running)"
    raise click.ClickException(
        f"component {name!r} is not running. Running components: {running}")


def _host_pids(name: str) -> list[int]:
    """PIDs of the host processes belonging to a component."""
    return [pid for pid, command in _host_processes()
            if (_host_matches(command) or (None, None))[0] == name]


# -- mutations ----------------------------------------------------------------


def _compose(*args: str, compose_file: Path = ROOT_COMPOSE_FILE) -> None:
    result = _run(["docker", "compose", "-f", str(compose_file), *args])
    if result.returncode != 0:
        raise click.ClickException(result.stderr.strip() or "docker compose failed")
    if result.stdout.strip():
        click.echo(result.stdout.strip())


def stop(name: str) -> str:
    """Stop one component through its own manager."""
    component = find(name)
    if component.kind == "docker":
        target = compose_target(component.name)
        assert target is not None
        _compose("stop", target[1], compose_file=target[0])
        return f"stopped {component.name} (docker compose stop)"
    pids = _host_pids(component.name)
    if not pids:
        raise click.ClickException(f"no process found for {component.name!r}")
    for pid in pids:
        _signal(pid, signal.SIGTERM)
    return f"sent SIGTERM to {component.name} (pid {' '.join(map(str, pids))})"


def start(name: str) -> str:
    """Start one component through its own manager."""
    if name == "rdmo-app":
        app_dir = INFRA_DIR / "Servers" / "rdmo-app"
        log_file = app_dir / "runserver.log"
        if _host_pids("rdmo-app"):
            raise click.ClickException("rdmo-app is already running")
        result = _run([
            "sh", "-c",
            f"cd '{app_dir}' && nohup ./env/bin/python manage.py runserver "
            f">> '{log_file}' 2>&1 & echo $!",
        ])
        if result.returncode != 0:
            raise click.ClickException(result.stderr.strip() or "start failed")
        return (f"started rdmo-app (pid {result.stdout.strip()}, detached; "
                f"log: {log_file})")
    running = next((c for c in discover() if c.name == name), None)
    if running is not None and running.kind != "docker":
        raise click.ClickException(
            f"{running.name!r} is a host process without a start story — "
            "start it from the terminal that owns it")
    target = compose_target(name)
    assert target is not None
    compose_file, service = target
    known = compose_services(compose_file)
    if service not in known:
        listed = ", ".join(known) or "(none)"
        raise click.ClickException(
            f"{name!r} is not a docker compose service in {compose_file}. "
            f"Known services: {listed}")
    if name == "regimo-core-trigger":
        click.echo("NOTE: regimo-core-trigger needs RDMO_API_TOKEN in the "
                   "environment (pass it inline on docker compose up).", err=True)
    _compose("up", "-d", service, compose_file=compose_file)
    return f"started {name} (docker compose up -d)"


def restart(name: str) -> str:
    """Stop then start one component."""
    component = find(name)
    if component.kind == "docker":
        target = compose_target(component.name)
        assert target is not None
        _compose("restart", target[1], compose_file=target[0])
        return f"restarted {component.name} (docker compose restart)"
    stop(component.name)
    time.sleep(1.0)  # let the port free up before the new bind
    return start(component.name)


def _signal(pid: int, sig: int) -> None:
    import os

    os.kill(pid, sig)
