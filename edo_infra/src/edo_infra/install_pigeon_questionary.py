"""Install the EDO Pigeon questionary variants into the local RDMO instance.

This command is a thin delegation to the ``rdmo-questionary-tui`` package
(FEAT-010, merged via PR #3): it does **not** re-implement the ORM logic but
reuses the package's payloads (:func:`rdmo_questionary_tui.orm_ops.import_script`
/ ``inspect_script``) executed inside the RDMO instance env via
:class:`rdmo_questionary_tui.rdmo_bridge.HostRdmoConnection` — the same
two-env pattern as the rest of ``edo-infra``: stdlib-only payload text is
generated in the *outer* env and runs in the *instance* env
(``Servers/rdmo-app/env/bin/python``), the only environment that has
Django + the rdmo models.

The import is idempotent (RDMO's ``manage.py import`` matches entities by URI
and updates them in place), so re-running the command updates an already
installed questionary.  The import order is a hard dependency
(attributes → options → sections → catalog) and is encoded in
``orm_ops.import_script``.

``rdmo_questionary_tui`` is imported lazily: ``edo-infra`` stays installable
standalone (click-only dependency); inside the edo uv-workspace umbrella env
the package is always present (it is a workspace member of ``pyproject.toml``).
"""

from __future__ import annotations

import json
from pathlib import Path

import click

from .paths import DEFAULT_RDMO_APP

#: marker the tui package's ORM payloads print their JSON result with
_RESULT_MARKER = "RESULT "


def _lazy_import():
    """Import the delegating package, or exit with a helpful message."""
    try:
        from rdmo_questionary_tui import orm_ops
        from rdmo_questionary_tui.rdmo_bridge import HostRdmoConnection
        from rdmo_questionary_tui.variants import get_variant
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
    return orm_ops, HostRdmoConnection, get_variant


def parse_inspect(stdout: str) -> dict:
    """Extract the installed-state dict from an ``inspect_script`` stdout."""
    for line in stdout.splitlines():
        if line.startswith(_RESULT_MARKER):
            return json.loads(line[len(_RESULT_MARKER):])
    return {}


def report_state(variant, state: dict) -> bool:
    """Print the inspect summary; return whether the variant is installed."""
    installed = bool(state.get("catalogs"))
    click.echo(f"- catalog(s) : {', '.join(state.get('catalogs', [])) or '—'}")
    click.echo(f"- sections   : {len(state.get('sections', []))}")
    click.echo(f"- attributes : {len(state.get('attributes', []))}")
    click.echo(f"- optionsets : {len(state.get('optionsets', []))}")
    click.echo(f"- options    : {len(state.get('options', []))}")
    click.echo(f"=> {variant.label}: "
               f"{'INSTALLED' if installed else 'not installed'}")
    return installed


def run_install(conn, variant, dry_run: bool = False) -> bool:
    """Import ``variant`` (idempotent) and verify it afterwards.

    Returns the verified installed-state.  With ``dry_run`` the ORM payloads
    are printed instead of executed.
    """
    from rdmo_questionary_tui import orm_ops

    import_script = orm_ops.import_script(variant)
    inspect_script = orm_ops.inspect_script(variant)

    if dry_run:
        click.echo(f"=== import payload ({variant.key}) ===")
        click.echo(import_script)
        click.echo(f"=== verify payload ({variant.key}) ===")
        click.echo(inspect_script)
        return False

    click.echo(f"Importing {variant.label} …")
    result = conn.run_python(import_script)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        click.echo(f"ERROR: import failed (rc={result.returncode}): {detail}",
                   err=True)
        raise SystemExit(1)
    if result.stdout.strip():
        click.echo(result.stdout.rstrip())

    click.echo("Verifying …")
    result = conn.run_python(inspect_script)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        click.echo(f"ERROR: verification failed (rc={result.returncode}): "
                   f"{detail}", err=True)
        raise SystemExit(1)
    state = parse_inspect(result.stdout)
    return report_state(variant, state)


def run_verify(conn, variant) -> bool:
    """Report the currently installed state of ``variant`` (no changes)."""
    from rdmo_questionary_tui import orm_ops

    result = conn.run_python(orm_ops.inspect_script(variant))
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        click.echo(f"ERROR: verification failed (rc={result.returncode}): "
                   f"{detail}", err=True)
        raise SystemExit(1)
    return report_state(variant, parse_inspect(result.stdout))


@click.command("install-pigeon-questionary")
@click.option("--rdmo-app", type=click.Path(exists=True, file_okay=False,
                                            path_type=Path),
              default=DEFAULT_RDMO_APP, show_default=True,
              help="RDMO instance directory.")
@click.option("--variant", type=click.Choice(["oep", "kit", "dublin-core"]),
              default="oep", show_default=True,
              help="Which EDO questionary variant to install.")
@click.option("--verify-only", is_flag=True,
              help="only report the installed state, don't import.")
@click.option("--dry-run", is_flag=True,
              help="show the ORM payloads without executing them.")
def install_pigeon_questionary(rdmo_app: Path, variant: str,
                               verify_only: bool, dry_run: bool):
    """Install an EDO Pigeon questionary variant (OEP / KIT / Dublin-Core).

    Delegates to the rdmo-questionary-tui package: the import runs idempotently
    inside the RDMO instance env (attributes → options → sections → catalog).
    """
    orm_ops, HostRdmoConnection, get_variant = _lazy_import()

    rdmo_app = rdmo_app.resolve()
    if not (rdmo_app / "manage.py").exists():
        click.echo(f"ERROR: missing rdmo-app checkout: {rdmo_app}", err=True)
        raise SystemExit(2)

    var = get_variant(variant)
    conn = HostRdmoConnection(rdmo_app=rdmo_app)
    click.echo(f"RDMO instance : {rdmo_app}")
    click.echo(f"Variant       : {var.key} — {var.label}")

    if verify_only:
        run_verify(conn, var)
        return
    run_install(conn, var, dry_run=dry_run)
    if not dry_run:
        click.echo("\nDone. The questionary is now available when creating a "
                   "project in the web UI (the import is idempotent — rerun "
                   "to update).")
