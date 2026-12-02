"""``python -m edo_infra`` — subprocess entry point for the admin TUI.

The TUI runs commands in a child process so a slow or crashing command can
never take the UI down; this module makes the package executable the same
way the ``edo-infra`` console script is.
"""

from __future__ import annotations

from .cli import cli

if __name__ == "__main__":
    cli()
