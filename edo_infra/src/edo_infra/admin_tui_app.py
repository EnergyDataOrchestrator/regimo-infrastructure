"""The Textual application of the edo-infra admin TUI (CF2-012-T04).

Split from :mod:`edo_infra.admin_tui` so the click CLI (and the test suite of
modules that do not need a screen) never imports textual — the App module is
loaded only inside :func:`edo_infra.admin_tui.run_tui`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import DataTable, Footer, Header, Static

from .admin_tui import COLUMNS, detail_text, registry_rows


class EdoAdminApp(App[None]):
    """EDO admin — the transformation registry browser."""

    TITLE = "EDO Admin — Transformation Registry"

    BINDINGS = [
        Binding("r", "refresh_registry", "Re-scan"),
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
