# Changelog

All notable changes to the EDO infrastructure repository are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/); versioning: SemVer.

## [Unreleased]

### Fixed
- Pyright diagnostics in `datapackage_project.py`: explicit `cast` for the `transaction.atomic()` context manager, `DEFAULT_COLUMNS_DIR` constant reused as the CLI default and child fallback, unused imports removed.

## [0.4.3] - 2026-12-04

DDD refactoring merge (`refactor/ddd` → `main`, Phases 0–3).

### Changed
- Fuseki prototype consolidation: `fuseki-proto/inputs/` (13 000+ lines of historical inputs — DMP fixtures, SMS payloads, internal-format drafts, transformation references) promoted or archived: the reusable ontology/provenance material lives in `schema/ontology` (`Docs/`, `Docs/provenance/`), the prototype scripts move to `fuseki-proto/prototype/`, the rest is retired. The prototype target schema is renamed `madmp-edo.yaml` (DDD Phase 1).
- Admin/edo-infra TUIs adopt the `rdmo-questionary` component naming (command convention: one distribution = one component = one command).

## [0.4.2] - 2026-12-04

Content-neutral harmonisation release (REL-004 patch cut): aligns the repository on tag `v0.4.2`; no functional changes since v0.4.0.

## [0.4.0] - 2026-12-03

R2 Admin & Export (REL-004): the edo-infra admin TUI becomes the operating surface.

### Added
- Textual admin TUI ([[FEAT-011]]): questionaries, projects, streaming output and the offline test gate (PR #4).
- Transformation registry exposed in the admin TUI ([[CF2-012]]-T04) (PR #3).
- maDMP LinkML schema: optional multivalued `dataset.metadata` block (`Metadata.standard`), following the Cost-extension precedent ([[CF1-009]]-T03).

### Changed
- CF1-008 walkthrough refresh plus the CF2-012-T03-S01 cost target and type hygiene (PR #2).

## [0.3.0] - 2026-12-02

R1 Foundation (REL-003): the edo-infra CLI becomes a package and gains the questionary install.

### Added
- `edo_infra` src-layout package (`infrastructure/edo_infra`, Textual TUI groundwork for [[FEAT-011]]); `edo-infra` console entry point.
- `edo-infra install-pigeon-questionary` command delegating to `rdmo-questionary-tui` (add/remove variants OEP, KIT/RADAR, Dublin-Core, Zenodo on the running RDMO instance).
- `create-project-from-doi` / DOI drop-in support in the instance env; DOI drop-in project export fixtures (oep / kit / dublin-core / zenodo) for testing.
- `create-project-from-datapackage` command and relative-path option resolution fixes (UPL-004 groundwork).

### Changed
- `infrastructure/scripts` renamed to `infrastructure/edo_infra` (src layout) in preparation for further edo-infra functionality.
- The local RDMO instance dir (`Servers/rdmo-app`) is no longer tracked as a submodule; it is git-ignored with the pigeon-catalog export kept as its own fixture.

## [0.2.0] - 2026-11-23

### Fixed
- `trip` / `agnostic-trip` verify stages now `DROP SILENT` their replay named graphs, so no leftover Weatherstation data stays in the Fuseki `/projects` dataset between runs (CF1-013).

## [0.1.0] - 2026-11-23

First release — graph database prototype, transformation tooling and local RDMO instance.

### Added
- `fuseki-proto` stack: Apache Jena Fuseki (TDB2) compose setup with the `/projects` and `/shapes` datasets, SHACL prototype and `project-claim-shapes.ttl`.
- `fuseki-proto` maintenance CLI (`tool/`): lifecycle (start/stop/status/backup/restore/wipe), CF2-003 round trip (`trip`), map-driven agnostic trip (`agnostic-trip run/transform`), linked-instance serialiser (`agnostic-trip instance`) and RO-Crate generation (`crate generate`).
- LinkML Maps DMP→internal and SMS→internal (catalogue rules compiled into `case()` expressions), internal-format schema (v0.2) with funder/funding and Person/contact derivations.
- `edo-infra` maintenance CLI (`scripts/`, src layout, Click): `install-exporter`, `create-project-from-doi`, `reset-projects`, `add-dataset` (papers CSV) — Django commands re-execute under the RDMO instance environment.
- Local RDMO dev instance config (`Servers/rdmo-app` submodule): maDMP exporter plugin route, settings, fixtures.
- Kafka broker configuration (single-node, `edo.projects.v1` topic consumers downstream).
