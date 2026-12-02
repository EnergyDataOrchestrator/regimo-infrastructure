"""Shared fixtures for the edo-infra test suite."""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

VALID_SPEC = textwrap.dedent("""
    id: https://example.org/trafos/test
    title: Test transformation
    source_schema: answers-source-schema.yaml
    target_schema: madmp-schema.yaml
    class_derivations:
      Cost:
        populated_from: AnswerRow
        slot_derivations:
          title:
            expr: "{attribute}"
""")


@pytest.fixture()
def tmp_roots(tmp_path: Path) -> list[Path]:
    """One registry root with a valid spec and a broken one (no id)."""
    root = tmp_path / "trafos"
    folder = root / "answers__to__test"
    folder.mkdir(parents=True)
    (folder / "map.linkml-map.yaml").write_text(VALID_SPEC, encoding="utf-8")
    broken = root / "broken__to__nothing"
    broken.mkdir()
    (broken / "map.linkml-map.yaml").write_text(
        "title: no id here\n", encoding="utf-8")
    return [root]
