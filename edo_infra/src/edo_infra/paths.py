"""Filesystem layout of the infrastructure checkout (single source of defaults)."""

from __future__ import annotations

from pathlib import Path

#: ``.../infrastructure/edo_infra`` — this package's project directory
PACKAGE_DIR = Path(__file__).resolve().parents[2]
#: ``.../infrastructure/edo_infra/src`` — where the ``edo_infra`` package lives
PACKAGE_SRC = PACKAGE_DIR / "src"
#: ``.../infrastructure``
INFRA_DIR = PACKAGE_DIR.parent
#: ``...`` — the edo root (infrastructure is a submodule of it)
EDO_ROOT = INFRA_DIR.parent

#: default RDMO instance directory
DEFAULT_RDMO_APP = INFRA_DIR / "Servers" / "rdmo-app"
#: shared fixture root at the edo checkout root (see testing/README.md)
DEFAULT_XML_DIR = EDO_ROOT / "testing" / "rdmo"
#: default maDMP exporter package directory
DEFAULT_EXPORTER = EDO_ROOT / "components" / "socket-rdmo" / "madmp-exporter"
#: default checkout destination for the rdmo-catalog (standard questionary)
DEFAULT_CATALOG_DEST = INFRA_DIR / ".cache" / "rdmo-catalog"
