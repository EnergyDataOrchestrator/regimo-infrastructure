"""EDO admin TUI — the transformation registry browser (CF2-012-T04).

The first screen of the [[FEAT-011]] edo-infra admin TUI: it lists every
transformation specification the registry discovers (canonical
``map.linkml-map.yaml`` folders + legacy flat specs) and shows the details of
the selected spec — no changes, a read-only surface for the data steward.

The registry lives in ``rdmo_questionary_tui.transform_registry`` (a
uv-workspace member of the edo umbrella).  Like the rest of ``edo-infra`` the
import is lazy with a loud, actionable error so the package stays installable
standalone (click-only).

Textual runtime pitfalls honoured (learned in [[FEAT-010]]): the detail pane
is updated in place instead of ``push_screen`` from a callback (worker rules).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import click

from .paths import EDO_ROOT

#: the canonical registry roots in the edo checkout
CANONICAL_ROOTS = (
    EDO_ROOT / "schema" / "transformations",
    EDO_ROOT / "infrastructure" / "fuseki-proto" / "inputs" / "trafos",
)

#: marker columns of the registry table (pure data, unit-tested)
COLUMNS = ("key", "transformation", "classes", "status")


def _lazy_registry():
    """Import the registry, or exit with a helpful message."""
    try:
        from rdmo_questionary_tui.transform_registry import discover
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
    return discover


def resolve_roots(roots: tuple[Path, ...] | None) -> list[Path]:
    """``--root`` overrides, else the canonical roots that exist (never none)."""
    if roots:
        return [Path(r).resolve() for r in roots]
    existing = [r for r in CANONICAL_ROOTS if r.is_dir()]
    return existing or [Path(r) for r in CANONICAL_ROOTS]


def load_registry(roots: list[Path]) -> Any:
    """Discover the registry over ``roots`` (loud if the package is missing)."""
    discover = _lazy_registry()
    return discover(roots)


def registry_rows(result: Any) -> list[tuple[str, str, str, str]]:
    """Table rows for a :class:`DiscoveryResult` — specs first (sorted),
    then the loud errors, status ``ok`` / ``error``."""
    rows = [
        (spec.key, f"{spec.source_schema} -> {spec.target_schema}",
         str(spec.class_count), "ok")
        for spec in sorted(result.specs, key=lambda s: s.key)
    ]
    rows += [
        (error.path.parent.name if error.path.name == "map.linkml-map.yaml"
         else error.path.name, str(error.path), "—", "error")
        for error in sorted(result.errors, key=lambda e: str(e.path))
    ]
    return rows


def detail_text(entry: Any) -> str:
    """Detail pane text for one spec or error record."""
    if getattr(entry, "reason", None) is not None:  # SpecError
        return f"[b]ERROR[/b] {entry.path}\n\n{entry.reason}"
    return (
        f"[b]{entry.title}[/b]\n"
        f"id      : {entry.id}\n"
        f"source  : {entry.source_schema}\n"
        f"target  : {entry.target_schema}\n"
        f"classes : {entry.class_count}\n"
        f"file    : {entry.path}"
    )


def run_tui(roots: list[Path]) -> int:
    """Build and run the admin TUI over ``roots`` (loud if extras are missing)."""
    try:
        from .admin_tui_app import EdoAdminApp  # textual import lives here
    except ImportError as exc:  # pragma: no cover - depends on outer env
        click.echo(
            "ERROR: the 'textual' package is not importable in this "
            f"environment ({exc}).\n"
            "       It is an optional dependency of edo-infra: install the "
            "'tui' extra, e.g.:\n"
            "         uv pip install -e 'infrastructure/edo_infra[tui]'",
            err=True,
        )
        raise SystemExit(2) from exc

    result = load_registry(roots)
    app = EdoAdminApp(result, roots)
    app.run()
    return 0
