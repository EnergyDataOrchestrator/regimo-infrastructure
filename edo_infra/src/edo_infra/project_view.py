"""Project-action logic for the edo-infra admin TUI (CF2-010-T03-S01).

Reuses the FEAT-013 DOI drop-in machinery from ``rdmo_questionary_tui`` —
installed-catalog resolution, the read-only feasibility evaluation and the
project creation payload — without duplicating any of it.  Like
:mod:`edo_infra.questionary_view` the imports are lazy with a loud,
actionable error so the package stays installable standalone.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import click


def _lazy():
    """Import the FEAT-013 orchestration modules, or exit loudly."""
    try:
        from rdmo_questionary_tui import creation, dropin
    except ImportError as exc:  # pragma: no cover - depends on outer env
        click.echo(
            "ERROR: the 'rdmo_questionary_tui' package is not importable in "
            f"this environment ({exc}).\n"
            "       It is a uv-workspace member of the edo umbrella "
            "(components/socket-rdmo/rdmo-questionary-tui).\n"
            "       Run this command from the edo umbrella env, or install "
            "the package, e.g.:\n"
            "         uv pip install -e "
            "components/socket-rdmo/rdmo-questionary-tui",
            err=True,
        )
        raise SystemExit(2) from exc
    return creation, dropin


def _connection(rdmo_app: Path, conn: Any):
    """Return ``conn`` or a real bridge connection (test seam)."""
    if conn is None:
        from rdmo_questionary_tui import rdmo_bridge
        conn = rdmo_bridge.HostRdmoConnection(rdmo_app=rdmo_app)
    assert conn is not None  # for the type checker
    return conn


def installed_variants(rdmo_app: Path, conn: Any = None) -> list[Any]:
    """Variants whose catalog is installed on the instance (dropin reuse).

    One read-only inspect payload per variant, through the FEAT-010/013
    bridge machinery.
    """
    _creation, dropin = _lazy()
    conn = _connection(rdmo_app, conn)
    return list(dropin.installed_variants(conn))


def run_feasibility(
    rdmo_app: Path,
    doi: str,
    key: str,
    doi_json: str | Path | None = None,
    conn: Any = None,
) -> Any:
    """Read-only DOI drop-in evaluation for ``doi`` into variant ``key``.

    Returns the :class:`~rdmo_questionary_tui.dropin.DropinResult` (plan +
    coverage report + feasibility verdict).  Never writes.
    """
    _creation, dropin = _lazy()
    conn = _connection(rdmo_app, conn)
    from rdmo_questionary_tui import variants
    return dropin.run_feasibility(conn, doi, variants.get_variant(key),
                                  doi_json=doi_json)


def create_project(rdmo_app: Path, result: Any, conn: Any = None) -> Any:
    """Create the project for a *feasible* evaluation (creation reuse)."""
    creation, _dropin = _lazy()
    conn = _connection(rdmo_app, conn)
    return creation.create_project(conn, result)
