"""Questionary management logic for the edo-infra admin TUI (CF2-010-T02).

Reuses the FEAT-010 machinery from ``rdmo_questionary_tui`` — variants,
ORM payload scripts, the two-env bridge and the XML preview — without
duplicating any ORM payload.  Like the rest of ``edo-infra`` the imports
are lazy with a loud, actionable error so the package stays installable
standalone (click-only; the ``rdmo_questionary_tui`` package lives in the
edo uv-workspace).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import click

#: the stdout marker the inspect payload prints its JSON summary behind
_RESULT_MARKER = "RESULT "


def _lazy():
    """Import the FEAT-010 package, or exit with a helpful message."""
    try:
        from rdmo_questionary_tui import orm_ops, preview, rdmo_bridge, variants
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
    return orm_ops, preview, rdmo_bridge, variants


@dataclass(frozen=True)
class VariantState:
    """One row of the questionary view."""

    key: str
    label: str
    description: str
    installed: bool


def parse_inspect(stdout: str) -> dict[str, Any]:
    """Extract the per-variant installed-state dict from an inspect stdout."""
    for line in stdout.splitlines():
        if line.startswith(_RESULT_MARKER):
            import json

            return json.loads(line[len(_RESULT_MARKER):])
    return {}


def variant_states(
    rdmo_app: Path,
    conn: Any = None,
) -> list[VariantState]:
    """Read every variant's install state from the instance (inspect reuse)."""
    orm_ops, _preview, rdmo_bridge, variants = _lazy()
    if conn is None:
        conn = rdmo_bridge.HostRdmoConnection(rdmo_app=rdmo_app)
    assert conn is not None  # for the type checker: conn is a bridge now
    states: list[VariantState] = []
    for variant in variants.all_variants():
        result = conn.run_python(orm_ops.inspect_script(variant))
        rdmo_bridge._assert_ok(result)
        state = parse_inspect(result.stdout)
        # installed == the variant's own catalog exists (sections are shared
        # across variants — see the FEAT-010 list command)
        installed = bool(state.get("catalogs"))
        states.append(VariantState(
            key=variant.key,
            label=variant.label,
            description=variant.description,
            installed=installed,
        ))
    return states


def preview_text(key: str) -> str:
    """Render a variant's catalog from its XML sources (preview reuse)."""
    _orm_ops, preview, _bridge, variants = _lazy()
    variant = variants.get_variant(key)
    lines = [f"=== {key}: {variant.label} ==="]
    for catalog in preview.preview_variant(variant.xml_dir, variant.catalog_uris):
        lines.append(f" catalog: {catalog['title']}")
        for section in catalog["sections"]:
            lines.append(f"  section: {section['title']}")
            for page in section["pages"]:
                lines.append(f"    page: {page['title']} "
                             f"({len(page['questions'])} questions)")
                for q in page["questions"]:
                    lines.append(f"    - ({q['widget_type']}) {q['text']}"
                                 f"  -> {q['attribute']}")
                for qs in page["questionsets"]:
                    lines.append(f"       [collection] {qs['title']}")
    return "\n".join(lines)


def add_variant(rdmo_app: Path, key: str, conn: Any = None) -> str:
    """Import one variant into the instance (import_script reuse)."""
    orm_ops, _preview, rdmo_bridge, variants = _lazy()
    if conn is None:
        conn = rdmo_bridge.HostRdmoConnection(rdmo_app=rdmo_app)
    assert conn is not None
    return rdmo_bridge.run_in_host(
        conn, "import", orm_ops.import_script(variants.get_variant(key)))


def remove_variant(rdmo_app: Path, key: str, conn: Any = None) -> str:
    """Delete one variant's questionary from the instance (remove_script reuse)."""
    orm_ops, _preview, rdmo_bridge, variants = _lazy()
    if conn is None:
        conn = rdmo_bridge.HostRdmoConnection(rdmo_app=rdmo_app)
    assert conn is not None
    return rdmo_bridge.run_in_host(
        conn, "remove", orm_ops.remove_script(variants.get_variant(key)))
