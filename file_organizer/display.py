"""Rich-based terminal output formatting for File Organizer."""

import sys

from rich.console import Console
from rich.theme import Theme

# Force UTF-8 on Windows to avoid encoding issues with special chars
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Custom theme for consistent styling
_theme = Theme({
    "info": "dim cyan",
    "success": "bold green",
    "error": "bold red",
    "warning": "yellow",
})

console = Console(theme=_theme, highlight=False)


def print_success(msg: str) -> None:
    """Print a green success message."""
    console.print(f"[success][OK][/success] {msg}")


def print_error(msg: str) -> None:
    """Print a red error message."""
    console.print(f"[error][X][/error] {msg}")


def print_info(msg: str) -> None:
    """Print a dim info message."""
    console.print(f"[info]{msg}[/info]")


def print_warning(msg: str) -> None:
    """Print a yellow warning message."""
    console.print(f"[warning]! {msg}[/warning]")
