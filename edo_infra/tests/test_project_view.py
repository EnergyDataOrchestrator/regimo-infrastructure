"""Unit tests for the edo-infra project-actions view (CF2-010-T03-S01).

All mock tests: a ``FakeRdmoConnection`` records the payloads (canned
``RESULT`` stdout for inspect/feasibility), the DOI fetch is replaced by the
cached DataCite fixture, and the Textual screen runs under the pilot with an
injected fake connection factory (no live RDMO, no Django, no network).
"""

from __future__ import annotations

import json
from pathlib import Path

from rdmo_questionary_tui.rdmo_bridge import FakeRdmoConnection
from rdmo_questionary_tui.transform_registry import discover
from rdmo_questionary_tui.variants import OEP

from edo_infra.project_view import (
    create_project,
    installed_variants,
    run_feasibility,
)

DATA = (Path(__file__).resolve().parents[2] / ".." / "components"
        / "socket-rdmo" / "rdmo-questionary-tui" / "tests" / "fixtures"
        / "datacite-10.5445-ir-1000162908.json").resolve()

CATALOG = "https://kit.edu/terms/questions/catalog/pigeon"


def inspect_stdout(installed: bool) -> str:
    return 'RESULT ' + json.dumps({"catalogs": [1] if installed else []})


def feasible_stdout() -> str:
    payload = {
        "catalog_uri": CATALOG,
        "entries": [{
            "intent": "creator", "kind": "text",
            "attribute_uri":
                "https://kit.edu/terms/domain/project/dataset/creator",
            "collection_index": 0, "in_dataset_set": False,
            "status": "mapped", "attribute_path": "project/dataset/creator",
            "question_uri": "q", "value_type": "text",
            "is_collection": False, "option_uri": "",
            "option_text_resolved": "", "expected": "",
        }],
        "mandatory_open": [],
    }
    return "RESULT " + json.dumps(payload, sort_keys=True) + "\n"


# -- pure logic -----------------------------------------------------------------

def test_installed_variants_uses_inspect_payloads(tmp_path):
    conn = FakeRdmoConnection(inspect_stdout(True))
    variants = installed_variants(tmp_path, conn=conn)
    assert [v.key for v in variants] == ["oep", "kit", "dublin-core", "zenodo"]
    # one read-only inspect payload per variant — nothing duplicated here
    assert len(conn.calls) == 4


def test_installed_variants_empty_when_nothing_installed(tmp_path):
    conn = FakeRdmoConnection(inspect_stdout(False))
    assert installed_variants(tmp_path, conn=conn) == []


def test_run_feasibility_reuses_dropin_machinery(tmp_path):
    conn = FakeRdmoConnection(feasible_stdout())
    result = run_feasibility(tmp_path, "10.5445/IR/1000162908", OEP.key,
                             doi_json=DATA, conn=conn)
    assert result.feasible is True
    assert result.variant.key == OEP.key
    assert result.meta["title"]
    assert result.report.render()  # the report the TUI screen displays
    # the read-only feasibility payload ran through the bridge (entries_json
    # is the payload's serialized plan)
    assert any("entries_json" in call for call in conn.calls)


def test_create_project_runs_the_creation_payload(tmp_path):
    conn = FakeRdmoConnection(
        'RESULT ' + json.dumps({
            "project_id": 42, "title": "t", "catalog_uri": CATALOG,
            "values": 3, "set_values": 0, "xml_out": "/tmp/p.xml",
            "skipped": [],
        }))
    from rdmo_questionary_tui.creation import CreationResult

    created = create_project(tmp_path, _feasible_result(tmp_path), conn=conn)
    assert isinstance(created, CreationResult)
    assert created.project_id == 42
    assert created.values == 3
    assert conn.calls  # the write payload went through the bridge


def _feasible_result(rdmo_app: Path):
    conn = FakeRdmoConnection(feasible_stdout())
    return run_feasibility(rdmo_app, "10.5445/IR/1000162908", OEP.key,
                           doi_json=DATA, conn=conn)


# -- Textual pilot ----------------------------------------------------------------

def test_tui_pilot_project_view_checks_feasibility(tmp_roots):
    """Refresh lists installed catalogs; check renders a feasible report and
    enables create; the fake connection never touches a live instance."""
    import asyncio

    from textual.widgets import Button, Input

    from edo_infra.admin_tui_app import EdoAdminApp, ProjectScreen

    conns: list[FakeRdmoConnection] = []

    def conn_factory(rdmo_app: Path) -> FakeRdmoConnection:
        # refresh reads inspect payloads, check reads the feasibility payload
        conn = FakeRdmoConnection(
            inspect_stdout(True) if not conns else feasible_stdout())
        conns.append(conn)
        return conn

    async def scenario() -> None:
        app = EdoAdminApp(discover(tmp_roots), tmp_roots)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("p")
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, ProjectScreen)
            screen._conn_factory = conn_factory
            screen._doi_json = str(DATA)
            # refresh again with the injected factory
            screen.action_refresh()
            for _ in range(50):
                await pilot.pause(0.05)
                if screen._variants:
                    break
            assert [v.key for v in screen._variants] == \
                ["oep", "kit", "dublin-core", "zenodo"]

            screen.query_one("#doi-input", Input).value = \
                "10.5445/IR/1000162908"
            screen.action_check()
            for _ in range(100):
                await pilot.pause(0.05)
                if screen.result is not None:
                    break
            assert screen.result is not None
            assert screen.result.feasible is True
            assert "FEASIBLE" in screen.status_text
            create = screen.query_one("#create", Button)
            assert create.disabled is False

    asyncio.run(scenario())
