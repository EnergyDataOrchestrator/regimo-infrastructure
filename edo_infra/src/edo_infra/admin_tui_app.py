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
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Checkbox, DataTable, Footer, Header, Input, Static

from .admin_tui import COLUMNS, detail_text, registry_rows
from .commands import CommandInfo, build_argv, build_catalog


class EdoAdminApp(App[None]):
    """EDO admin — the transformation registry browser + command palette."""

    TITLE = "EDO Admin — Transformation Registry"

    BINDINGS = [
        Binding("r", "refresh_registry", "Re-scan"),
        Binding("c", "commands", "Commands"),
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
        proc = subprocess.run(argv, capture_output=True, text=True)
        self.app.call_from_thread(
            self.app.push_screen,
            OutputScreen(argv, proc.returncode, proc.stdout, proc.stderr))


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
    """Exit status + captured output of one palette command run."""

    BINDINGS = [Binding("escape", "app.pop_screen", "Back")]

    def __init__(self, argv: list[str], code: int, out: str, err: str) -> None:
        super().__init__()
        self._argv = argv
        self._code = code
        self._out = out
        self._err = err

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(self._text(), id="output", markup=False)
        yield Footer()

    def _text(self) -> str:
        text = "$ " + " ".join(self._argv) + f"\nexit code: {self._code}\n\n"
        text += self._out or ""
        if self._err:
            text += "\n--- stderr ---\n" + self._err
        return text
