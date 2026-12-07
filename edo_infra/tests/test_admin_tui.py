"""Unit tests for the edo-infra admin TUI (transformation registry browser,
CF2-012-T04).

All mock tests: the registry is exercised over temp roots and the real
canonical roots of the edo checkout; the Textual app runs under the pilot
(no live RDMO, no Django).
"""

from __future__ import annotations

import subprocess

from click.testing import CliRunner
from textual.widgets import Checkbox, DataTable

from edo_infra.admin_tui import (
    CANONICAL_ROOTS,
    EDO_ROOT,
    detail_text,
    load_registry,
    registry_rows,
    resolve_roots,
)
from edo_infra.cli import cli

from rdmo_steward.transform_registry import discover

# tmp_roots / VALID_SPEC live in tests/conftest.py (shared with the
# CF2-010-T02 questionary-view tests)


# -- pure logic ----------------------------------------------------------------

# -- command palette (CF2-010-T01-S02) ------------------------------------------

def test_catalog_lists_all_cli_commands_except_tui():
    from edo_infra.cli import cli as click_cli
    from edo_infra.commands import build_catalog

    catalog = build_catalog(click_cli)
    names = [info.name for info in catalog]
    assert names == sorted(names)
    assert "tui" not in names
    for expected in ("add-dataset", "create-project-from-doi",
                     "install-exporter", "install-pigeon-questionary",
                     "install-questionary", "reset-projects",
                     "setup-instance"):
        assert expected in names, expected


def test_catalog_marks_destructive_and_carries_option_defaults():
    from edo_infra.cli import cli as click_cli
    from edo_infra.commands import build_catalog

    catalog = {info.name: info for info in build_catalog(click_cli)}
    assert catalog["reset-projects"].destructive
    assert catalog["setup-instance"].destructive
    assert not catalog["add-dataset"].destructive

    flags = {opt.flag: opt for opt in catalog["install-exporter"].options}
    assert "--rdmo-app" in flags
    assert not flags["--rdmo-app"].is_flag
    assert flags["--rdmo-app"].default.endswith("Servers/rdmo-app")
    assert flags["--dry-run"].is_flag
    assert flags["--dry-run"].default == ""


def test_build_argv_values_flags_and_empties():
    from edo_infra.commands import CommandInfo, OptionInfo, build_argv

    info = CommandInfo("demo", "", (
        OptionInfo("--rdmo-app", "/some/app", False),
        OptionInfo("--dry-run", "", True),
        OptionInfo("--variant", "oep", False),
    ))
    argv = build_argv(info, {"--rdmo-app": "/tmp/app", "--dry-run": "true",
                             "--variant": "  "})
    assert argv == ["demo", "--rdmo-app", "/tmp/app", "--dry-run"]


def test_registry_rows_specs_then_errors_sorted(tmp_roots):
    result = discover(tmp_roots)
    rows = registry_rows(result)
    assert [row[0] for row in rows] == ["answers__to__test", "broken__to__nothing"]
    assert rows[0][3] == "ok"
    assert rows[0][2] == "1"  # one class derivation
    assert rows[1][3] == "error"


def test_registry_rows_empty(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    rows = registry_rows(discover([empty]))
    assert rows == []


def test_detail_text_spec_and_error(tmp_roots):
    result = discover(tmp_roots)
    spec_text = detail_text(result.specs[0])
    assert "Test transformation" in spec_text
    assert "answers-source-schema.yaml" in spec_text
    error_text = detail_text(result.errors[0])
    assert "ERROR" in error_text
    assert "id" in error_text  # the loud missing-key reason


# -- roots ---------------------------------------------------------------------

def test_resolve_roots_explicit_overrides(tmp_path):
    explicit = (tmp_path / "custom",)
    explicit[0].mkdir()
    assert resolve_roots(explicit) == [explicit[0].resolve()]


def test_canonical_roots_exist_in_checkout():
    """The edo checkout ships the canonical root — the TUI's default view."""
    assert CANONICAL_ROOTS == (EDO_ROOT / "schema" / "transformations",)
    assert CANONICAL_ROOTS[0].is_dir(), CANONICAL_ROOTS[0]


def test_load_registry_over_canonical_roots_finds_madmp__to__regimo():
    result = load_registry(list(CANONICAL_ROOTS))
    keys = [spec.key for spec in result.specs]
    assert "madmp__to__regimo" in keys
    assert not result.errors, result.errors


# -- CLI -----------------------------------------------------------------------

def test_cli_tui_help():
    runner = CliRunner()
    result = runner.invoke(cli, ["tui", "--help"])
    assert result.exit_code == 0
    assert "transformation registry browser" in result.output


def test_cli_tui_loud_when_registry_package_missing(monkeypatch):
    import click
    import edo_infra.admin_tui as admin_tui

    def boom():
        # mirrors the real _lazy_registry behaviour (loud message + exit 2)
        click.echo(
            "ERROR: the 'rdmo_steward' package is not importable in "
            "this environment. Run this command from the edo umbrella env.",
            err=True)
        raise SystemExit(2)

    monkeypatch.setattr(admin_tui, "_lazy_registry", boom)
    runner = CliRunner()
    result = runner.invoke(cli, ["tui"], catch_exceptions=True)
    assert result.exit_code == 2
    assert "rdmo_steward" in result.output


def test_cli_tui_loud_when_textual_missing(monkeypatch):
    """No 'tui' extra installed -> clean, actionable exit (click-only core)."""
    import sys

    monkeypatch.setitem(sys.modules, "edo_infra.admin_tui_app", None)
    runner = CliRunner()
    result = runner.invoke(cli, ["tui"], catch_exceptions=True)
    assert result.exit_code == 2
    assert "tui' extra" in result.output or "tui` extra" in result.output
    assert "textual" in result.output


# -- Textual pilot smoke ---------------------------------------------------------


def test_tui_pilot_lists_registry_and_refreshes(tmp_roots):
    import asyncio

    from edo_infra.admin_tui_app import EdoAdminApp

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            table = app.query_one("#registry", DataTable)
            assert table.row_count == 2
            detail = app.query_one("#detail")
            assert "Test transformation" in str(detail.render())
            await pilot.press("r")  # re-scan
            await pilot.pause()
            assert table.row_count == 2
            await pilot.press("q")

    asyncio.run(scenario())


def test_tui_pilot_palette_runs_dry_run_command(tmp_roots):
    """End-to-end: palette -> option form -> run (dry-run, no side effects)."""
    import asyncio

    from edo_infra.admin_tui_app import CommandsScreen, EdoAdminApp, OptionsScreen

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("c")  # open the command palette
            await pilot.pause()
            assert isinstance(app.screen, CommandsScreen)

            # select install-pigeon-questionary (sorted catalog row 5) and
            # check --dry-run so the run is side-effect free
            commands = app.screen.query_one("#commands", DataTable)
            assert commands.row_count >= 7
            row = app.screen._row_keys.index("install-pigeon-questionary")
            commands.move_cursor(row=row)
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, OptionsScreen)

            # check --dry-run so the run is side-effect free
            box = app.screen.query_one("#flag__dry_run", Checkbox)
            box.value = True
            await pilot.pause()
            app.screen.action_run()
            # the worker runs a real subprocess (-m edo_infra add-dataset ...)
            for _ in range(100):
                await pilot.pause(0.1)
                if app.screen.__class__.__name__ == "OutputScreen":
                    break
            await pilot.pause()
            output = app.screen.query_one("#output")
            text = str(output.render())
            assert "exit code: 0" in text, text
            assert "install-pigeon-questionary" in text, text
            assert "import payload" in text, text

    asyncio.run(scenario())


def test_tui_pilot_destructive_gate_cancel(tmp_roots):
    """reset-projects only fires after the confirm screen says yes (CF2-010-T03-S02)."""
    import asyncio

    from edo_infra.admin_tui_app import (
        CommandsScreen, ConfirmScreen, EdoAdminApp, OptionsScreen)

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("c")
            await pilot.pause()
            palette = app.screen
            assert isinstance(palette, CommandsScreen)
            commands = palette.query_one("#commands", DataTable)
            commands.move_cursor(
                row=palette._row_keys.index("reset-projects"))
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, OptionsScreen)

            app.screen.action_run()  # destructive -> gate, no subprocess
            await pilot.pause()
            assert isinstance(app.screen, ConfirmScreen)

            await pilot.press("n")  # cancel
            await pilot.pause()
            assert isinstance(app.screen, OptionsScreen)
            # nothing ran: no command-run worker was ever started
            assert not [w for w in app.workers if w.group == "command-run"]

    asyncio.run(scenario())


def test_tui_pilot_output_streams_and_surfaces_exit(tmp_roots):
    """T04-S01: the palette run streams live and the chip ends OK (exit 0)."""
    import asyncio

    from edo_infra.admin_tui_app import (
        CommandsScreen, EdoAdminApp, OptionsScreen)

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("c")
            await pilot.pause()
            palette = app.screen
            assert isinstance(palette, CommandsScreen)
            commands = palette.query_one("#commands", DataTable)
            commands.move_cursor(
                row=palette._row_keys.index("install-pigeon-questionary"))
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, OptionsScreen)

            box = app.screen.query_one("#flag__dry_run", Checkbox)
            box.value = True
            await pilot.pause()
            app.screen.action_run()
            # the pane is up before the child finished (streaming, not
            # run-then-show) and the chip starts RUNNING
            for _ in range(100):
                await pilot.pause(0.02)
                if app.screen.__class__.__name__ == "OutputScreen":
                    break
            await pilot.pause()
            output = app.screen.query_one("#output")
            text = str(output.render())
            # after the run: exit surfaced, chip OK, output present
            for _ in range(100):
                await pilot.pause(0.1)
                text = str(output.render())
                if "exit code: 0" in text:
                    break
            assert "exit code: 0" in text, text
            assert "OK" in text
            assert "install-pigeon-questionary" in text

    asyncio.run(scenario())


def test_tui_pilot_output_cancel_terminates_running_child():
    """T04-S01: x terminates a still-running child (cancellable UI)."""
    import asyncio
    import sys
    import time as _time

    from edo_infra.admin_tui_app import EdoAdminApp, OutputScreen

    async def scenario() -> None:
        app = EdoAdminApp(discover([]), [])
        async with app.run_test() as pilot:
            await pilot.pause()
            argv = [sys.executable, "-c", "import time; time.sleep(30)"]
            screen = OutputScreen.streaming(argv)
            app.push_screen(screen)
            await pilot.pause()
            proc = subprocess.Popen(argv, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True)
            screen._attach_proc(proc)
            await pilot.pause()
            assert "RUNNING" in str(screen.query_one("#output").render())

            await pilot.press("x")
            for _ in range(50):
                if proc.poll() is not None:
                    break
                _time.sleep(0.05)
                await pilot.pause()
            assert proc.poll() is not None  # the child is gone
            assert "CANCELLED" in str(screen.query_one("#output").render())

    asyncio.run(scenario())


def test_tui_pilot_destructive_gate_confirm_runs_dry_run(tmp_roots):
    """setup-instance --dry-run executes only after pressing y on the gate."""
    import asyncio

    from edo_infra.admin_tui_app import (
        CommandsScreen, ConfirmScreen, EdoAdminApp, OptionsScreen)

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("c")
            await pilot.pause()
            palette = app.screen
            assert isinstance(palette, CommandsScreen)
            commands = palette.query_one("#commands", DataTable)
            commands.move_cursor(
                row=palette._row_keys.index("setup-instance"))
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, OptionsScreen)

            box = app.screen.query_one("#flag__dry_run", Checkbox)
            box.value = True  # dry-run: the confirmed run stays side-effect free
            await pilot.pause()
            app.screen.action_run()
            await pilot.pause()
            assert isinstance(app.screen, ConfirmScreen)

            await pilot.press("y")
            for _ in range(100):
                await pilot.pause(0.1)
                if app.screen.__class__.__name__ == "OutputScreen":
                    break
            await pilot.pause()
            text = str(app.screen.query_one("#output").render())
            assert "exit code: 0" in text, text
            assert "setup-instance" in text, text

    asyncio.run(scenario())


# -- stack screen (edo-infra stack in the TUI) ------------------------------------

STACK_DOCKER_PS = "\n".join([
    '{"Names": "edo-fresh-kafka-1", "Image": "cp-kafka", "Status": "Up 13 days"}',
    '{"Names": "edo-fuseki-proto", "Image": "fuseki", "Status": "Up 2 weeks (healthy)"}',
])

STACK_PS_AX = "\n".join([
    "  89829 /Users/me/edo-fresh/infrastructure/Servers/rdmo-app/env/bin/python manage.py runserver",
    "  98336 /Users/me/old-edo/components/socket-ux/.venv/bin/uvicorn socket_ux.api:app --port 8090",
])


def _fake_stack_run(monkeypatch):
    import edo_infra.stack as stack_module

    class FakeResult:
        returncode = 0

        def __init__(self, stdout: str = "") -> None:
            self.stdout = stdout
            self.stderr = ""

    def fake_run(cmd):
        if cmd[:3] == ["docker", "ps", "--format"]:
            return FakeResult(STACK_DOCKER_PS)
        if cmd[:2] == ["ps", "ax"]:
            return FakeResult(STACK_PS_AX)
        return FakeResult()

    monkeypatch.setattr(stack_module, "_run", fake_run)


def test_tui_pilot_stack_screen_lists_running_components(monkeypatch, tmp_roots):
    """s opens the stack screen; discovery fills it from docker ps + ps."""
    import asyncio

    from edo_infra.admin_tui_app import EdoAdminApp, StackScreen

    _fake_stack_run(monkeypatch)

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("s")
            await pilot.pause()
            assert isinstance(app.screen, StackScreen)
            table = app.screen.query_one("#stack", DataTable)
            for _ in range(100):
                await pilot.pause(0.05)
                if table.row_count == 4:
                    break
            assert table.row_count == 4  # kafka, fuseki, rdmo-app, socket-ux-host
            names = set(app.screen._row_keys)
            assert names == {"kafka", "fuseki", "rdmo-app", "socket-ux-host"}

            # highlighting a row surfaces the detail pane (managed vs not)
            table.move_cursor(row=app.screen._row_keys.index("socket-ux-host"))
            await pilot.pause()
            detail = str(app.screen.query_one("#stack-detail").render())
            assert "unmanaged" in detail
            table.move_cursor(row=app.screen._row_keys.index("fuseki"))
            await pilot.pause()
            detail = str(app.screen.query_one("#stack-detail").render())
            assert "edo-fuseki-proto" in detail

    asyncio.run(scenario())


def test_tui_pilot_stack_stop_gates_then_cancels(monkeypatch, tmp_roots):
    """stop asks for confirmation; cancelling never starts the run worker."""
    import asyncio

    from edo_infra.admin_tui_app import (
        EdoAdminApp, StackConfirmScreen, StackScreen)

    _fake_stack_run(monkeypatch)

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("s")
            await pilot.pause()
            stack_screen = app.screen
            assert isinstance(stack_screen, StackScreen)
            table = stack_screen.query_one("#stack", DataTable)
            for _ in range(100):
                await pilot.pause(0.05)
                if table.row_count == 4:
                    break

            table.move_cursor(row=stack_screen._row_keys.index("kafka"))
            await pilot.pause()
            await pilot.press("t")  # stop -> confirm gate
            await pilot.pause()
            assert isinstance(app.screen, StackConfirmScreen)

            await pilot.press("n")  # cancel
            await pilot.pause()
            assert isinstance(app.screen, StackScreen)
            # nothing ran: no stack-run worker was ever started
            assert not [w for w in app.workers if w.group == "stack-run"]

    asyncio.run(scenario())


def test_tui_pilot_stack_refuses_unmanaged_start(monkeypatch, tmp_roots):
    """start/restart on an unmanaged host component is refused in the UI."""
    import asyncio

    from edo_infra.admin_tui_app import EdoAdminApp, StackScreen

    _fake_stack_run(monkeypatch)

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("s")
            await pilot.pause()
            stack_screen = app.screen
            assert isinstance(stack_screen, StackScreen)
            table = stack_screen.query_one("#stack", DataTable)
            for _ in range(100):
                await pilot.pause(0.05)
                if table.row_count == 4:
                    break

            table.move_cursor(row=stack_screen._row_keys.index("socket-ux-host"))
            await pilot.pause()
            await pilot.press("s")  # start on unmanaged -> refused, no gate
            await pilot.pause()
            assert isinstance(app.screen, StackScreen)
            assert not [w for w in app.workers if w.group == "stack-run"]
            detail = str(stack_screen.query_one("#stack-detail").render())
            assert "unmanaged" in detail

    asyncio.run(scenario())
