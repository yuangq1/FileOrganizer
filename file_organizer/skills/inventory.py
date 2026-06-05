"""File Inventory / Manifest skill.

Command:
    inventory [--format md|csv|json] [--category CAT] [--output FILE]

Generates a detailed manifest of all organized files with metadata.
Supports filtering by category and exporting in multiple formats.
"""

import csv
import io
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from file_organizer.config import Config
from file_organizer.display import console, print_error, print_success, print_info


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_file_size(path_str: str) -> str:
    """Return human-readable file size."""
    try:
        size = os.path.getsize(path_str)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"
    except OSError:
        return "N/A"


def _get_file_date(path_str: str) -> str:
    """Return last-modified date string."""
    try:
        ts = os.path.getmtime(path_str)
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return "N/A"


def _collect_inventory(config: Config, category_filter: Optional[str] = None) -> list[dict]:
    """Collect all files from the index, optionally filtered by category."""
    from file_organizer.indexer import Indexer

    indexer = Indexer(config)

    if category_filter:
        # Use search to find files in category
        results = indexer.search(category_filter)
        results = [r for r in results if category_filter.lower() in r["category"].lower()]
    else:
        # Get all files by searching for common terms
        # This is a bit hacky — we search for a wildcard-like query
        # Better approach: get all categories and walk the tree
        tree = indexer.list_by_category()
        results = _flatten_tree(tree)

    # Enrich with file system info
    enriched: list[dict] = []
    for r in results:
        fpath = r["file_path"]
        enriched.append({
            "name": r["original_name"],
            "category": r["category"],
            "path": fpath,
            "size": _get_file_size(fpath),
            "modified": _get_file_date(fpath),
            "keywords": r.get("keywords", []),
            "added": r.get("added_date", "N/A"),
        })

    # Sort by category then name
    enriched.sort(key=lambda x: (x["category"], x["name"]))
    return enriched


def _flatten_tree(tree: dict, prefix: str = "") -> list[dict]:
    """Flatten category tree into a list of file records."""
    results: list[dict] = []
    for key, val in tree.items():
        if key == "__files__":
            for fname in val:
                results.append({
                    "original_name": fname,
                    "category": prefix.strip("/"),
                    "file_path": str(Path(prefix) / fname),
                    "keywords": [],
                    "added_date": "N/A",
                })
        else:
            new_prefix = f"{prefix}/{key}" if prefix else key
            results.extend(_flatten_tree(val, new_prefix))
    return results


# ---------------------------------------------------------------------------
# Export formatters
# ---------------------------------------------------------------------------

def _format_markdown(data: list[dict]) -> str:
    """Format inventory as a Markdown table."""
    lines = [
        "# File Inventory",
        "",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"Total files: {len(data)}  ",
        "",
        "| # | Name | Category | Size | Modified | Keywords |",
        "|---|------|----------|------|----------|----------|",
    ]

    for i, item in enumerate(data, 1):
        name = item["name"]
        cat = item["category"]
        size = item["size"]
        mod = item["modified"]
        kw = ", ".join(item["keywords"][:3]) if item["keywords"] else "-"
        lines.append(f"| {i} | {name} | {cat} | {size} | {mod} | {kw} |")

    lines.append("")
    lines.append("---")
    lines.append(f"*File Organizer inventory — {len(data)} files*")

    return "\n".join(lines)


def _format_csv(data: list[dict]) -> str:
    """Format inventory as CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Name", "Category", "Path", "Size", "Modified", "Added", "Keywords"])
    for item in data:
        writer.writerow([
            item["name"],
            item["category"],
            item["path"],
            item["size"],
            item["modified"],
            item["added"],
            ", ".join(item["keywords"]),
        ])
    return buf.getvalue()


def _format_json(data: list[dict]) -> str:
    """Format inventory as JSON."""
    return json.dumps({
        "generated": datetime.now().isoformat(),
        "total_files": len(data),
        "files": data,
    }, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# Command handler
# ---------------------------------------------------------------------------

def cmd_inventory(config: Config, args) -> None:
    """Generate and display/export the file inventory."""
    fmt = getattr(args, "format", "md").lower()
    category_filter = getattr(args, "category", None)
    output_file = getattr(args, "output", None)

    console.print("\n[dim]Collecting file inventory...[/dim]")

    data = _collect_inventory(config, category_filter)

    if not data:
        print_info("No files found.")
        if category_filter:
            console.print(f"  Category filter: {category_filter}")
        console.print("  Run 'file-organizer add <file>' to organize files first.")
        return

    # Count stats
    categories = set(item["category"] for item in data)

    console.print(
        f"\n[bold]File Inventory: [cyan]{len(data)}[/cyan] files "
        f"in [green]{len(categories)}[/green] categories[/bold]"
    )
    if category_filter:
        console.print(f"[dim]Filtered by: {category_filter}[/dim]")

    # Format
    if fmt == "md":
        output = _format_markdown(data)
    elif fmt == "csv":
        output = _format_csv(data)
    elif fmt == "json":
        output = _format_json(data)
    else:
        print_error(f"Unknown format: {fmt}. Use md, csv, or json.")
        return

    # Output
    if output_file:
        out_path = Path(output_file).expanduser().resolve()
        out_path.write_text(output, encoding="utf-8")
        print_success(f"Inventory exported to: {out_path}")
    else:
        console.print()
        console.print(output)

        # Offer to save
        choice = console.input(
            "\n[bold]Export to file? [y/N]: [/bold]"
        ).strip().lower()
        if choice in ("y", "yes"):
            ext_map = {"md": "md", "csv": "csv", "json": "json"}
            ext = ext_map.get(fmt, "md")
            default_name = f"inventory_{datetime.now().strftime('%Y%m%d')}.{ext}"
            user_path = console.input(
                f"[dim]File path (default: {default_name}): [/dim]"
            ).strip()
            out_path = Path(user_path if user_path else default_name)
            out_path.write_text(output, encoding="utf-8")
            print_success(f"Saved: {out_path}")
