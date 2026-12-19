"""Retired entry point: install a detected RDMO export plugin.

Exporter install/remove authority is ``rdmo-steward exporters`` (user decision
2026-12-19, [[Pigeon Context Map]] §9 decision 3).  This command is kept only as
a thin, deprecated redirect so existing invocations
(``edo-infra install-exporter``) still work: every action delegates to the
``rdmo_steward.exporters`` library API — there is no second exporter installer
implementation here.

Prefer one of:

* ``rdmo-steward exporters list | install <key> | remove <key>`` — the single
  authority for exporter install/remove (the TUI exposes the same actions).
* The Pigeon Exporter & Questionary Admin panel / REST API
  (``GET /api/v1/exporters``, ``POST /api/v1/exporters/{key}/install|remove``),
  which delegates to the same authority.

The ``rdmo_steward`` package is imported lazily: ``edo-infra`` stays installable
standalone (click-only dependency); inside the edo uv-workspace umbrella env the
package is always present.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import click

from .paths import DEFAULT_EXPORTER, DEFAULT_RDMO_APP

_REDIRECT_HINT = (
    "       Exporter install/remove authority is 'rdmo-steward exporters'. "
    "Prefer:\n"
    "         rdmo-steward exporters list\n"
    "         rdmo-steward exporters install <key>\n"
    "         rdmo-steward exporters remove <key>\n"
    "       or the Pigeon Exporter & Questionary Admin panel / REST API "
    "(/api/v1/exporters)."
)


def _lazy_import():
    """Import the authoritative implementer, or exit with a helpful message."""
    try:
        from rdmo_steward import exporters as exporter_ops
        from rdmo_steward.rdmo_bridge import HostRdmoConnection
    except ImportError as exc:  # pragma: no cover - depends on outer env
        click.echo(
            "ERROR: the 'rdmo_steward' package is not importable in "
            f"this environment ({exc}).\n"
            "       It is a uv-workspace member of the edo umbrella "
            "(components/socket-rdmo/rdmo-steward).\n"
            "       Run this command from the edo umbrella env, or install "
            "the package, e.g.:\n"
            "         uv pip install -e "
            "components/socket-rdmo/rdmo-steward\n" + _REDIRECT_HINT,
            err=True,
        )
        raise SystemExit(2) from exc
    return exporter_ops, HostRdmoConnection


def _resolve_spec(exporter_ops, exporter: Path):
    """Find the discovered ``ExporterSpec`` for an exporter directory."""
    specs = exporter_ops.discover_exporters()
    for spec in specs:
        if spec.path.resolve() == exporter.resolve():
            return spec
    try:
        return exporter_ops.get_exporter(exporter.name)
    except KeyError:
        detected = ", ".join(spec.key for spec in specs) or "(none)"
        click.echo(
            f"ERROR: no detected exporter matches {exporter}; "
            f"detected keys: {detected}",
            err=True,
        )
        raise SystemExit(2) from None


@click.command("install-exporter")
@click.option("--rdmo-app", type=click.Path(exists=True, file_okay=False,
                                            path_type=Path),
              default=DEFAULT_RDMO_APP, show_default=True,
              help="RDMO instance directory.")
@click.option("--exporter", type=click.Path(exists=True, file_okay=False,
                                            path_type=Path),
              default=DEFAULT_EXPORTER, show_default=True,
              help="Exporter package directory (default: maDMP exporter).")
@click.option("--uv", "uv_exe", default="uv", show_default=True,
              help="uv executable used for the env install.")
@click.option("--create-token", metavar="USER",
              help="after installing, create/print a DRF token for USER.")
@click.option("--dry-run", is_flag=True,
              help="show what would be done without changing anything.")
def install_exporter(rdmo_app: Path, exporter: Path, uv_exe: str,
                     create_token: str | None, dry_run: bool):
    """Install a detected export plugin into the local RDMO instance.

    Deprecated redirect: delegates to the single authority
    ``rdmo-steward exporters`` (via the ``rdmo_steward.exporters`` library).
    """
    exporter_ops, HostRdmoConnection = _lazy_import()
    rdmo_app = rdmo_app.resolve()
    exporter = exporter.resolve()
    env_python = rdmo_app / "env" / "bin" / "python"
    local_py = rdmo_app / "config" / "settings" / "local.py"
    urls_py = rdmo_app / "config" / "urls.py"

    click.echo(f"RDMO instance : {rdmo_app}")
    click.echo(f"Exporter      : {exporter}")
    click.echo("NOTE: 'edo-infra install-exporter' is deprecated; "
               "delegating to 'rdmo-steward exporters'.")

    spec = _resolve_spec(exporter_ops, exporter)
    click.echo(f"Exporter key  : {spec.key} (package {spec.package})")

    # -- sanity checks -------------------------------------------------------
    for path, what in ((rdmo_app / "manage.py", "rdmo-app checkout"),
                       (env_python, "RDMO virtualenv (env/bin/python)"),
                       (exporter / "pyproject.toml", "exporter package"),
                       (local_py, "config/settings/local.py"),
                       (urls_py, "config/urls.py")):
        if not path.exists():
            click.echo(f"ERROR: missing {what}: {path}", err=True)
            if what.startswith("RDMO virtualenv"):
                click.echo("       create it first, see infrastructure/README.md",
                           err=True)
            raise SystemExit(2)

    if dry_run:
        click.echo(f"(dry-run) would install {spec.key} into {rdmo_app}")
        click.echo(f"(dry-run) settings block: {spec.plugin_entry}")
        click.echo(f"(dry-run) urls include  : {spec.url_line.strip()}")
        click.echo("(dry-run) package install, settings/urls patching and "
                   "verification skipped")
        return

    try:
        installed = exporter_ops.install_package(spec, rdmo_app,
                                                 uv_exe=uv_exe)
        added_settings, added_urls = exporter_ops.write_registration(
            spec, rdmo_app)
    except (RuntimeError, OSError, ValueError) as exc:
        click.echo(f"ERROR: {exc}", err=True)
        raise SystemExit(1) from exc

    click.echo(f"OK: {spec.key}: package "
               + ("installed" if installed else "already importable"))
    click.echo(f"OK: settings "
               + ("registered" if added_settings else "already registered"))
    click.echo(f"OK: urls " + ("wired" if added_urls else "already wired"))

    conn = HostRdmoConnection(rdmo_app=rdmo_app)
    try:
        click.echo(exporter_ops.verify(spec, conn))
    except (RuntimeError, OSError, ValueError) as exc:
        click.echo(f"ERROR: verification failed: {exc}", err=True)
        raise SystemExit(1) from exc

    if create_token:
        result = subprocess.run(
            [str(env_python), "manage.py", "drf_create_token", create_token],
            cwd=str(rdmo_app))
        if result.returncode != 0:
            click.echo(f"ERROR: could not create a token for {create_token}",
                       err=True)
            raise SystemExit(1)

    click.echo("\nDone. Restart/reload the RDMO server if it is running "
               "(the autoreloader picks up the settings/urls changes).")
    click.echo("Prefer 'rdmo-steward exporters' or the Pigeon Exporter & "
               "Questionary Admin panel for future changes.")
