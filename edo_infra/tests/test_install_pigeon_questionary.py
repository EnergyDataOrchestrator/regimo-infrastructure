"""Unit tests for the ``edo-infra install-pigeon-questionary`` command.

CF2-0011-T04-S03: the command delegates to ``rdmo_questionary_tui``; these
tests use :class:`rdmo_questionary_tui.rdmo_bridge.FakeRdmoConnection` so no
live RDMO instance is needed.
"""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from edo_infra.install_pigeon_questionary import (
    install_pigeon_questionary,
    parse_inspect,
    report_state,
    run_install,
    run_verify,
)

from rdmo_questionary_tui.rdmo_bridge import FakeRdmoConnection
from rdmo_questionary_tui.variants import get_variant


def _inspect_stdout(installed: bool) -> str:
    state = {
        "sections": ["https://kit.edu/terms/questions/sections/pigeon_instruments"]
        if installed else [],
        "catalogs": ["https://kit.edu/terms/questions/catalog/pigeon"]
        if installed else [],
        "attributes": ["https://kit.edu/terms/domain/project/id"],
        "options": ["https://kit.edu/terms/options/pigeon_platform"],
        "optionsets": ["https://kit.edu/terms/options/pigeon_platforms"],
    }
    return "RESULT " + json.dumps(state, sort_keys=True) + "\n"


# -- parse_inspect -----------------------------------------------------------

def test_parse_inspect_reads_result_marker():
    parsed = parse_inspect(_inspect_stdout(installed=True))
    assert parsed["catalogs"] == ["https://kit.edu/terms/questions/catalog/pigeon"]


def test_parse_inspect_empty_stdout_returns_empty_dict():
    assert parse_inspect("") == {}


# -- report_state ------------------------------------------------------------

def test_report_state_installed(capsys):
    var = get_variant("oep")
    installed = report_state(
        var, json.loads(_inspect_stdout(True)[len("RESULT "):]))
    out = capsys.readouterr().out
    assert "INSTALLED" in out
    assert installed is True


def test_report_state_not_installed(capsys):
    var = get_variant("kit")
    installed = report_state(
        var, json.loads(_inspect_stdout(False)[len("RESULT "):]))
    out = capsys.readouterr().out
    assert "not installed" in out
    assert installed is False


# -- run_install (dry-run + delegation) --------------------------------------

def test_run_install_dry_run_prints_payloads_without_executing(capsys):
    conn = FakeRdmoConnection()
    var = get_variant("oep")

    result = run_install(conn, var, dry_run=True)

    assert result is False
    assert conn.calls == []  # nothing executed
    out = capsys.readouterr().out
    assert "=== import payload (oep) ===" in out
    assert "call_command('import'" in out
    assert "=== verify payload (oep) ===" in out


def test_run_install_executes_import_then_verify(capsys):
    conn = FakeRdmoConnection(stdout=_inspect_stdout(installed=True))
    var = get_variant("oep")

    result = run_install(conn, var, dry_run=False)

    assert result is True  # verified installed
    assert len(conn.calls) == 2
    import_script, inspect_script = conn.calls
    # the import payload is the delegated orm_ops script (dependency order)
    assert "call_command('import'" in import_script
    assert "pigeon_attributes.xml" in import_script
    assert "pigeon_catalog.xml" in import_script
    # the verify payload is the delegated inspect script
    assert "rdmo.questions.models" in inspect_script
    out = capsys.readouterr().out
    assert "Importing Pigeon: OEP Catalog" in out
    assert "INSTALLED" in out


def test_run_install_payload_order_is_hard_dependency():
    """attributes → options → sections → catalog, straight from the variant."""
    conn = FakeRdmoConnection(stdout=_inspect_stdout(installed=True))
    run_install(conn, get_variant("dublin-core"), dry_run=False)
    import_script = conn.calls[0]
    assert import_script.index("pigeon_attributes.xml") \
        < import_script.index("pigeon_options.xml") \
        < import_script.index("pigeon_sections.xml") \
        < import_script.index("pigeon_catalog.xml")


# -- run_verify ---------------------------------------------------------------

def test_run_verify_reports_state(capsys):
    conn = FakeRdmoConnection(stdout=_inspect_stdout(installed=True))
    var = get_variant("oep")

    assert run_verify(conn, var) is True
    assert len(conn.calls) == 1
    assert "rdmo.questions.models" in conn.calls[0]


# -- the click command (dry-run path end-to-end, no live RDMO) ----------------

runner = CliRunner()


def test_cli_help_lists_modes():
    result = runner.invoke(install_pigeon_questionary, ["--help"])
    assert result.exit_code == 0
    assert "--verify-only" in result.output
    assert "--dry-run" in result.output


@pytest.mark.parametrize("variant", ["oep", "kit", "dublin-core"])
def test_cli_dry_run_prints_payloads(variant):
    result = runner.invoke(install_pigeon_questionary,
                           ["--dry-run", "--variant", variant])
    assert result.exit_code == 0, result.output
    assert f"=== import payload ({variant}) ===" in result.output


def test_cli_rejects_unknown_variant():
    result = runner.invoke(install_pigeon_questionary,
                           ["--dry-run", "--variant", "nope"])
    assert result.exit_code != 0
