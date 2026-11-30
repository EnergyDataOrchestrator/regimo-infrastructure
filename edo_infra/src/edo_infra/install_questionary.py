"""Install the RDMO standard questionary (rdmo-catalog) into the local instance.

Imports the official RDMO question catalog
(https://github.com/rdmorganiser/rdmo-catalog) into the local RDMO dev instance
(``Servers/rdmo-app``) via ``manage.py import``:

1. **Catalog checkout** — uses ``--catalog`` if an rdmo-catalog checkout
   already exists locally; otherwise shallow-clones ``--repo`` into ``--dest``
   (default ``infrastructure/.cache/rdmo-catalog``), skipping the clone when
   the destination already looks like a checkout.
2. **Imports** — the five XML files in dependency order (as documented in
   ``infrastructure/README.md``): ``domain/attributes.xml``,
   ``conditions/conditions.xml``, ``options/optionsets.xml``,
   ``conditions/conditions.xml`` again (conditions may reference options and
   attributes imported in the preceding steps) and
   ``questions/questions-rdmo.xml``. ``manage.py import`` is idempotent —
   entities are matched by URI and updated in place.
3. **Verification** — configures Django from the instance and prints the
   installed catalogs plus attribute/condition/option/question counts.

The import runs with the instance env python (``env/bin/python manage.py``),
so only the catalog checkout step touches the outer environment.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import click

from .paths import DEFAULT_CATALOG_DEST, DEFAULT_RDMO_APP

#: rdmo-catalog upstream repository
DEFAULT_CATALOG_REPO = "https://github.com/rdmorganiser/rdmo-catalog.git"

#: the XML files to import, in dependency order (conditions are imported
#: twice: once for themselves, once after options/attributes exist).
#: Current rdmo-catalog ``main`` branch keeps the curated content under
#: ``rdmorganiser/`` (data model 2.0.0+).
CATALOG_PREFIX = "rdmorganiser"
IMPORT_FILES = [
    "domain/attributes.xml",
    "conditions/conditions.xml",
    "options/optionsets.xml",
    "conditions/conditions.xml",
    "questions/questions-rdmo.xml",
]


def _run(cmd: list, cwd: Path | None = None) -> subprocess.CompletedProcess:
    click.echo(f"  $ {' '.join(str(c) for c in cmd)}")
    return subprocess.run([str(c) for c in cmd], cwd=cwd)


@click.command("install-questionary")
@click.option("--rdmo-app", type=click.Path(exists=True, file_okay=False,
                                            path_type=Path),
              default=DEFAULT_RDMO_APP, show_default=True,
              help="RDMO instance directory.")
@click.option("--catalog", type=click.Path(exists=True, file_okay=False,
                                           path_type=Path),
              default=None,
              help="existing rdmo-catalog checkout to import from "
                   "(skips cloning).")
@click.option("--repo", default=DEFAULT_CATALOG_REPO, show_default=True,
              help="rdmo-catalog repository to clone.")
@click.option("--branch", default=None,
              help="clone this catalog branch instead of the repo default "
                   "(e.g. a release branch matching the RDMO version).")
@click.option("--dest", type=click.Path(file_okay=False, path_type=Path),
              default=DEFAULT_CATALOG_DEST, show_default=True,
              help="where to clone the catalog when --catalog is not given.")
@click.option("--clone-only", is_flag=True,
              help="only obtain the catalog checkout, don't import.")
@click.option("--dry-run", is_flag=True,
              help="show what would be done without changing anything.")
def install_questionary(rdmo_app: Path, catalog: Path | None, repo: str,
                        branch: str | None, dest: Path, clone_only: bool,
                        dry_run: bool):
    """Install the RDMO standard questionary (rdmo-catalog) via manage.py import."""
    rdmo_app = rdmo_app.resolve()
    env_python = rdmo_app / "env" / "bin" / "python"

    click.echo(f"RDMO instance : {rdmo_app}")

    # -- sanity checks -------------------------------------------------------
    # the instance env python is only needed for the import/verify phases
    if not (rdmo_app / "manage.py").exists():
        click.echo(f"ERROR: missing rdmo-app checkout: {rdmo_app}", err=True)
        raise SystemExit(2)
    if not (dry_run or clone_only) and not env_python.exists():
        click.echo(f"ERROR: missing RDMO virtualenv (env/bin/python): {env_python}\n"
                   "       create it first, see infrastructure/README.md", err=True)
        raise SystemExit(2)

    # -- 1. obtain the rdmo-catalog checkout ---------------------------------
    if catalog is not None:
        catalog = catalog.resolve()
        click.echo(f"Catalog source: {catalog} (given)")
    else:
        dest = dest.resolve()
        if (dest / ".git").exists() or any(dest.glob("questions/*.xml")):
            click.echo(f"OK: catalog checkout already present: {dest}")
        else:
            cmd = ["git", "clone", "--depth", "1"]
            if branch:
                cmd += ["--branch", branch]
            cmd += [repo, str(dest)]
            if dry_run:
                click.echo(f"(dry-run) would run: {' '.join(cmd)}")
            elif _run(cmd).returncode != 0:
                click.echo("ERROR: git clone failed", err=True)
                raise SystemExit(1)
        catalog = dest

    if dry_run:
        click.echo("(dry-run) import and verification skipped")
        return

    # -- 2. import the catalog XMLs into the RDMO instance -------------------
    missing = [name for name in IMPORT_FILES
               if not (catalog / CATALOG_PREFIX / name).is_file()]
    if missing:
        click.echo(f"ERROR: files missing in {catalog}: {', '.join(missing)}\n"
                   "       (an old checkout or wrong branch? try re-cloning "
                   "into a fresh --dest)", err=True)
        raise SystemExit(1)

    if clone_only:
        click.echo("OK: clone-only requested, skipping the import")
        return

    for name in IMPORT_FILES:
        if _run([env_python, "manage.py", "import",
                 catalog / CATALOG_PREFIX / name],
                cwd=rdmo_app).returncode != 0:
            click.echo(f"ERROR: importing {name} failed", err=True)
            raise SystemExit(1)

    # -- 3. verify: catalogs and element counts ------------------------------
    verify = (
        "import django, os; "
        "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); "
        "django.setup(); "
        "from rdmo.conditions.models import Condition; "
        "from rdmo.domain.models import Attribute; "
        "from rdmo.options.models import Option; "
        "from rdmo.questions.models import Catalog, Question; "
        "assert Catalog.objects.exists(), 'no catalog imported'; "
        "[print('  catalog:', c.uri) for c in Catalog.objects.order_by('uri')]; "
        "print('  attributes :', Attribute.objects.count()); "
        "print('  conditions :', Condition.objects.count()); "
        "print('  options    :', Option.objects.count()); "
        "print('  questions  :', Question.objects.count())"
    )
    if _run([env_python, "-c", verify], cwd=rdmo_app).returncode != 0:
        click.echo("ERROR: verification failed", err=True)
        raise SystemExit(1)

    click.echo("\nDone. The standard questionary is now available when "
               "creating a project in the web UI.")
    click.echo("The catalog checkout stays in place for re-imports "
               "(the import is idempotent).")
