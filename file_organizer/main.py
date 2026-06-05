"""CLI entry point for File Organizer.

Core commands:
    init            First-time setup
    add <path>      Add file(s) to the vault
    search <q>      Full-text search
    list            Show category tree
    delete <q>      Delete a file (with confirmation)

Skill commands (AI-powered workflows):
    journal         Weekly journal / diary assistant
    review          Final exam review plan generator
    summarize       Subject / category summary generator
    inventory       File manifest / inventory exporter
"""

import argparse
import sys
from pathlib import Path

from file_organizer.config import Config
from file_organizer.display import console, print_error, print_success, print_info


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _require_init(config: Config) -> None:
    """Exit with a helpful message if the user hasn't run init yet."""
    if not config.is_initialized:
        print_error("Not initialized yet. Run 'file-organizer init' first.")
        sys.exit(1)


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

def cmd_init(config: Config, args: argparse.Namespace) -> None:
    """First-time setup wizard."""
    if config.is_initialized:
        print_info(f"Already initialized. Vault: {config.vault_path}")
        if not args.force:
            return
        print_info("Re-initializing...")

    console.print("[bold cyan]=== File Organizer - First-time Setup ===[/bold cyan]\n")

    # API key
    console.print(
        "Get your DeepSeek API key at: "
        "[underline]https://platform.deepseek.com/api_keys[/underline]\n"
    )
    api_key = console.input("[bold]Enter your DeepSeek API key:[/bold] ").strip()
    if not api_key:
        print_error("API key cannot be empty.")
        sys.exit(1)

    # Vault path
    default_vault = str(config.vault_path)
    vault_input = console.input(
        f"[bold]Vault folder path[/bold] [dim](default: {default_vault})[/dim]: "
    ).strip()
    vault_path = vault_input if vault_input else default_vault

    # Initialize
    config.initialize(vault_path=vault_path, api_key=api_key)
    print_success(f"Setup complete! Vault created at: {config.vault_path}")
    console.print("\n[bold]Next step:[/bold] Run [cyan]file-organizer add <file>[/cyan] to start organizing!")


def cmd_add(config: Config, args: argparse.Namespace) -> None:
    """Add files to the vault -- extract, categorize, move, index."""
    _require_init(config)

    target = Path(args.path).resolve()
    if not target.exists():
        print_error(f"File not found: {target}")
        sys.exit(1)

    # Collect all files to process
    files = _collect_files(target)

    if not files:
        print_info("No supported files found.")
        return

    console.print(f"\n[bold]Found [cyan]{len(files)}[/cyan] file(s) to organize.[/bold]\n")

    # Late imports so CLI stays fast for simple commands
    from file_organizer.file_reader import extract_text
    from file_organizer.agent import FileOrganizerAgent
    from file_organizer.organizer import Organizer
    from file_organizer.indexer import Indexer

    agent = FileOrganizerAgent(config)
    organizer = Organizer(config)
    indexer = Indexer(config)

    organized_count = 0
    categories_used: set = set()

    for file_path in files:
        console.print(f"  [dim]Processing:[/dim] {file_path.name}")

        # 1. Extract text
        text = extract_text(file_path)
        if text is None:
            console.print(f"    [yellow]!  Could not extract text, skipping.[/yellow]")
            continue
        # Truncate to avoid blowing up the API call
        text_preview = text[:4000]

        # 2. Ask AI to categorize
        try:
            category_path, keywords = agent.categorize(file_path.name, text_preview)
        except Exception as e:
            console.print(f"    [red][X] AI error: {e}[/red]")
            continue

        if not category_path:
            console.print(f"    [yellow]!  Could not determine category, skipping.[/yellow]")
            continue

        # 3. Move file
        try:
            dest = organizer.move_file(file_path, category_path)
            console.print(f"    [green]->[/green] {_relative_display(dest)}")
        except Exception as e:
            console.print(f"    [red][X] Move error: {e}[/red]")
            continue

        # 4. Index
        try:
            indexer.add_file(
                file_path=str(dest),
                original_name=file_path.name,
                category=category_path,
                content_text=text[:10000],  # store up to 10k chars for search
                keywords=keywords,
            )
        except Exception as e:
            console.print(f"    [yellow]!  Index error (file moved anyway): {e}[/yellow]")

        organized_count += 1
        categories_used.add(category_path)

    # Summary
    console.print(
        f"\n[bold green][OK] Organized {organized_count} file(s) "
        f"into {len(categories_used)} categor{'ies' if len(categories_used) != 1 else 'y'}.[/bold green]"
    )


def cmd_search(config: Config, args: argparse.Namespace) -> None:
    """Full-text search across indexed files."""
    _require_init(config)

    from file_organizer.indexer import Indexer

    indexer = Indexer(config)
    results = indexer.search(args.query)

    if not results:
        print_info(f"No results found for: {args.query}")
        return

    console.print(f"\n[bold]Found [cyan]{len(results)}[/cyan] result(s) for '[yellow]{args.query}[/yellow]':[/bold]\n")

    for i, r in enumerate(results, 1):
        console.print(f"  [bold cyan]{i}.[/bold cyan] [bold]{r['original_name']}[/bold]")
        console.print(f"     Category: [green]{r['category']}[/green]")
        console.print(f"     Path: [dim]{r['file_path']}[/dim]")
        if r.get("snippet"):
            console.print(f"     [dim]-> {r['snippet']}[/dim]")
        console.print()


def cmd_list(config: Config, args: argparse.Namespace) -> None:
    """Display the full category tree of organized files."""
    _require_init(config)

    from file_organizer.indexer import Indexer

    indexer = Indexer(config)
    tree_data = indexer.list_by_category()

    if not tree_data:
        print_info("No files organized yet. Run 'file-organizer add <file>' to start.")
        return

    from rich.tree import Tree

    vault_name = config.vault_path.name
    root = Tree(f"[bold cyan]{vault_name}[/bold cyan]")

    def build_tree(parent: Tree, data: dict) -> None:
        for name, children in sorted(data.items()):
            if name == "__files__":
                for fname in sorted(children):
                    parent.add(f"[green]{fname}[/green]")
            else:
                branch = parent.add(f"[bold blue]{name}/[/bold blue]")
                build_tree(branch, children)

    build_tree(root, tree_data)
    console.print()
    console.print(root)
    console.print()


def cmd_delete(config: Config, args: argparse.Namespace) -> None:
    """Delete a file from the vault with user confirmation."""
    _require_init(config)

    from file_organizer.indexer import Indexer
    from file_organizer.organizer import Organizer

    indexer = Indexer(config)
    organizer = Organizer(config)

    # Search for matching files
    results = indexer.search(args.query)

    if not results:
        print_info(f"No files matching: {args.query}")
        return

    # Show matches
    console.print(f"\n[bold]Found [cyan]{len(results)}[/cyan] matching file(s):[/bold]\n")
    for i, r in enumerate(results, 1):
        console.print(f"  [bold cyan]{i}.[/bold cyan] [bold]{r['original_name']}[/bold]")
        console.print(f"     Category: [green]{r['category']}[/green]")
        console.print(f"     Path: [dim]{r['file_path']}[/dim]")

    # If only one match, confirm; if many, ask which one
    if len(results) == 1:
        target = results[0]
    else:
        console.print()
        choice = console.input(f"[bold]Which file to delete? (1-{len(results)}, or Enter to cancel):[/bold] ").strip()
        if not choice or not choice.isdigit():
            print_info("Cancelled.")
            return
        idx = int(choice) - 1
        if idx < 0 or idx >= len(results):
            print_error("Invalid selection.")
            return
        target = results[idx]

    # Confirm
    console.print()
    confirm = console.input(
        f"[bold red]Delete[/bold red] '[yellow]{target['original_name']}[/yellow]' "
        f"from [green]{target['category']}[/green]? [dim][y/N][/dim]: "
    ).strip().lower()

    if confirm not in ("y", "yes"):
        print_info("Cancelled.")
        return

    # Delete
    try:
        organizer.delete_file(Path(target["file_path"]))
        indexer.remove_file(target["file_path"])
        print_success(f"Deleted: {target['original_name']}")
    except Exception as e:
        print_error(f"Delete failed: {e}")


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def _collect_files(path: Path) -> list[Path]:
    """Collect all supported files from a path (file or directory)."""
    SUPPORTED = {
        ".pdf", ".docx", ".doc", ".pptx", ".ppt",
        ".xlsx", ".xls", ".csv",
        ".zip", ".tar", ".gz", ".rar", ".7z",
        ".txt", ".md", ".py", ".json", ".yaml", ".yml",
        ".png", ".jpg", ".jpeg", ".bmp", ".tiff",
        ".html", ".htm", ".xml",
    }

    if path.is_file():
        return [path] if path.suffix.lower() in SUPPORTED else []

    files: list[Path] = []
    for f in path.rglob("*"):
        if f.is_file() and f.suffix.lower() in SUPPORTED:
            # Skip files inside the vault itself
            files.append(f)
    return files


def _relative_display(p: Path) -> str:
    """Show path relative to home if possible, for cleaner output."""
    try:
        return str(p.relative_to(Path.home()))
    except ValueError:
        return str(p)


# ---------------------------------------------------------------------------
# CLI definition
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="file-organizer",
        description="AI-powered file organizer -- intelligently categorize and search your files.",
    )
    sub = parser.add_subparsers(dest="command", help="Available commands")

    # ---- Core commands ----

    # init
    p_init = sub.add_parser("init", help="First-time setup: configure API key and vault folder")
    p_init.add_argument("--force", action="store_true", help="Re-initialize even if already set up")

    # add
    p_add = sub.add_parser("add", help="Add a file or directory to the vault")
    p_add.add_argument("path", help="Path to a file or directory")

    # search
    p_search = sub.add_parser("search", help="Full-text search across organized files")
    p_search.add_argument("query", help="Search terms")

    # list
    sub.add_parser("list", help="Show all organized files as a category tree")

    # delete
    p_delete = sub.add_parser("delete", help="Delete a file from the vault (with confirmation)")
    p_delete.add_argument("query", help="File name or content to search for")

    # ---- Skill commands ----

    # journal
    p_journal = sub.add_parser("journal", help="Weekly journal / diary assistant")
    jsub = p_journal.add_subparsers(dest="journal_action", help="Journal actions")
    p_jw = jsub.add_parser("write", help="Write a new journal entry (AI-assisted)")
    p_jw.add_argument("--week", "-w", help="Week specifier (e.g. 'this', 'last', 'W23', '2026-W23')")
    jsub.add_parser("list", help="List all journal entries")
    p_jr = jsub.add_parser("read", help="Read a journal entry")
    p_jr.add_argument("week", nargs="?", help="Week specifier (default: current week)")

    # review
    p_review = sub.add_parser("review", help="Generate an exam review plan for a subject")
    p_review.add_argument("category", help="Subject/category to review (e.g. '学习资料/数学')")
    p_review.add_argument("--questions", "-q", type=int, default=5, help="Number of practice questions (default: 5)")
    p_review.add_argument("--output", "-o", help="Output file path (default: print to terminal)")

    # summarize
    p_summarize = sub.add_parser("summarize", help="Generate a comprehensive subject summary")
    p_summarize.add_argument("category", help="Category to summarize (e.g. '工作/项目')")
    p_summarize.add_argument("--depth", "-d", choices=["brief", "normal", "deep"], default="normal",
                             help="Summary depth (default: normal)")
    p_summarize.add_argument("--output", "-o", help="Output file path (default: print to terminal)")

    # inventory
    p_inventory = sub.add_parser("inventory", help="Export a file manifest / inventory")
    p_inventory.add_argument("--format", "-f", choices=["md", "csv", "json"], default="md",
                             help="Output format (default: md)")
    p_inventory.add_argument("--category", "-c", help="Filter by category")
    p_inventory.add_argument("--output", "-o", help="Output file path (default: print to terminal)")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    config = Config()

    # ---- Core command handlers ----
    if args.command == "init":
        cmd_init(config, args)
    elif args.command == "add":
        cmd_add(config, args)
    elif args.command == "search":
        cmd_search(config, args)
    elif args.command == "list":
        cmd_list(config, args)
    elif args.command == "delete":
        cmd_delete(config, args)

    # ---- Skill command handlers ----
    elif args.command == "journal":
        _require_init(config)
        from file_organizer.skills.journal import (
            cmd_journal_write,
            cmd_journal_list,
            cmd_journal_read,
        )
        action = getattr(args, "journal_action", None)
        if action == "write":
            cmd_journal_write(config, args)
        elif action == "list":
            cmd_journal_list(config, args)
        elif action == "read":
            cmd_journal_read(config, args)
        else:
            # Show journal help
            p_journal = parser._subparsers._group_actions[0].choices.get("journal")
            if p_journal:
                p_journal.print_help()
            else:
                print_info("Usage: file-organizer journal {write|list|read}")

    elif args.command == "review":
        _require_init(config)
        from file_organizer.skills.review import cmd_review
        cmd_review(config, args)

    elif args.command == "summarize":
        _require_init(config)
        from file_organizer.skills.summarize import cmd_summarize
        cmd_summarize(config, args)

    elif args.command == "inventory":
        _require_init(config)
        from file_organizer.skills.inventory import cmd_inventory
        cmd_inventory(config, args)

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
