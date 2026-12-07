"""The Textual application of the edo-infra admin TUI (CF2-012-T04).

Split from :mod:`edo_infra.admin_tui` so the click CLI (and the test suite of
modules that do not need a screen) never imports textual — the App module is
loaded only inside :func:`edo_infra.admin_tui.run_tui`.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import (Button, Checkbox, DataTable, Footer, Header,
                             Input, RadioButton, RadioSet, Static)

from .admin_tui import COLUMNS, detail_text, registry_rows
from .commands import CommandInfo, build_argv, build_catalog


class EdoAdminApp(App[None]):
    """EDO admin — the transformation registry browser + command palette."""

    TITLE = "EDO Admin — Transformation Registry"

    BINDINGS = [
        Binding("r", "refresh_registry", "Re-scan"),
        Binding("c", "commands", "Commands"),
        Binding("v", "questionaries", "Questionaries"),
        Binding("p", "projects", "Projects"),
        Binding("s", "stack", "Stack"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, result: Any, roots: list[Path]):
        super().__init__()
        self._result = result
        self._roots = roots
        self._entries: dict[str, Any] = {}
        self._row_keys: list[str] = []
        for spec in result.specs:
            self._entries[spec.key] = spec
        for error in result.errors:
            self._entries[error.path.name] = error

    def compose(self) -> ComposeResult:
        yield Header()
        yield DataTable(id="registry")
        yield Static("", id="detail", markup=True)
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#registry", DataTable)
        table.cursor_type = "row"
        for column in COLUMNS:
            table.add_column(column, key=column)
        self._fill_table()
        subtitle = ", ".join(str(root) for root in self._roots)
        self.sub_title = subtitle
        self._update_detail()

    def _fill_table(self) -> None:
        table = self.query_one("#registry", DataTable)
        table.clear()
        self._row_keys = []
        for row in registry_rows(self._result):
            key = row[0]
            self._row_keys.append(key)
            table.add_row(*row, key=key)

    def _update_detail(self) -> None:
        table = self.query_one("#registry", DataTable)
        detail = self.query_one("#detail", Static)
        row = table.cursor_row
        key = self._row_keys[row] if 0 <= row < len(self._row_keys) else None
        entry = self._entries.get(key) if key is not None else None
        if entry is None:
            detail.update(
                "no transformation specifications found\n"
                f"roots scanned: {self.sub_title}\n"
                "(a transformation is installed by dropping a "
                "map.linkml-map.yaml folder into a root)")
            return
        detail.update(detail_text(entry))

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        entry = self._entries.get(str(event.row_key))
        if entry is not None:
            self.query_one("#detail", Static).update(detail_text(entry))

    def on_data_table_row_highlighted(
            self, event: DataTable.RowHighlighted) -> None:
        """Cursor moved (textual >= 8 renamed CursorRowChanged)."""
        self._update_detail()

    def action_refresh_registry(self) -> None:
        from .admin_tui import load_registry

        self._result = load_registry(self._roots)
        self._entries = {}
        for spec in self._result.specs:
            self._entries[spec.key] = spec
        for error in self._result.errors:
            self._entries[error.path.name] = error
        self._fill_table()
        self._update_detail()

    def action_commands(self) -> None:
        self.push_screen(CommandsScreen())

    def action_questionaries(self) -> None:
        self.push_screen(QuestionaryScreen())

    def action_projects(self) -> None:
        self.push_screen(ProjectScreen())

    def action_stack(self) -> None:
        self.push_screen(StackScreen())


class QuestionaryScreen(Screen[None]):
    """Questionary variant management, reusing the FEAT-010 machinery
    (CF2-010-T02): install state, preview, add / remove."""

    BINDINGS = [
        Binding("r", "refresh", "Refresh state"),
        Binding("p", "preview", "Preview"),
        Binding("a", "add", "Add"),
        Binding("d", "remove", "Remove"),
        Binding("escape", "app.pop_screen", "Back"),
    ]

    def __init__(self, conn_factory: Any | None = None) -> None:
        super().__init__()
        #: injectable for tests (FakeRdmoConnection); None = the real bridge
        self._conn_factory = conn_factory
        self._states: list[Any] = []
        self._row_keys: list[str] = []

    def compose(self) -> ComposeResult:
        yield Header()
        yield DataTable(id="variants")
        yield Static("", id="variant-detail", markup=True)
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#variants", DataTable)
        table.cursor_type = "row"
        table.add_column("variant", key="variant")
        table.add_column("label", key="label")
        table.add_column("state", key="state")
        self.action_refresh()

    def _fill_table(self) -> None:
        table = self.query_one("#variants", DataTable)
        table.clear()
        self._row_keys = []
        for state in self._states:
            self._row_keys.append(state.key)
            table.add_row(
                state.key, state.label,
                "INSTALLED" if state.installed else "not installed",
                key=state.key)

    def _selected_key(self) -> str | None:
        row = self.query_one("#variants", DataTable).cursor_row
        return self._row_keys[row] if 0 <= row < len(self._row_keys) else None

    def _selected_state(self) -> Any | None:
        key = self._selected_key()
        return next((s for s in self._states if s.key == key), None)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        state = self._selected_state()
        if state is not None:
            self.query_one("#variant-detail", Static).update(
                f"[b]{state.label}[/b] ({state.key})\n{state.description}")

    def action_refresh(self) -> None:
        """Re-read the install state from the instance (thread worker)."""
        from pathlib import Path

        from .paths import DEFAULT_RDMO_APP
        from .questionary_view import variant_states

        conn_factory = self._conn_factory
        rdmo_app = Path(DEFAULT_RDMO_APP)

        def read_states() -> None:
            conn = conn_factory(rdmo_app) if conn_factory else None
            states = variant_states(rdmo_app, conn=conn)
            self.app.call_from_thread(self._finish_refresh, states)

        self.run_worker(read_states, thread=True, exclusive=True,
                        group="variant-states")

    def _finish_refresh(self, states: list[Any]) -> None:
        self._states = states
        self._fill_table()
        self.query_one("#variant-detail", Static).update(
            "select a row; p preview · a add · d remove · r refresh")

    def action_preview(self) -> None:
        """Show the variant's catalog before touching the instance."""
        from .questionary_view import preview_text

        key = self._selected_key()
        if not key:
            return
        self.app.push_screen(PreviewScreen(key, preview_text(key)))

    def action_add(self) -> None:
        from .questionary_view import add_variant

        key = self._selected_key()
        if not key:
            return
        self._run_op(lambda: add_variant(self._rdmo_app(), key),
                     f"add {key}")

    def action_remove(self) -> None:
        """Destructive: routed through the reusable confirm gate."""
        from .questionary_view import remove_variant

        key = self._selected_key()
        if not key:
            return
        self.app.push_screen(
            ConfirmScreen(CommandInfo(
                name=f"remove questionary {key}",
                help="Deletes this variant's catalog (and shared sections "
                     "no other variant uses) from the instance.",
                options=())),
            lambda confirmed: self._run_op(
                lambda: remove_variant(self._rdmo_app(), key),
                f"remove {key}") if confirmed else None,
            wait_for_dismiss=False)

    def _rdmo_app(self) -> Any:
        from pathlib import Path

        from .paths import DEFAULT_RDMO_APP
        return Path(DEFAULT_RDMO_APP)

    def _run_op(self, op, label: str) -> None:
        def run() -> None:
            try:
                output = op()
                code = 0
            except Exception as exc:  # loud, never crash the TUI
                output, code = f"{type(exc).__name__}: {exc}", 1
            self.app.call_from_thread(
                self.app.push_screen,
                OutputScreen(["edo-infra", "questionary", label],
                             code, output, ""))

        self.run_worker(run, thread=True, exclusive=True, group="variant-op")


class ProjectScreen(Screen[None]):
    """Project actions reusing the FEAT-013 DOI drop-in machinery
    (CF2-010-T03-S01): pick an installed catalog, check the feasibility,
    review the report, create the project.  Create is enabled only for a
    FEASIBLE verdict (the DropinScreen pattern) — never silently overwrites.
    """

    BINDINGS = [
        Binding("r", "refresh", "Refresh catalogs"),
        Binding("c", "check", "Check feasibility"),
        Binding("escape", "app.pop_screen", "Back"),
    ]

    def __init__(self, conn_factory: Any | None = None,
                 doi_json: str | None = None) -> None:
        super().__init__()
        #: injectable for tests (FakeRdmoConnection); None = the real bridge
        self._conn_factory = conn_factory
        #: optional cached DataCite JSON (offline mode for tests)
        self._doi_json = doi_json
        self._variants: list[Any] = []
        self.result: Any = None
        self.status_text = ""

    def compose(self) -> ComposeResult:
        yield Header()
        yield Input(placeholder="DOI (e.g. 10.5445/IR/1000162908)",
                    id="doi-input")
        yield RadioSet(id="catalog-picker")
        yield Horizontal(
            Button("Check feasibility (c)", id="check", variant="primary"),
            Button("Create project", id="create", variant="success",
                   disabled=True),
            id="project-buttons",
        )
        yield Static("", id="project-status", markup=True)
        yield VerticalScroll(id="report-scroll")
        yield Footer()

    def on_mount(self) -> None:
        self.action_refresh()

    def _set_status(self, text: str, *, error: bool = False) -> None:
        self.status_text = text
        status = self.query_one("#project-status", Static)
        status.update(text)
        (status.add_class("error") if error
         else status.remove_class("error"))

    # -- installed-catalog refresh (thread worker, injectable conn) ----------
    def action_refresh(self) -> None:
        from .project_view import installed_variants

        conn_factory = self._conn_factory
        rdmo_app = self._rdmo_app()

        def read() -> None:
            conn = conn_factory(rdmo_app) if conn_factory else None
            variants = installed_variants(rdmo_app, conn=conn)
            self.app.call_from_thread(self._finish_refresh, variants)

        self.run_worker(read, thread=True, exclusive=True,
                        group="project-catalogs")

    def _finish_refresh(self, variants: list[Any]) -> None:
        self._variants = variants
        picker = self.query_one("#catalog-picker", RadioSet)
        picker.remove_children()
        for variant in variants:
            picker.mount(RadioButton(
                f"{variant.label} ({variant.key})",
                value=variant is variants[0]))
        if variants:
            self._set_status(
                f"{len(variants)} installed catalog(s); pick one, enter a "
                "DOI, c check feasibility")
        else:
            self._set_status(
                "no installed catalog — add a questionary variant first (v)",
                error=True)

    def _selected_variant(self) -> Any | None:
        picker = self.query_one("#catalog-picker", RadioSet)
        buttons = list(picker.query(RadioButton))
        for index, button in enumerate(buttons):
            if button.value:
                return self._variants[index]
        return self._variants[0] if self._variants else None

    # -- feasibility worker (blocking fetch + subprocess off the UI loop) ----
    def action_check(self) -> None:
        from .project_view import run_feasibility

        doi = self.query_one("#doi-input", Input).value.strip()
        variant = self._selected_variant()
        if not variant:
            self._set_status("no installed catalog to drop into", error=True)
            return
        if not doi:
            self._set_status("enter a DOI first", error=True)
            return
        conn_factory = self._conn_factory
        rdmo_app = self._rdmo_app()
        doi_json = self._doi_json

        def check() -> None:
            try:
                conn = conn_factory(rdmo_app) if conn_factory else None
                result = run_feasibility(rdmo_app, doi, variant.key,
                                         doi_json=doi_json, conn=conn)
            except Exception as exc:  # loud, never crash the TUI
                self.app.call_from_thread(
                    self._finish_check, None,
                    f"{type(exc).__name__}: {exc}")
            else:
                self.app.call_from_thread(self._finish_check, result, "")

        self.run_worker(check, thread=True, exclusive=True,
                        group="project-feasibility")

    def _finish_check(self, result: Any, error: str) -> None:
        if error:
            self.result = None
            self.query_one("#create", Button).disabled = True
            self._set_status(f"Error: {error}", error=True)
            return
        self.result = result
        scroll = self.query_one("#report-scroll", VerticalScroll)
        scroll.remove_children()
        # no id on the mounted report: remove_children is async, re-rendering
        # with the same id would collide (DuplicateIds)
        scroll.mount(Static(result.render(), markup=False))
        verdict = "FEASIBLE" if result.feasible else "NOT FEASIBLE"
        self.query_one("#create", Button).disabled = not result.feasible
        self._set_status(
            f"{verdict} — {result.meta.get('title') or result.doi} "
            f"into '{result.variant.key}'")

    # -- creation worker (blocking subprocess off the UI loop) ---------------
    def action_create(self) -> None:
        from .project_view import create_project

        if self.result is None or not self.result.feasible:
            return
        result, rdmo_app = self.result, self._rdmo_app()
        self._set_status(f"Creating the project in '{result.variant.key}' …")

        def create() -> None:
            try:
                created = create_project(rdmo_app, result)
            except Exception as exc:  # loud, never crash the TUI
                self.app.call_from_thread(
                    self._finish_create, None,
                    f"{type(exc).__name__}: {exc}")
            else:
                self.app.call_from_thread(self._finish_create, created, "")

        self.run_worker(create, thread=True, exclusive=True,
                        group="project-create")

    def _finish_create(self, created: Any, error: str) -> None:
        if error:
            self._set_status(
                f"Error: {error} (the CLI offers --force for duplicate "
                "titles)", error=True)
            return
        self.query_one("#create", Button).disabled = True
        self.result = None
        self._set_status(
            f"Created project #{created.project_id} "
            f"({created.values} values) — XML: {created.xml_path}")

    def _rdmo_app(self) -> Any:
        from .paths import DEFAULT_RDMO_APP
        return Path(DEFAULT_RDMO_APP)


class CommandsScreen(Screen[None]):
    """The edo-infra command palette (CF2-010-T01-S02)."""

    BINDINGS = [Binding("escape", "app.pop_screen", "Back")]

    def __init__(self) -> None:
        super().__init__()
        self._catalog: list[CommandInfo] = build_catalog(
            __import__("edo_infra.cli", fromlist=["cli"]).cli)
        self._row_keys: list[str] = []

    def compose(self) -> ComposeResult:
        yield Header()
        yield DataTable(id="commands")
        yield Static("", id="command-help", markup=True)
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#commands", DataTable)
        table.cursor_type = "row"
        table.add_column("command", key="command")
        table.add_column("what it does", key="help")
        self._fill_table()

    def _fill_table(self) -> None:
        table = self.query_one("#commands", DataTable)
        table.clear()
        self._row_keys = []
        for info in self._catalog:
            name = info.name + (" !" if info.destructive else "")
            self._row_keys.append(info.name)
            table.add_row(name, info.help.split("\n")[0], key=info.name)

    def _selected(self) -> CommandInfo | None:
        row = self.query_one("#commands", DataTable).cursor_row
        if not 0 <= row < len(self._row_keys):
            return None
        name = self._row_keys[row]
        return next((i for i in self._catalog if i.name == name), None)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        info = self._selected()
        if info is not None:
            note = "  [b](destructive)[/b]" if info.destructive else ""
            self.query_one("#command-help", Static).update(
                f"[b]{info.name}[/b]{note}\n{info.help}")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        info = self._selected()
        if info is not None:
            self.app.push_screen(OptionsScreen(info))


class OptionsScreen(Screen[None]):
    """Option form + run for one palette command (CF2-010-T01-S02)."""

    BINDINGS = [
        Binding("ctrl+r", "run", "Run"),
        Binding("escape", "app.pop_screen", "Cancel"),
    ]

    def __init__(self, info: CommandInfo) -> None:
        super().__init__()
        self._info = info

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(f"[b]{self._info.name}[/b]" +
                     ("  [b](destructive — confirm gate pending, CF2-010-T03-S02)[/b]"
                      if self._info.destructive else ""),
                     id="cmd-title", markup=True)
        for opt in self._info.options:
            if opt.is_flag:
                yield Checkbox(opt.flag, value=opt.default.lower() in ("true", "1"),
                               id="flag" + opt.flag.replace("-", "_"))
            else:
                yield Input(value=opt.default, placeholder=opt.flag,
                            id="opt" + opt.flag.replace("-", "_"))
        yield Button("Run (ctrl+r)", id="run", variant="primary")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "run":
            self.action_run()

    def action_run(self) -> None:
        if self._info.destructive:
            # confirm gate (CF2-010-T03-S02): never fire destructive commands
            # directly; callback form keeps us off the push_screen/worker pitfall
            self.app.push_screen(ConfirmScreen(self._info), self._on_confirm,
                                 wait_for_dismiss=False)
            return
        self._start_run()

    def _on_confirm(self, confirmed: bool | None) -> None:
        if confirmed:
            self._start_run()

    def _start_run(self) -> None:
        values = {}
        for opt in self._info.options:
            if opt.is_flag:
                box = self.query_one("#flag" + opt.flag.replace("-", "_"), Checkbox)
                values[opt.flag] = "true" if box.value else ""
            else:
                field = self.query_one("#opt" + opt.flag.replace("-", "_"), Input)
                values[opt.flag] = field.value
        argv = [sys.executable, "-m", "edo_infra", *build_argv(self._info, values)]
        self.run_worker(lambda: self._execute(argv), thread=True,
                        exclusive=True, group="command-run")

    def _execute(self, argv: list[str]):
        stream_command(self.app, argv)


def stream_command(app: App[None], argv: list[str]) -> None:
    """Run ``argv``, streaming its output live into an OutputScreen (T04-S01).

    Must be called from a thread worker: stderr is merged into stdout so both
    streams surface in order without a second pipe; every line lands on the
    pane via ``call_from_thread`` while the child runs.
    """
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    screen = OutputScreen.streaming(argv)
    app.call_from_thread(app.push_screen, screen)
    app.call_from_thread(screen._attach_proc, proc)
    assert proc.stdout is not None
    for line in proc.stdout:
        app.call_from_thread(screen.append_line, line)
    app.call_from_thread(screen.finish, proc.wait())


class PreviewScreen(Screen[None]):
    """Read-only preview of a questionary variant (CF2-010-T02-S02)."""

    BINDINGS = [Binding("escape", "app.pop_screen", "Back")]

    def __init__(self, key: str, text: str) -> None:
        super().__init__()
        self._key = key
        self._text = text

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(self._text, id="preview", markup=False)
        yield Footer()


class ConfirmScreen(ModalScreen[bool]):
    """Reusable gate for destructive commands (CF2-010-T03-S02).

    Dismisses with ``True`` (run it) / ``False`` (cancelled); the caller
    receives the decision via the ``push_screen`` callback.
    """

    BINDINGS = [
        Binding("y", "confirm", "Yes, run it"),
        Binding("n", "cancel", "No"),
        Binding("escape", "cancel", "No"),
    ]

    def __init__(self, info: CommandInfo) -> None:
        super().__init__()
        self._info = info

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(
            f"[b red]{self._info.name} is destructive.[/b red]\n\n"
            f"{self._info.help}\n\n"
            "State will be changed or rebuilt. Run it?\n\n"
            "[b]y[/b] = run   [b]n[/b] / esc = cancel",
            id="confirm-text", markup=True)
        yield Footer()

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class OutputScreen(Screen[None]):
    """Live output pane + exit-status surface for one command run
    (CF2-010-T04-S01).

    Two modes:

    * *streaming* (``OutputScreen.streaming(argv)``): the palette worker
      appends child-process lines via ``append_line`` (called through
      ``call_from_thread``) and finishes with ``finish(code)`` — output is
      visible while the two-env command runs;
    * *static* (``OutputScreen(argv, code, out, err)``): a completed run's
      captured output (questionary/project operations).

    A running command stays cancellable from the UI (``x`` terminates the
    child process); the chip shows RUNNING / OK / FAILED / CANCELLED.
    """

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("x", "cancel", "Cancel run", show=False),
    ]

    def __init__(self, argv: list[str], code: int | None, out: str = "",
                 err: str = "") -> None:
        super().__init__()
        self._argv = argv
        self._code = code          # None while the command is running
        self._out = out
        self._err = err
        self._proc: Any = None     # set in streaming mode (for cancel)
        self._cancelled = False

    @classmethod
    def streaming(cls, argv: list[str]) -> "OutputScreen":
        """An empty pane a worker fills line by line."""
        return cls(argv, None)

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(self._text(), id="output", markup=False)
        yield Footer()

    def _chip(self) -> str:
        if self._cancelled:
            return "CANCELLED"
        if self._code is None:
            return "RUNNING"
        return "OK" if self._code == 0 else f"FAILED (exit {self._code})"

    def _text(self) -> str:
        text = "$ " + " ".join(self._argv) + "\n" + self._chip() + "\n"
        if self._code is not None:
            text += f"exit code: {self._code}\n"
        text += "\n" + self._out
        if self._err:
            text += "\n--- stderr ---\n" + self._err
        return text

    def _update(self) -> None:
        self.query_one("#output", Static).update(self._text())

    # -- streaming API (called from the worker via call_from_thread) ---------
    def _attach_proc(self, proc: Any) -> None:
        self._proc = proc

    def append_line(self, line: str) -> None:
        self._out += line
        self._update()

    def finish(self, code: int) -> None:
        self._code = code
        self._update()

    def action_cancel(self) -> None:
        """Terminate a running child process (no-op when already done)."""
        if self._code is not None or self._proc is None:
            return
        if self._proc.poll() is None:
            self._cancelled = True
            self._update()
            self._proc.terminate()


class StackConfirmScreen(ModalScreen[bool]):
    """Confirm gate for stack actions that disturb a running component.

    Dismisses with ``True`` (do it) / ``False`` (cancelled); the caller
    receives the decision via the ``push_screen`` callback.
    """

    BINDINGS = [
        Binding("y", "confirm", "Yes"),
        Binding("n", "cancel", "No"),
        Binding("escape", "cancel", "No"),
    ]

    def __init__(self, action: str, component: str) -> None:
        super().__init__()
        self._action = action
        self._component = component

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(
            f"[b red]{self._action} {self._component}?[/b red]\n\n"
            "A running component will be stopped or restarted.\n\n"
            "[b]y[/b] = do it   [b]n[/b] / esc = cancel",
            id="confirm-text", markup=True)
        yield Footer()

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class StackScreen(Screen[None]):
    """Runtime stack browser — the TUI face of ``edo-infra stack``.

    Lists every running project component (root compose stack, Fuseki graph
    database, host processes) and drives ``edo-infra stack
    stop/start/restart`` for the selected one, streaming the manager output
    (``docker compose …`` / runserver start) into the shared OutputScreen.
    """

    BINDINGS = [
        Binding("r", "refresh", "Refresh"),
        Binding("s", "start_component", "Start"),
        Binding("t", "stop_component", "Stop"),
        Binding("x", "restart_component", "Restart"),
        Binding("escape", "app.pop_screen", "Back"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._components: list[Any] = []
        self._row_keys: list[str] = []

    def compose(self) -> ComposeResult:
        yield Header()
        yield DataTable(id="stack")
        yield Static("", id="stack-detail", markup=True)
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#stack", DataTable)
        table.cursor_type = "row"
        table.add_column("component", key="component")
        table.add_column("kind", key="kind")
        table.add_column("status", key="status")
        table.add_column("managed", key="managed")
        self.action_refresh()

    def action_refresh(self) -> None:
        # discovery shells out to docker ps + ps — thread worker, never the UI
        self.run_worker(self._discover, thread=True, exclusive=True,
                        group="stack-discover")

    def _discover(self) -> None:
        from . import stack

        components = stack.discover()
        self.app.call_from_thread(self._fill_table, components)

    def _fill_table(self, components: list[Any]) -> None:
        table = self.query_one("#stack", DataTable)
        table.clear()
        self._components = components
        self._row_keys = [c.name for c in components]
        for component in components:
            managed = "yes" if component.managed else "[b](unmanaged)[/b]"
            table.add_row(component.name, component.kind, component.status,
                          managed, key=component.name)

    def _selected(self) -> Any | None:
        row = self.query_one("#stack", DataTable).cursor_row
        if not 0 <= row < len(self._row_keys):
            return None
        name = self._row_keys[row]
        return next((c for c in self._components if c.name == name), None)

    def on_data_table_row_highlighted(
            self, event: DataTable.RowHighlighted) -> None:
        component = self._selected()
        detail = self.query_one("#stack-detail", Static)
        if component is None:
            detail.update("nothing running")
            return
        note = "" if component.managed else (
            "\n[b](unmanaged — owned by its terminal; only stop is offered)[/b]")
        detail.update(f"[b]{component.name}[/b] · {component.kind}\n"
                      f"{component.detail}\n{component.status}{note}")

    def action_start_component(self) -> None:
        self._run_action("start")

    def action_stop_component(self) -> None:
        self._run_action("stop")

    def action_restart_component(self) -> None:
        self._run_action("restart")

    def _run_action(self, action: str) -> None:
        from . import stack

        component = self._selected()
        if component is None:
            self.app.notify("no component selected", severity="warning")
            return
        if not component.managed and action in ("start", "restart"):
            self.app.notify(
                f"{component.name} is unmanaged — start it from the terminal "
                "that owns it", severity="error")
            return
        if component.name == "regimo-core-trigger" and action == "start":
            self.app.notify(
                "regimo-core-trigger needs RDMO_API_TOKEN in the environment",
                severity="warning")
        if action == "stop" or (action == "restart" and component.kind == "host"):
            self.app.push_screen(
                StackConfirmScreen(action, component.name),
                lambda confirmed: self._on_confirm(confirmed, action,
                                                   component.name),
                wait_for_dismiss=False)
            return
        self._execute_action(action, component.name)

    def _on_confirm(self, confirmed: bool | None, action: str,
                    name: str) -> None:
        if confirmed:
            self._execute_action(action, name)

    def _execute_action(self, action: str, name: str) -> None:
        argv = [sys.executable, "-m", "edo_infra", "stack", action, name]
        self.run_worker(lambda: stream_command(self.app, argv), thread=True,
                        exclusive=True, group="stack-run")

    def on_screen_resume(self, event: Any) -> None:
        """Re-discover when the screen regains focus (e.g. after a run)."""
        if self._row_keys or self._components:
            self.action_refresh()
