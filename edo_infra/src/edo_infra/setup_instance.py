"""Build/create the local RDMO dev instance (``Servers/rdmo-app``).

Equivalent of the manual "rebuild from scratch" steps, idempotent:

1. **Virtualenv** — creates ``env`` (uv-managed, default Python 3.12) if
   ``env/bin/python`` does not exist yet.
2. **rdmo package** — installs the latest PyPI ``rdmo`` into the env
   (skipped when ``import rdmo`` already succeeds).
3. **Settings** — copies ``config/settings/sample.local.py`` to
   ``config/settings/local.py`` **only if ``local.py`` does not exist yet**;
   an existing ``local.py`` (e.g. with ``DEBUG = True`` and a ``SECRET_KEY``)
   is never touched.
4. **Database** — runs ``manage.py migrate``.
5. **Superuser** — creates ``admin`` with password ``admin`` if that
   username does not exist yet (never resets an existing account).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import click

from .paths import DEFAULT_RDMO_APP

CREATE_SUPERUSER_CODE = """\
import django, os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from django.contrib.auth.models import User
user, created = User.objects.get_or_create(
    username='admin', defaults={'is_superuser': True, 'is_staff': True})
if created:
    user.set_password('admin')
    user.save()
print('created superuser admin/admin' if created else 'admin already exists')
"""


def _run(cmd: list, cwd: Path | None = None,
         capture: bool = False) -> subprocess.CompletedProcess:
    click.echo(f"  $ {' '.join(str(c) for c in cmd)}")
    return subprocess.run([str(c) for c in cmd], cwd=cwd,
                          capture_output=capture, text=capture)


@click.command("setup-instance", short_help="Build/create the local RDMO dev instance.")
@click.option("--rdmo-app", type=click.Path(exists=True, file_okay=False,
                                            path_type=Path),
              default=DEFAULT_RDMO_APP, show_default=True,
              help="RDMO instance directory (the rdmo-app checkout).")
@click.option("--python", default="3.12", show_default=True,
              help="Python version for the instance virtualenv.")
@click.option("--dry-run", is_flag=True,
              help="show the plan without changing anything.")
def setup_instance(rdmo_app: Path, python: str, dry_run: bool):
    """Build/create a RDMO dev instance from scratch.

    Creates the instance env, installs rdmo, copies local.py (only if
    missing), migrates and creates a default superuser (admin/admin).
    Idempotent — safe to re-run; existing env, settings and users are kept.
    """
    rdmo_app = rdmo_app.resolve()
    env_python = rdmo_app / "env" / "bin" / "python"
    local_py = rdmo_app / "config" / "settings" / "local.py"
    sample_py = rdmo_app / "config" / "settings" / "sample.local.py"

    click.echo(f"RDMO instance : {rdmo_app}")

    # -- sanity checks -------------------------------------------------------
    if not (rdmo_app / "manage.py").is_file():
        click.echo(f"ERROR: not a rdmo-app checkout (no manage.py): {rdmo_app}",
                   err=True)
        raise SystemExit(2)

    if dry_run:
        click.echo("(dry-run) plan:")
        if not env_python.exists():
            click.echo(f"  + uv venv --python {python} env")
        click.echo("  + uv pip install --python env/bin/python rdmo"
                   "           (unless already importable)")
        if not local_py.exists():
            click.echo("  + cp config/settings/sample.local.py"
                       " config/settings/local.py")
        click.echo("  + env/bin/python manage.py migrate")
        click.echo("  + create superuser admin/admin (if username missing)")
        return

    # -- 1. virtualenv --------------------------------------------------------
    if env_python.exists():
        click.echo(f"OK: env already present ({env_python})")
    else:
        if _run(["uv", "venv", "--python", python, "env"],
                cwd=rdmo_app).returncode != 0:
            click.echo("ERROR: uv venv failed", err=True)
            raise SystemExit(1)

    # -- 2. rdmo package ------------------------------------------------------
    probe = _run([env_python, "-c", "import rdmo; print(rdmo.__version__)"],
                 cwd=rdmo_app, capture=True)
    if probe.returncode == 0:
        click.echo(f"OK: rdmo already installed "
                   f"({probe.stdout.strip()})")
    else:
        if _run(["uv", "pip", "install", "--python", env_python, "rdmo"],
                cwd=rdmo_app).returncode != 0:
            click.echo("ERROR: uv pip install rdmo failed", err=True)
            raise SystemExit(1)

    # -- 3. local settings ----------------------------------------------------
    if local_py.exists():
        click.echo(f"OK: local.py already present ({local_py})")
    elif sample_py.is_file():
        shutil.copy(sample_py, local_py)
        click.echo(f"Wrote default settings  -> {local_py}"
                   " (edit DEBUG/SECRET_KEY/database to taste)")
    else:
        click.echo(f"ERROR: neither {local_py} nor {sample_py} exist;"
                   " is the checkout up to date?", err=True)
        raise SystemExit(1)

    # -- 4. migrations --------------------------------------------------------
    if _run([env_python, "manage.py", "migrate"],
            cwd=rdmo_app).returncode != 0:
        click.echo("ERROR: migrate failed", err=True)
        raise SystemExit(1)

    # -- 5. default superuser -------------------------------------------------
    if _run([env_python, "-c", CREATE_SUPERUSER_CODE],
            cwd=rdmo_app).returncode != 0:
        click.echo("ERROR: creating the superuser failed", err=True)
        raise SystemExit(1)

    click.echo("\nDone. Start the dev server with:")
    click.echo(f"  cd {rdmo_app}")
    click.echo("  env/bin/python manage.py runserver   # → http://127.0.0.1:8000/")
    click.echo("Sign in as admin/admin (local dev only).")
