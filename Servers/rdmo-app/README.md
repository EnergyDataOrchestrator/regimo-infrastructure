# rdmo-app — the local EDO RDMO dev instance

This directory (`infrastructure/Servers/rdmo-app`) is the **local RDMO
instance of the EDO project**. It is a standard
[rdmo-app](https://github.com/rdmorganiser/rdmo) checkout provisioned by
`edo-infra` (see below) and is **git-ignored except this README** — the
database, the virtualenv and the local settings are machine-local state and
are never committed.

RDMO is a tool to support the systematic planning, organisation and
implementation of the data management throughout the course of a research
project. RDMO is funded by the Deutsche Forschungsgemeinschaft (DFG).

<dl>
  <dt>Home Page</dt>
  <dd><a href="https://rdmorganiser.github.io">https://rdmorganiser.github.io</a></dd>
  <dt>RDMO source code repository</dt>
  <dd><a href="https://github.com/rdmorganiser/rdmo">https://github.com/rdmorganiser/rdmo</a></dd>
  <dt>Documentation</dt>
  <dd><a href="http://rdmo.readthedocs.io">http://rdmo.readthedocs.io</a></dd>
  <dt>Demo</dt>
  <dd><a href="https://rdmo.aip.de">https://rdmo.aip.de</a></dd>
</dl>

---

## Bring-up on a development computer

Everything is driven by `edo-infra`, the maintenance CLI that lives in
`infrastructure/edo_infra` and is a member of the uv workspace defined in the
edo root `pyproject.toml`. All commands are idempotent — safe to re-run.

### 0. Prerequisites

* the EDO checkout (`edo-fresh`) with its root `pyproject.toml`
* [uv](https://docs.astral.sh/uv/) on the PATH (it manages Python versions)
* network access for the initial `uv`/PyPI fetches and the rdmo-catalog clone
* the rdmo-app skeleton itself — if this directory does not exist yet, clone
  the upstream skeleton (plain checkout, **no** nested git repo is kept):

  ```bash
  git clone https://github.com/rdmorganiser/rdmo-app.git infrastructure/Servers/rdmo-app
  ```

### 1. Create the instance (env + rdmo + database + admin)

```bash
# from anywhere inside the edo repo
uv run edo-infra setup-instance
```

This (see `edo_infra/setup_instance.py`):

1. creates the virtualenv `env` (uv-managed, Python 3.12),
2. installs the latest PyPI `rdmo` into it (skipped when already importable),
3. copies `config/settings/sample.local.py` to `config/settings/local.py`
   **only if `local.py` is missing** — an existing `local.py` (with
   `DEBUG = True` and a `SECRET_KEY`) is never overwritten,
4. runs `manage.py migrate` (SQLite database `db.sqlite3`),
5. creates the superuser **`admin` / password `admin`** (dev credentials —
   never reset an existing account).

`--dry-run` previews the plan; `--python 3.11` picks another Python.

### 2. Import the standard questionary (rdmo-catalog)

```bash
uv run edo-infra install-questionary
```

Shallow-clones the official
[rdmo-catalog](https://github.com/rdmorganiser/rdmo-catalog) into
`infrastructure/.cache/rdmo-catalog` and imports the curated
`rdmorganiser/` content (domain/attributes, options, conditions, questions).
Idempotent — the import is URI-matched.

### 3. Install the EDO questionary variants and the maDMP plugin

```bash
uv run edo-infra install-pigeon-questionary   # pigeon variants (dublin-core, kit, oep, zenodo)
uv run edo-infra install-exporter             # maDMP export plugin + GET /api/v1/madmp/projects/{pk}/
# optional, for machine access to the exporter API:
uv run edo-infra install-exporter --create-token admin
```

`install-pigeon-questionary` installs the EDO pigeon variants from
`schema/source_models/pigeon/variants/` into the instance;
`install-exporter` installs `components/socket-rdmo/madmp-exporter` as an
editable plugin and registers it in `config/settings/local.py` and
`config/urls.py`.

### 4. Run the instance

```bash
cd infrastructure/Servers/rdmo-app
env/bin/python manage.py runserver 127.0.0.1:8000
```

Open <http://127.0.0.1:8000> and log in as `admin` / `admin`. The instance
env's Python is also the interpreter for every command that touches the RDMO
ORM (the `edo-infra` commands re-execute themselves with it automatically):

```bash
infrastructure/Servers/rdmo-app/env/bin/python manage.py <command>
```

### 5. Seed content for the EDO walkthroughs

With the server running (or at least migrated):

```bash
# instantiate the Measurement_02 walkthrough project (locate by title, import only when absent)
infrastructure/Servers/rdmo-app/env/bin/python testing/rdmo/seed_project.py
# …or via the steward:
uv run rdmo-steward seed-project

# create a project from a DOI (DataCite metadata → standard questionary), dry-run first:
uv run edo-infra create-project-from-doi --dry-run
uv run edo-infra create-project-from-doi
```

The `rdmo-steward tui` also seeds (press `s`) and browses the installed
questionaries; `edo-infra reset-projects --list` shows (and
`reset-projects` clears) projects when fixtures need a clean re-import.

### 6. Point the EDO test suites at the instance

The live tests of `rdmo-steward`, `madmp-exporter` and `edo-infra` locate the
instance by convention at `infrastructure/Servers/rdmo-app` (overridable via
the `RDMO_APP` environment variable). No extra setup is needed once the
instance exists; tests that require a *running* server are marked and skipped
when the server is not reachable.

---

## What lives here (and what never gets committed)

| path | role | in git? |
|---|---|---|
| `README.md` | this file | **yes** (only tracked file) |
| `config/settings/local.py` | instance settings (`DEBUG`, `SECRET_KEY`, plugin registration) | no |
| `db.sqlite3` | the dev database | no |
| `env/` | virtualenv with `rdmo` (+ EDO plugins) | no |
| `static_root/` | collected static files | no |
| `config/`, `urls.py`, `manage.py`, … | the rdmo-app skeleton (upstream clone; the maDMP API route `api/v1/madmp/` is wired into `config/urls.py`) | no |

To rebuild the instance from scratch on a new machine: delete this directory,
re-clone the skeleton (step 0) and run steps 1–3 again.

> **History note:** this directory used to be a git submodule and later an
> embedded upstream clone (one local commit wiring the maDMP route). The
> embedded `.git` was retired (backed up as a git bundle in `/tmp`) so the
> instance is plain machine-local state and only this README is tracked.
