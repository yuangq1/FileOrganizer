"""Final Exam Review skill.

Command:
    review <category> [--output FILE] [--questions N]

Analyzes all files in a subject category and generates:
1. Topic map — key concepts and their relationships
2. Study priority — which topics to focus on based on file emphasis
3. Practice questions — AI-generated review questions
4. Review schedule — suggested study timeline
"""

from pathlib import Path

from file_organizer.config import Config
from file_organizer.display import console, print_error, print_success, print_info


# ---------------------------------------------------------------------------
# AI prompt
# ---------------------------------------------------------------------------

REVIEW_SYSTEM_PROMPT = """You are an expert study coach and exam preparation assistant.
Your job is to analyze a student's course materials and create a comprehensive exam review guide.

The review guide MUST include these sections (in Markdown):

## 1. 知识点图谱 (Knowledge Map)
- List all key topics/concepts found in the materials
- Show relationships between topics (which builds on which)
- Mark topics by importance: ⭐⭐⭐ (critical), ⭐⭐ (important), ⭐ (supplementary)

## 2. 重点复习内容 (Key Review Content)
For each major topic:
- Core concepts and formulas
- Common pitfalls / mistakes to avoid
- Connections to other topics

## 3. 练习题 (Practice Questions)
Generate N practice questions with answers. Mix of:
- Concept-check questions
- Application problems
- Past-exam-style questions

## 4. 复习计划建议 (Suggested Study Plan)
A day-by-day review schedule for 3-7 days before the exam, allocating time based on topic weight.

## 5. 薄弱环节提醒 (Weakness Alerts)
Based on what's NOT covered in the materials (knowledge gaps), suggest what to supplement.

Guidelines:
- Write in Chinese if the materials are in Chinese, English otherwise.
- Be specific — reference actual file names and content.
- Use Markdown with clear headings, tables where appropriate.
- Be encouraging but rigorous."""


# ---------------------------------------------------------------------------
# Command handler
# ---------------------------------------------------------------------------

def cmd_review(config: Config, args) -> None:
    """Generate an exam review guide for a category."""
    from file_organizer.agent import FileOrganizerAgent
    from file_organizer.indexer import Indexer
    from file_organizer.file_reader import extract_text

    category = args.category.strip()
    num_questions = getattr(args, "questions", 5)
    output_file = getattr(args, "output", None)

    # Find files in this category
    indexer = Indexer(config)
    all_results = indexer.search(category)

    # Filter results that actually match the category path
    matching_files = [
        r for r in all_results
        if category.lower() in r["category"].lower()
    ]

    if not matching_files:
        # Try partial match via list_by_category
        tree = indexer.list_by_category()
        matching_files = _find_in_tree(tree, category)
        if not matching_files:
            print_error(
                f"No files found in category '{category}'.\n"
                f"  Run 'file-organizer list' to see available categories."
            )
            return

    console.print(
        f"\n[bold]Generating review guide for [cyan]{category}[/cyan] "
        f"({len(matching_files)} files)...[/bold]\n"
    )

    # Collect file contents (up to a limit)
    agent = FileOrganizerAgent(config)
    file_texts: list[str] = []
    total_chars = 0
    max_total = 15000  # Keep total context reasonable

    for f in matching_files:
        fpath = Path(f["file_path"])
        if not fpath.exists():
            continue

        console.print(f"  [dim]Reading:[/dim] {fpath.name}")
        text = extract_text(fpath, max_chars=3000)
        if text:
            entry = f"### File: {fpath.name}\nCategory: {f['category']}\n\n{text}"
            file_texts.append(entry)
            total_chars += len(entry)
            if total_chars >= max_total:
                console.print("  [dim](Content truncated for API limits)[/dim]")
                break

    if not file_texts:
        print_error("Could not extract text from any files in this category.")
        return

    combined = "\n\n---\n\n".join(file_texts)

    # Build prompt
    prompt = (
        f"Please create a comprehensive exam review guide for the category: **{category}**.\n\n"
        f"Number of practice questions to generate: {num_questions}.\n\n"
        f"Here are the student's study materials:\n\n{combined}"
    )

    # Generate review (stream for real-time display)
    console.print("\n[bold cyan]═══ Review Guide ═══[/bold cyan]\n")

    full_text: list[str] = []
    try:
        for chunk in agent.chat_stream(
            system_prompt=REVIEW_SYSTEM_PROMPT,
            user_message=prompt,
            temperature=0.5,
            max_tokens=4096,
        ):
            console.print(chunk, end="")
            full_text.append(chunk)
    except Exception as e:
        print_error(f"\nReview generation failed: {e}")
        return

    console.print("\n")

    # Save to file if requested
    final_text = "".join(full_text)
    if output_file:
        out_path = Path(output_file).expanduser().resolve()
        out_path.write_text(final_text, encoding="utf-8")
        print_success(f"Review saved to: {out_path}")
    else:
        # Offer to save
        choice = console.input(
            "[bold]Save this review to a file? [y/N]: [/bold]"
        ).strip().lower()
        if choice in ("y", "yes"):
            safe_cat = category.replace("/", "_").replace(" ", "_")
            default_name = f"REVIEW_{safe_cat}.md"
            user_path = console.input(
                f"[dim]File path (default: {default_name}): [/dim]"
            ).strip()
            out_path = Path(user_path if user_path else default_name)
            out_path.write_text(final_text, encoding="utf-8")
            print_success(f"Saved: {out_path}")


def _find_in_tree(tree: dict, query: str) -> list[dict]:
    """Walk the category tree and find files matching the query."""
    results: list[dict] = []

    def walk(node: dict, current_path: str = ""):
        for key, val in node.items():
            if key == "__files__":
                for fname in val:
                    if query.lower() in current_path.lower() or query.lower() in fname.lower():
                        results.append({
                            "file_path": str(Path(current_path) / fname),
                            "original_name": fname,
                            "category": current_path,
                            "keywords": [],
                            "snippet": "",
                        })
            else:
                new_path = f"{current_path}/{key}" if current_path else key
                walk(val, new_path)

    walk(tree)
    return results
