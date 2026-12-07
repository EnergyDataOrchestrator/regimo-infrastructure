# edo-infra

Maintenance CLI for the EDO **infrastructure** parts that live outside Docker:
the local RDMO dev instance (`Servers/rdmo-app`), its plugins and the RDMO
project XML fixtures (`testing/rdmo/` at the edo checkout root).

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
| `create-project-from-doi` | Fetch DataCite metadata for a DOI (default: `10.5445/IR/1000162908`, "Semantico"), map it onto the RDMO standard questionary, create the project (owner membership for `admin`) and export it via RDMO's own XML exporter to `testing/rdmo/`. `--dry-run` prints the value plan only. |
| `reset-projects` | Delete all (or all-but`--keep ID`) RDMO projects so fixture projects can be re-imported cleanly. `--list` shows what would happen. Cascades values/snapshots/memberships; catalogs, questionnaires and users stay. |
| `setup-instance` | Build/create the local RDMO dev instance from scratch: create `env` (uv, Python 3.12), install the latest PyPI `rdmo`, copy `config/settings/sample.local.py` to `config/settings/local.py` (only if `local.py` is missing — existing settings are never overwritten), run `manage.py migrate` and create superuser `admin`/`admin` (only if that username doesn't exist). Idempotent — safe to re-run. `--dry-run` previews the plan, `--python` picks the Python version. |
| `add-dataset` | Add a `project/dataset` block (id/name/description/format/creation date) to a fixture project XML, optionally with paper rows from a CSV (`--papers`, columns Author, Publication Date, Title). Idempotent: aborts when a dataset with the same name already exists. |
| `tui` | Open the edo-infra admin TUI — the transformation registry browser ([[FEAT-011]] seed): lists every linkml-map transformation spec the registry discovers over the canonical roots (`schema/transformations`) plus `--root` overrides, shows the selected spec's detail (source → target schema, class count, file), `r` re-scans, `q` quits. Screens: `c` command palette (option form + confirm gate for destructive commands, live streaming output pane, `x` cancels a running child), `v` questionaries, `p` projects, `s` runtime stack (what is running right now — root compose stack, Fuseki, host processes; `r` refresh, `t` stop / `s` start / `x` restart the selected component with a confirm gate, unmanaged host processes are read-only). Broken spec files are listed as loud `error` rows, never hidden. Needs the `rdmo_steward` package and the `tui` extra (loud exit 2 when missing). |
| `stack list` | Show every running piece of project software: the root compose stack (Kafka bus layer, schema-registry, socket-ux, NovaCrate, bus-view, regimo-core trigger/recorder, socket-instrument), the Fuseki graph database (`infrastructure/fuseki-proto`) and host processes (the local RDMO `runserver`, stray `uvicorn socket_ux` dev servers — flagged as `unmanaged`). Read-only. |
| `stack stop NAME` | Stop one component through its own manager: `docker compose -f <owning file> stop <service>` for docker components, SIGTERM to the process for host components (`rdmo-app`). |
| `stack start NAME` | Start one component: `docker compose up -d <service>` (warns that `regimo-core-trigger` needs `RDMO_API_TOKEN` in the environment), for `rdmo-app` a detached `nohup manage.py runserver` logging to `runserver.log`, host dev servers without a start story are refused with a pointer to the terminal that owns them. |
| `stack restart NAME` | `restart` (docker) or stop-then-start (host) one component. |

## Examples

```bash
edo-infra install-exporter                     # + --create-token admin for machine access
edo-infra install-questionary                  # import the rdmo-catalog (standard questionary)
edo-infra setup-instance                       # rebuild env + rdmo + migrate + admin/admin
edo-infra create-project-from-doi --dry-run    # value plan only
edo-infra reset-projects --list                # show projects
edo-infra add-dataset --help                   # add a dataset to a fixture XML
edo-infra tui                                  # browse the transformation registry
edo-infra stack list                           # what is running right now?
edo-infra stack restart fuseki                 # bounce the graph database
```

All commands default to `infrastructure/Servers/rdmo-app` (`--rdmo_app`) and
`testing/rdmo` at the edo checkout root (`--xml`/`--xml-out`); everything is overridable.

## Layout & roadmap

`edo-infra` is a **src-layout package** (`edo_infra/src/edo_infra/`, tests in
`edo_infra/tests/`), a uv-workspace member of the edo root `pyproject.toml`.
It is the growing home for **local instance administration tooling** — beyond
the click CLI it will get its own **Textual terminal UI** for interactive
administration (questionaries, projects, plugins), mirroring the pattern of
`components/socket-rdmo/rdmo-steward`.
