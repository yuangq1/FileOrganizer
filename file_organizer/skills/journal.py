"""Weekly Journal / Diary skill.

Commands:
    journal write [--week W]   Write a journal entry (AI-assisted)
    journal list               List all journal entries
    journal read <week>        Read a specific entry
    journal summary            AI-generated summary of recent journals

Journals are stored as Markdown files in {vault}/.journals/YYYY-Www.md
"""

import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from file_organizer.config import Config
from file_organizer.display import console, print_error, print_success, print_info


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _journals_dir(config: Config) -> Path:
    d = config.vault_path / ".journals"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _current_week_id() -> str:
    """Return 'YYYY-Www' for the current ISO week."""
    today = datetime.now()
    iso = today.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def _list_weeks(config: Config) -> list[str]:
    """Return sorted list of existing week IDs."""
    jd = _journals_dir(config)
    weeks = []
    for f in sorted(jd.glob("*.md")):
        m = re.match(r"(\d{4}-W\d{2})\.md$", f.name)
        if m:
            weeks.append(m.group(1))
    return weeks


def _resolve_week(config: Config, week_spec: Optional[str]) -> str:
    """Resolve a week specifier to a canonical 'YYYY-Www' ID."""
    if week_spec is None:
        return _current_week_id()

    # Allow shorthand: "this", "last", "W23", "2026-W23"
    spec = week_spec.strip().lower()
    if spec == "this":
        return _current_week_id()
    if spec == "last":
        today = datetime.now()
        last_week = today - timedelta(days=7)
        iso = last_week.isocalendar()
        return f"{iso[0]}-W{iso[1]:02d}"

    if re.match(r"^\d{4}-w\d{2}$", spec):
        return spec.upper()

    # Try "W23" → current year
    m = re.match(r"^w(\d{2})$", spec)
    if m:
        return f"{datetime.now().year}-W{m.group(1)}"

    return spec


def _journal_path(config: Config, week_id: str) -> Path:
    return _journals_dir(config) / f"{week_id}.md"


# ---------------------------------------------------------------------------
# AI prompts for journal
# ---------------------------------------------------------------------------

JOURNAL_SYSTEM_PROMPT = """You are a thoughtful journal-writing assistant for a university student or professional.
Your job is to help the user write a structured weekly journal entry in Markdown format.

The journal should include these sections:
1. **本周概览** (Week Overview) — 2-3 sentences summarizing the week
2. **学习/工作进展** (Study/Work Progress) — key tasks completed, new knowledge gained
3. **收获与反思** (Insights & Reflection) — what went well, what could improve
4. **下周计划** (Next Week Plan) — 3-5 actionable goals
5. **心情记录** (Mood) — a short note on how the week felt

Guidelines:
- Write in Chinese if the user writes in Chinese, otherwise in English.
- Be specific and concrete — reference actual files, courses, or projects the user mentions.
- Keep it personal and reflective, not like a work report.
- Use Markdown formatting (headings, bullet lists, bold/italic)."""

JOURNAL_REFLECTION_PROMPT = """You are a journal reflection assistant. Read through the user's recent journal entries and provide:

1. **Overall patterns** — recurring themes, habits, challenges
2. **Growth highlights** — areas where the user has improved
3. **Suggestions** — 2-3 actionable suggestions for the coming weeks

Write in a warm, encouraging tone. Use Markdown."""


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

def cmd_journal_write(config: Config, args) -> None:
    """Write a new journal entry with AI assistance."""
    from file_organizer.agent import FileOrganizerAgent
    from file_organizer.indexer import Indexer

    agent = FileOrganizerAgent(config)
    indexer = Indexer(config)
    week_id = _resolve_week(config, getattr(args, "week", None))
    jp = _journal_path(config, week_id)

    # Gather context for the AI
    # 1. Recently added files this week
    stats = indexer.get_stats()
    context_parts = [f"Week: {week_id}", f"Total files in vault: {stats.get('total_files', 0)}"]

    # 2. Check for existing journal entry (for editing)
    existing = ""
    if jp.exists():
        existing = jp.read_text(encoding="utf-8")
        context_parts.append(f"\nExisting journal entry (you are editing this):\n```\n{existing[:2000]}\n```")

    context = "\n".join(context_parts)

    console.print(f"\n[bold cyan]Journal Entry - {week_id}[/bold cyan]")
    if existing:
        console.print("[dim](Editing existing entry)[/dim]")
    console.print()

    # Get user input about their week
    console.print("[bold]Tell me about your week:[/bold]")
    console.print("[dim](What did you work on? Any achievements? Challenges? How do you feel?)[/dim]")
    console.print("[dim](Type your thoughts below. Enter a blank line to finish, or Ctrl+C to cancel.)[/dim]\n")

    user_lines: list[str] = []
    try:
        while True:
            line = console.input("  ")
            if line.strip() == "":
                if user_lines:  # non-empty input
                    break
            else:
                user_lines.append(line)
    except (KeyboardInterrupt, EOFError):
        print_info("\nCancelled.")
        return

    user_input = "\n".join(user_lines)
    if not user_input.strip():
        print_info("No input provided. Cancelled.")
        return

    # Build prompt
    prompt = f"{context}\n\nUser's description of their week:\n{user_input}"
    if existing:
        prompt += f"\n\nPlease update the existing journal entry above with the new information."

    # Generate journal entry
    console.print("\n[dim]Generating journal entry...[/dim]\n")

    try:
        journal_text = agent.chat(
            system_prompt=JOURNAL_SYSTEM_PROMPT,
            user_message=prompt,
            temperature=0.7,
            max_tokens=2048,
        )
    except Exception as e:
        print_error(f"AI generation failed: {e}")
        return

    # Show preview
    console.print("[bold]Preview:[/bold]")
    console.print("─" * 50)
    console.print(journal_text)
    console.print("─" * 50)

    # Confirm save
    choice = console.input("\n[bold]Save this journal entry? [Y/n]:[/bold] ").strip().lower()
    if choice and choice not in ("y", "yes"):
        print_info("Discarded.")
        return

    # Save
    jp.write_text(journal_text, encoding="utf-8")
    print_success(f"Journal saved: {jp}")


def cmd_journal_list(config: Config, args) -> None:
    """List all journal entries."""
    weeks = _list_weeks(config)

    if not weeks:
        print_info("No journal entries yet. Start with 'file-organizer journal write'.")
        return

    console.print(f"\n[bold]Journal Entries ([cyan]{len(weeks)}[/cyan]):[/bold]\n")

    for w in weeks:
        jp = _journal_path(config, w)
        # Read first heading or first line for preview
        try:
            content = jp.read_text(encoding="utf-8")
            first_line = ""
            for line in content.split("\n"):
                stripped = line.strip()
                if stripped and not stripped.startswith("#"):
                    first_line = stripped[:80]
                    break
                elif stripped.startswith("# "):
                    first_line = stripped[2:80]
                    break
            preview = first_line if first_line else "(empty)"
        except Exception:
            preview = "(cannot read)"

        console.print(f"  [bold cyan]{w}[/bold cyan]  [dim]{preview}[/dim]")


def cmd_journal_read(config: Config, args) -> None:
    """Read a specific journal entry."""
    week_id = _resolve_week(config, args.week)
    jp = _journal_path(config, week_id)

    if not jp.exists():
        # Try to list available weeks
        weeks = _list_weeks(config)
        print_error(f"No journal entry for {week_id}.")
        if weeks:
            console.print(f"  Available: {', '.join(weeks)}")
        return

    content = jp.read_text(encoding="utf-8")
    console.print(f"\n[bold cyan]═══ Journal: {week_id} ═══[/bold cyan]\n")
    console.print(content)

    # Offer to generate reflection if there are enough entries
    weeks = _list_weeks(config)
    if len(weeks) >= 2:
        choice = console.input(
            "\n[dim]Generate AI reflection on your recent journals? [y/N]: [/dim]"
        ).strip().lower()
        if choice in ("y", "yes"):
            _generate_reflection(config)


def _generate_reflection(config: Config) -> None:
    """Generate an AI reflection on recent journal entries."""
    from file_organizer.agent import FileOrganizerAgent

    agent = FileOrganizerAgent(config)
    weeks = _list_weeks(config)

    # Collect last 4 journal entries
    recent = weeks[-4:]
    journal_texts: list[str] = []
    for w in recent:
        jp = _journal_path(config, w)
        if jp.exists():
            journal_texts.append(f"### {w}\n{jp.read_text(encoding='utf-8')}")

    if not journal_texts:
        print_info("No journal content to reflect on.")
        return

    combined = "\n\n---\n\n".join(journal_texts)

    console.print("\n[dim]Generating reflection...[/dim]\n")

    try:
        reflection = agent.chat(
            system_prompt=JOURNAL_REFLECTION_PROMPT,
            user_message=f"Here are the user's recent journal entries:\n\n{combined}",
            temperature=0.6,
            max_tokens=2048,
        )
    except Exception as e:
        print_error(f"Reflection generation failed: {e}")
        return

    console.print("[bold]Reflection:[/bold]")
    console.print("─" * 50)
    console.print(reflection)
    console.print("─" * 50)
