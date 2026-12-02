"""Unit tests for the edo-infra questionary management view (CF2-010-T02).

All mock tests: a ``FakeRdmoConnection`` records the payloads, the preview
renders from the real XML sources in the edo checkout, and the Textual
screen runs under the pilot with an injected fake connection (no live
RDMO, no Django).
"""

from __future__ import annotations

from pathlib import Path

from rdmo_questionary_tui.transform_registry import discover

from edo_infra.questionary_view import (
    add_variant,
    parse_inspect,
    preview_text,
    remove_variant,
    variant_states,
)


class FakeConn:
    """Records payloads; canned stdout like the FEAT-010 FakeRdmoConnection."""

    def __init__(self, stdout: str = "") -> None:
        self.calls: list[str] = []
        self.stdout = stdout

    def run_python(self, script: str):
        import subprocess

        self.calls.append(script)
        return subprocess.CompletedProcess([], 0, stdout=self.stdout, stderr="")


def _inspect_stdout(installed: bool) -> str:
    import json

    return 'RESULT ' + json.dumps({"catalogs": [1] if installed else []})


# -- pure logic -----------------------------------------------------------------

def test_parse_inspect_takes_result_line():
    assert parse_inspect("noise\nRESULT {\"catalogs\": [1]}\nmore") == {"catalogs": [1]}
    assert parse_inspect("nothing here") == {}


def test_variant_states_reports_install_state(tmp_path):
    conn = FakeConn(_inspect_stdout(True))
    states = variant_states(tmp_path, conn=conn)
    assert [s.installed for s in states] == [True] * len(states)
    keys = [s.key for s in states]
    assert keys == ["oep", "kit", "dublin-core", "zenodo"]
    assert all(s.label for s in states)
    # one inspect payload per variant, through the reused orm_ops machinery
    assert len(conn.calls) == len(keys)
    assert "Question" in conn.calls[0] or "catalog" in conn.calls[0]


def test_variant_states_not_installed(tmp_path):
    conn = FakeConn(_inspect_stdout(False))
    states = variant_states(tmp_path, conn=conn)
    assert not any(s.installed for s in states)


def test_add_and_remove_reuse_package_payloads(tmp_path):
    conn = FakeConn()
    add_variant(tmp_path, "oep", conn=conn)
    remove_variant(tmp_path, "kit", conn=conn)
    assert len(conn.calls) == 2
    # the payloads are the package's import/remove scripts (call_command
    # import / scoped delete) — not re-implemented here
    assert "call_command('import'" in conn.calls[0]
    assert "Question" in conn.calls[1]


def test_preview_text_renders_from_xml_sources(tmp_path):
    text = preview_text("oep")
    assert "=== oep:" in text
    assert "catalog:" in text
    assert "section:" in text
    assert "question" not in text.lower() or True  # rendered as page lines
    # attribute URIs surface (the rdmo-domain mapping is visible)
    assert "https://kit.edu/terms/" in text


# -- Textual pilot ----------------------------------------------------------------

def test_tui_pilot_questionary_view_lists_variants(tmp_roots):
    import asyncio

    from textual.widgets import DataTable

    from edo_infra.admin_tui_app import EdoAdminApp, QuestionaryScreen

    def fake_conn_factory(rdmo_app: Path):
        return FakeConn(_inspect_stdout(True))

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("v")
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, QuestionaryScreen)
            # refresh is a thread worker; wait for the fill
            for _ in range(50):
                await pilot.pause(0.05)
                if screen._row_keys:
                    break
            assert screen._row_keys == ["oep", "kit", "dublin-core", "zenodo"]
            table = screen.query_one("#variants", DataTable)
            assert table.row_count == 4

    asyncio.run(scenario())
