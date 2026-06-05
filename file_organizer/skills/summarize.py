"""Subject / Category Summary skill.

Command:
    summarize <category> [--output FILE] [--depth brief|normal|deep]

Reads all indexed files in a category and generates a comprehensive
AI-powered summary document.
"""

from pathlib import Path

from file_organizer.config import Config
from file_organizer.display import console, print_error, print_success, print_info


# ---------------------------------------------------------------------------
# AI prompt
# ---------------------------------------------------------------------------

SUMMARY_SYSTEM_PROMPT = """You are an expert knowledge synthesizer. Your job is to read through
a collection of study/work materials and produce a clear, well-structured summary.

The summary MUST include these sections (in Markdown):

## 1. 主题概述 (Topic Overview)
A 3-5 sentence high-level summary of what this collection covers.

## 2. 核心知识点 (Core Knowledge Points)
For each major file/topic:
- **Key takeaways** (bullet points)
- **Important definitions, formulas, or data**
- **How it connects to the bigger picture**

## 3. 文件清单 (File Index)
A table of all files with:
| File Name | Type | Key Content | Importance |

## 4. 知识关联 (Knowledge Connections)
How different files/topics relate to each other. Identify:
- Sequential relationships (A builds on B)
- Complementary relationships (A and B cover different aspects of same topic)

## 5. 推荐阅读顺序 (Recommended Reading Order)
If someone new to this topic wants to learn from these files, in what order should they read them?

## 6. 待补充内容 (Knowledge Gaps)
What important subtopics are missing from this collection?

Guidelines:
- Write in the same language as the source materials.
- Be concise but thorough. Aim for a summary that captures 80% of the value in 20% of the space.
- Use Markdown tables, lists, and emphasis for clarity.
- Reference specific file names when discussing content."""


# Depth presets
DEPTH_CONFIG = {
    "brief":   {"max_chars_per_file": 1500, "max_total": 8000,  "max_tokens": 2048},
    "normal":  {"max_chars_per_file": 3000, "max_total": 15000, "max_tokens": 4096},
    "deep":    {"max_chars_per_file": 5000, "max_total": 25000, "max_tokens": 8192},
}


# ---------------------------------------------------------------------------
# Command handler
# ---------------------------------------------------------------------------

def cmd_summarize(config: Config, args) -> None:
    """Generate a comprehensive summary for a category."""
    from file_organizer.agent import FileOrganizerAgent
    from file_organizer.indexer import Indexer
    from file_organizer.file_reader import extract_text

    category = args.category.strip()
    depth = getattr(args, "depth", "normal")
    output_file = getattr(args, "output", None)

    dc = DEPTH_CONFIG.get(depth, DEPTH_CONFIG["normal"])

    # Find matching files
    indexer = Indexer(config)
    all_results = indexer.search(category)

    matching_files = [
        r for r in all_results
        if category.lower() in r["category"].lower()
    ]

    if not matching_files:
        # Try tree-based fallback
        tree = indexer.list_by_category()
        matching_files = _find_in_tree(tree, category)
        if not matching_files:
            print_error(
                f"No files found in category '{category}'.\n"
                f"  Run 'file-organizer list' to see available categories."
            )
            return

    console.print(
        f"\n[bold]Summarizing [cyan]{category}[/cyan] "
        f"([yellow]{len(matching_files)}[/yellow] files, depth: [yellow]{depth}[/yellow])...[/bold]\n"
    )

    # Collect file contents
    agent = FileOrganizerAgent(config)
    file_texts: list[str] = []
    total_chars = 0

    for f in matching_files:
        fpath = Path(f["file_path"])
        if not fpath.exists():
            continue

        console.print(f"  [dim]Reading:[/dim] {fpath.name}")
        text = extract_text(fpath, max_chars=dc["max_chars_per_file"])
        if text:
            entry = (
                f"### File: {fpath.name}\n"
                f"Category: {f['category']}\n"
                f"Keywords: {', '.join(f.get('keywords', []))}\n\n"
                f"{text}"
            )
            file_texts.append(entry)
            total_chars += len(entry)
            if total_chars >= dc["max_total"]:
                remaining = len(matching_files) - len(file_texts)
                if remaining > 0:
                    console.print(f"  [dim]({remaining} file(s) truncated for API limits)[/dim]")
                break

    if not file_texts:
        print_error("Could not extract text from any files.")
        return

    combined = "\n\n---\n\n".join(file_texts)

    prompt = (
        f"Please create a comprehensive summary for the category: **{category}**.\n\n"
        f"Depth level: {depth}.\n\n"
        f"Here are the files and their contents:\n\n{combined}"
    )

    # Generate summary with streaming
    console.print(f"\n[bold cyan]═══ Summary: {category} ═══[/bold cyan]\n")

    full_text: list[str] = []
    try:
        for chunk in agent.chat_stream(
            system_prompt=SUMMARY_SYSTEM_PROMPT,
            user_message=prompt,
            temperature=0.4,
            max_tokens=dc["max_tokens"],
        ):
            console.print(chunk, end="")
            full_text.append(chunk)
    except Exception as e:
        print_error(f"\nSummary generation failed: {e}")
        return

    console.print("\n")

    # Offer to save
    final_text = "".join(full_text)
    if output_file:
        out_path = Path(output_file).expanduser().resolve()
        out_path.write_text(final_text, encoding="utf-8")
        print_success(f"Summary saved to: {out_path}")
    else:
        choice = console.input(
            "[bold]Save this summary to a file? [y/N]: [/bold]"
        ).strip().lower()
        if choice in ("y", "yes"):
            safe_cat = category.replace("/", "_").replace(" ", "_")
            default_name = f"SUMMARY_{safe_cat}.md"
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
