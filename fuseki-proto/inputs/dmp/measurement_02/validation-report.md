# maDMP export validation report — project 14 "Active power generation through a photovoltaic installation in February 2023"

*Run:* 2026-12-01T20:42:57.041011+00:00 · *plugin:* deployed `rdmo_madmp.exports.MaDMPExport` · *mapping:* `03_P03_S03_madmp-export.mapping.yaml`

Artifacts of this run: `Measurement_02-groundtruth.json` (answers), `Measurement_02.render.json` (plugin render), this report.

## Summary

- mapping-spec rows: 62
- `NOT-ANSWERED`: 18
- `NOT-IN-OUTPUT`: 2
- `OK`: 28
- `PATH-MISSING-IN-CATALOG`: 13
- `RESOLVED-EMPTY`: 1
- answered-but-not-exported values: 6
- structural checks: 36/36 passed
- UI export `Measurement_02-fresh-ui.json` vs. offline render: IDENTICAL

## Traceability matrix (mapping spec -> RDMO -> maDMP)

| location | rdmo path | in catalog | answered | resolved | in output | status |
|---|---|---|---|---|---|---|
| `dmp/title` | `(project title)` |  |  | `maDMP for Active power generation through a photovoltaic ins` | True | **OK** |
| `dmp/created` | `project.created` |  |  | `2026-11-23T03:36:20.248886+00:00` | True | **OK** |
| `dmp/modified` | `project.updated` |  |  | `2026-12-01T20:37:09.887648+00:00` | True | **OK** |
| `dmp/contact/name` | `['project/data_management', 'project/coordination']/name` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/contact/mbox` | `['project/data_management', 'project/coordination']/mbox` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/contact/identifier` | `['project/data_management', 'project/coordination']/identifier` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/contact/identifier_type` | `['project/data_management', 'project/coordination']/identifier_type` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/contributor[0]/name` | `project/dataset/preservation/responsible_person/name` | True | False | `None` | False | **NOT-ANSWERED** |
| `dmp/contributor[0]/mbox` | `project/dataset/preservation/responsible_person/email` | True | False | `None` | False | **NOT-ANSWERED** |
| `dmp/contributor[0]/identifier` | `project/dataset/preservation/responsible_person/identifier` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/contributor[0]/identifier_type` | `project/dataset/preservation/responsible_person/identifier_type` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/contributor[1]/name (set: project/dataset/id)` | `project/dataset/metadata/responsible_person/name` | True | False | `None` | False | **NOT-ANSWERED** |
| `dmp/contributor[1]/mbox (set: project/dataset/id)` | `project/dataset/metadata/responsible_person/email` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/contributor[1]/identifier (set: project/dataset/id)` | `project/dataset/metadata/responsible_person/identifier` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/contributor[1]/identifier_type (set: project/dataset/id)` | `project/dataset/metadata/responsible_person/identifier_type` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/cost[0] "Personal costs for data creation"` | `project/costs/creation/personnel` | True | True | `2.0` | True | **OK** |
| `dmp/cost[1] "Non personal costs for data creation"` | `project/costs/creation/non_personnel` | True | True | `5000` | True | **OK** |
| `dmp/cost[2] "Personal costs for data usage"` | `project/costs/usage/personnel` | True | True | `0` | True | **OK** |
| `dmp/cost[3] "Non personal costs for data usage"` | `project/costs/usage/non_personnel` | True | True | `1500` | True | **OK** |
| `dmp/cost[4] "Personal costs for data storage"` | `project/costs/storage/personnel` | True | True | `0` | True | **OK** |
| `dmp/cost[5] "Non personal costs for data storage"` | `project/costs/storage/non_personnel` | True | True | `2400` | True | **OK** |
| `dmp/cost[6] "Personal costs for metadata curation"` | `project/costs/metadata/personnel` | True | True | `0.5` | True | **OK** |
| `dmp/cost[7] "Non personal costs for metadata curation"` | `project/costs/metadata/non_personnel` | True | True | `1000` | True | **OK** |
| `dmp/cost[8] "Personal costs for PID curation"` | `project/costs/pid/personnel` | True | True | `0` | True | **OK** |
| `dmp/cost[9] "Non personal costs for PID curation"` | `project/costs/pid/non_personnel` | True | True | `200` | True | **OK** |
| `dmp/cost[10] "Personal costs for data anonymization"` | `project/costs/sensitive_data/anonymization/personnel` | True | True | `0` | True | **OK** |
| `dmp/cost[11] "Non personal costs for data anonymization"` | `project/costs/sensitive_data/anonymization/non_personnel` | True | True | `0` | True | **OK** |
| `dmp/cost[12] "Personal costs for data security"` | `project/costs/sensitive_data/security/personnel` | True | True | `0` | True | **OK** |
| `dmp/cost[13] "Non personal costs for data security"` | `project/costs/sensitive_data/security/non_personnel` | True | True | `0` | True | **OK** |
| `dmp/cost[14] "Personal costs for intellectual property rights"` | `project/costs/ipr/personnel` | True | True | `0.25` | True | **OK** |
| `dmp/cost[15] "Non personal costs for intellectual property rights"` | `project/costs/ipr/non_personnel` | True | True | `0` | True | **OK** |
| `dmp/cost[16] "Personal costs for preservation"` | `project/costs/preservation/personnel` | True | True | `0.5` | True | **OK** |
| `dmp/cost[17] "Non personal costs for preservation"` | `project/costs/preservation/non_personnel` | True | True | `1800` | True | **OK** |
| `dmp/dmp_id/identifier` | `(generated)` |  |  | `urn:uuid:5b62b83d-2872-5695-85f2-4b237404dec1` | True | **OK** |
| `dmp/dmp_id/type` | `(fixed)` |  |  | `urn` | True | **OK** |
| `dmp/language` | `project/language` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dmp/project/start` | `project/schedule/project_start` | True | False | `None` | False | **NOT-ANSWERED** |
| `dmp/project/end` | `project/schedule/project_end` | True | False | `None` | False | **NOT-ANSWERED** |
| `dmp/project/title` | `project.title` |  |  | `None` | False | **NOT-IN-OUTPUT** |
| `dmp/project/description` | `project.description` |  |  | `None` | False | **NOT-IN-OUTPUT** |
| `dataset/fields/data_quality_assurance` | `project/dataset/quality_assurance` | True | False | `[]` | False | **NOT-ANSWERED** |
| `dataset/fields/description` | `project/dataset/description` | True | True | `Measured active power produced Published at: https://openene` | True | **OK** |
| `dataset/fields/issued` | `project/dataset/data_publication_date` | True | False | `None` | False | **NOT-ANSWERED** |
| `dataset/fields/keyword` | `project/research_question/keywords` | True | False | `[]` | False | **NOT-ANSWERED** |
| `dataset/fields/language` | `project/dataset/language` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dataset/fields/personal_data` | `project/dataset/sensitive_data/personal_data_yesno/yesno` | True | False | `None` | False | **NOT-ANSWERED** |
| `dataset/fields/preservation_statement` | `project/dataset/preservation/purpose` | True | False | `` | False | **NOT-ANSWERED** |
| `dataset/fields/security_and_privacy[0] "Access authentication"` | `project/dataset/preservation/access_authentication` | True | False | `None` | False | **NOT-ANSWERED** |
| `dataset/fields/sensitive_data` | `project/dataset/sensitive_data/personal_data/bdsg_3_9` | True | False | `None` | False | **NOT-ANSWERED** |
| `dataset/fields/type` | `project/dataset/type` | True | False | `None` | False | **NOT-ANSWERED** |
| `dataset/fields/title_fallback` | `project/dataset/id` | True | True | `Active power generation through a photovoltaic installation ` | True | **OK** |
| `dataset/fields/dataset_id/identifier` | `project/dataset/dataset_identifier` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dataset/fields/dataset_id/type` | `project/dataset/dataset_identifier` | False | False | `None` | False | **PATH-MISSING-IN-CATALOG** |
| `dataset/fields/dataset_id/fallback_identifier` | `project/dataset/id` | True | True | `Active power generation through a photovoltaic installation ` | True | **OK** |
| `dataset/fields/distribution/during/access_url` | `project/dataset/storage/uri` | True | False | `None` | False | **NOT-ANSWERED** |
| `dataset/fields/distribution/during/data_access` | `project/dataset/sharing/yesno` | True | True | `open` | True | **OK** |
| `dataset/fields/distribution/during/format` | `project/dataset/format` | True | True | `["CSV (672 rows x 3 columns; columns: id, datetime, active_p` | True | **OK** |
| `dataset/fields/distribution/after/certified_with` | `project/dataset/preservation/certification` | True | False | `None` | False | **NOT-ANSWERED** |
| `dataset/fields/distribution/after/pid_system` | `project/dataset/pids/system` | True | False | `None` | False | **NOT-ANSWERED** |
| `dataset/fields/distribution/after/host` | `project/dataset/preservation/repository` | True | False | `None` | False | **NOT-ANSWERED** |
| `dataset/fields/distribution/after/license_ref` | `project/dataset/sharing/conditions` | True | True | `None` | False | **RESOLVED-EMPTY** |
| `dataset/fields/distribution/after/license_start_date` | `project/dataset/data_publication_date` | True | False | `None` | False | **NOT-ANSWERED** |

## Answered but not exported (candidate gaps)

| attribute | set_index | text | note |
|---|---|---|---|
| `project/coordination/name` | 0 | mohamed.koubaa@kit.edu | no mapping spec (not part of the maDMP export) |
| `project/dataset/creation_methods` | 0 | Data published 2023-03-13, provided as an OEMetadata datapackage (OEMetadata-2.0 | no mapping spec (not part of the maDMP export) |
| `project/dataset/sharing/conditions` | 0 | CC-BY-4.0 (Creative Commons Attribution 4.0 International) — https://creativecom | MAPPED-BUT-MISSING-IN-OUTPUT | option not in any option map |
| `project/dataset/sharing/repository` | 0 | OpenEnergy Platform | no mapping spec (not part of the maDMP export) |
| `project/funder/name` | 0 | Helmholtz Metadata Collaboration | no mapping spec (not part of the maDMP export) |
| `project/research_question/title` | 0 | Measured active power produced | no mapping spec (not part of the maDMP export) |

## Structural checks (madmp-lightmodel conformance)

| check | ok | detail |
|---|---|---|
| tree root object has "dmp" | ✅ |  |
| dmp/title required and non-empty | ✅ |  |
| dmp/created is ISO-8601 timestamp | ✅ | 2026-11-23T03:36:20.248886+00:00 |
| dmp/modified is ISO-8601 timestamp | ✅ | 2026-12-01T20:37:09.887648+00:00 |
| dmp/contact has name (str) | ✅ |  |
| dmp/contact mbox absent or str | ✅ |  |
| dmp/contributor is a list (if present) | ✅ |  |
| dmp/cost[0] has title and numeric value | ✅ |  |
| dmp/cost[1] has title and numeric value | ✅ |  |
| dmp/cost[2] has title and numeric value | ✅ |  |
| dmp/cost[3] has title and numeric value | ✅ |  |
| dmp/cost[4] has title and numeric value | ✅ |  |
| dmp/cost[5] has title and numeric value | ✅ |  |
| dmp/cost[6] has title and numeric value | ✅ |  |
| dmp/cost[7] has title and numeric value | ✅ |  |
| dmp/cost[8] has title and numeric value | ✅ |  |
| dmp/cost[9] has title and numeric value | ✅ |  |
| dmp/cost[10] has title and numeric value | ✅ |  |
| dmp/cost[11] has title and numeric value | ✅ |  |
| dmp/cost[12] has title and numeric value | ✅ |  |
| dmp/cost[13] has title and numeric value | ✅ |  |
| dmp/cost[14] has title and numeric value | ✅ |  |
| dmp/cost[15] has title and numeric value | ✅ |  |
| dmp/cost[16] has title and numeric value | ✅ |  |
| dmp/cost[17] has title and numeric value | ✅ |  |
| dmp/dataset is a list | ✅ |  |
| dmp/dataset[0] has title (str) | ✅ |  |
| dmp/dataset[0].personal_data in ['no', 'unknown', 'yes'] | ✅ | unknown |
| dmp/dataset[0].sensitive_data in ['no', 'unknown', 'yes'] | ✅ | unknown |
| dmp/dataset[0].dataset_id has identifier (str) | ✅ |  |
| dmp/dataset[0].dataset_id.type present | ✅ | other |
| dmp/dataset[0].distribution is a list | ✅ |  |
| dmp/dataset[0].distribution[0] has title (str) | ✅ |  |
| dmp/dataset[0].distribution[0].data_access in open|shared|closed|external | ✅ | open |
| dmp/dataset[0].distribution[1] has title (str) | ✅ |  |
| dmp/dataset[0].distribution[1].data_access in open|shared|closed|external | ✅ | open |

Note: the plugin emits the full RDA maDMP shape (contributor, cost, project, …); `madmp-lightmodel.yaml` is the EDO target subset, so unknown top-level keys are expected and not flagged here.