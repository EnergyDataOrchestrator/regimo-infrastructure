# edo-infra

Maintenance CLI for the EDO **infrastructure** parts that live outside Docker:
the local RDMO dev instance (`Servers/rdmo-app`), its plugins and the RDMO
project XML fixtures (`fixtures/rdmo/`).

The commands that touch the RDMO database (Django ORM) re-execute themselves
with the instance environment (`Servers/rdmo-app/env/bin/python`); the outer
CLI itself only needs Python ≥ 3.10 and `click`.

`edo-infra` is a **member of the uv workspace** defined in the edo root
`pyproject.toml` — from anywhere in the repo, the single shared root
environment is used (no `--project` needed, no per-directory `.venv`):

```bash
# from anywhere inside the edo repo
uv run edo-infra --help

# standalone fallback (creates infrastructure/edo_infra/.venv, avoids the root env)
uv run --project infrastructure/edo_infra edo-infra --help
```

## Commands

| command | what it does |
|---|---|
| `install-exporter` | Install the maDMP export plugin (`components/socket-rdmo/madmp-exporter`) into the RDMO instance: editable `uv pip install`, plugin registration in `config/settings/local.py`, `GET /api/v1/madmp/projects/{pk}/` route in `config/urls.py`, verification. Idempotent. `--create-token USER` adds a DRF token, `--dry-run` shows the plan. |
| `install-questionary` | Install the RDMO standard questionary into the instance: shallow-clone the official [rdmo-catalog](https://github.com/rdmorganiser/rdmo-catalog) into `infrastructure/.cache/rdmo-catalog` (or use `--catalog <dir>`) and run `manage.py import` for the curated content in its `rdmorganiser/` folder — `domain/attributes.xml`, `conditions/conditions.xml`, `options/optionsets.xml`, conditions again, `questions/questions-rdmo.xml` — then verify the catalogs. Idempotent (URI-matched import). `--branch`, `--clone-only`, `--dry-run` available. |
| `create-project-from-doi` | Fetch DataCite metadata for a DOI (default: `10.5445/IR/1000162908`, "Semantico"), map it onto the RDMO standard questionary, create the project (owner membership for `admin`) and export it via RDMO's own XML exporter to `fixtures/rdmo/`. `--dry-run` prints the value plan only. |
| `reset-projects` | Delete all (or all-but`--keep ID`) RDMO projects so fixture projects can be re-imported cleanly. `--list` shows what would happen. Cascades values/snapshots/memberships; catalogs, questionnaires and users stay. |
| `setup-instance` | Build/create the local RDMO dev instance from scratch: create `env` (uv, Python 3.12), install the latest PyPI `rdmo`, copy `config/settings/sample.local.py` to `config/settings/local.py` (only if `local.py` is missing — existing settings are never overwritten), run `manage.py migrate` and create superuser `admin`/`admin` (only if that username doesn't exist). Idempotent — safe to re-run. `--dry-run` previews the plan, `--python` picks the Python version. |
| `add-dataset` | Add a `project/dataset` block (id/name/description/format/creation date) to a fixture project XML, optionally with paper rows from a CSV (`--papers`, columns Author, Publication Date, Title). Idempotent: aborts when a dataset with the same name already exists. |
| `tui` | Open the edo-infra admin TUI — the transformation registry browser ([[FEAT-011]] seed): lists every linkml-map transformation spec the registry discovers over the canonical roots (`schema/transformations`, `fuseki-proto/inputs/trafos`) plus `--root` overrides, shows the selected spec's detail (source → target schema, class count, file), `r` re-scans, `q` quits. Broken spec files are listed as loud `error` rows, never hidden. Needs the `rdmo_questionary_tui` package (loud exit 2 when missing). |

## Examples

```bash
edo-infra install-exporter                     # + --create-token admin for machine access
edo-infra install-questionary                  # import the rdmo-catalog (standard questionary)
edo-infra setup-instance                       # rebuild env + rdmo + migrate + admin/admin
edo-infra create-project-from-doi --dry-run    # value plan only
edo-infra reset-projects --list                # show projects
edo-infra add-dataset --help                   # add a dataset to a fixture XML
edo-infra tui                                  # browse the transformation registry
```

All commands default to `infrastructure/Servers/rdmo-app` (`--rdmo_app`) and
`infrastructure/fixtures/rdmo` (`--xml`/`--xml-out`); everything is overridable.

## Layout & roadmap

`edo-infra` is a **src-layout package** (`edo_infra/src/edo_infra/`, tests in
`edo_infra/tests/`), a uv-workspace member of the edo root `pyproject.toml`.
It is the growing home for **local instance administration tooling** — beyond
the click CLI it will get its own **Textual terminal UI** for interactive
administration (questionaries, projects, plugins), mirroring the pattern of
`components/socket-rdmo/rdmo-questionary-tui`.
