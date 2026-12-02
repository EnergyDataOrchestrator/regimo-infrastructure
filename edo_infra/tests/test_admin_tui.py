"""Unit tests for the edo-infra admin TUI (transformation registry browser,
CF2-012-T04).

All mock tests: the registry is exercised over temp roots and the real
canonical roots of the edo checkout; the Textual app runs under the pilot
(no live RDMO, no Django).
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest
from click.testing import CliRunner
from textual.widgets import DataTable

from edo_infra.admin_tui import (
    CANONICAL_ROOTS,
    detail_text,
    load_registry,
    registry_rows,
    resolve_roots,
)
from edo_infra.cli import cli

from rdmo_questionary_tui.transform_registry import discover

VALID_SPEC = textwrap.dedent("""
    id: https://example.org/trafos/test
    title: Test transformation
    source_schema: answers-source-schema.yaml
    target_schema: madmp-schema.yaml
    class_derivations:
      Cost:
        populated_from: AnswerRow
        slot_derivations:
          title:
            expr: "{attribute}"
""")


@pytest.fixture()
def tmp_roots(tmp_path: Path) -> list[Path]:
    root = tmp_path / "trafos"
    folder = root / "answers__to__test"
    folder.mkdir(parents=True)
    (folder / "map.linkml-map.yaml").write_text(VALID_SPEC, encoding="utf-8")
    broken = root / "broken__to__nothing"
    broken.mkdir()
    (broken / "map.linkml-map.yaml").write_text(
        "title: no id here\n", encoding="utf-8")
    return [root]


# -- pure logic ----------------------------------------------------------------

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
    """The edo checkout ships both canonical roots — the TUI's default view."""
    assert CANONICAL_ROOTS[0].is_dir(), CANONICAL_ROOTS[0]
    assert CANONICAL_ROOTS[1].is_dir(), CANONICAL_ROOTS[1]


def test_load_registry_over_canonical_roots_finds_answers__to__madmp():
    result = load_registry(list(CANONICAL_ROOTS))
    keys = [spec.key for spec in result.specs]
    assert "answers__to__madmp" in keys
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
            "ERROR: the 'rdmo_questionary_tui' package is not importable in "
            "this environment. Run this command from the edo umbrella env.",
            err=True)
        raise SystemExit(2)

    monkeypatch.setattr(admin_tui, "_lazy_registry", boom)
    runner = CliRunner()
    result = runner.invoke(cli, ["tui"], catch_exceptions=True)
    assert result.exit_code == 2
    assert "rdmo_questionary_tui" in result.output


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
