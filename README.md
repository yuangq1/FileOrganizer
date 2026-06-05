# 📂 File Organizer

**AI-powered file organization for students and professionals.**

File Organizer is a command-line tool that uses DeepSeek's AI to read your files, understand their content, and automatically sort them into a logical folder structure. It supports PDFs, Word documents, PowerPoints, Excel sheets, compressed archives, images, and more.

> 🧠 **Reads** file content → 🤖 **AI categorizes** → 📁 **Moves to smart folders** → 🔍 **Full-text searchable**

---

## Features

### Core
- **🧠 Intelligent Categorization** — AI analyzes file contents and suggests the right folder structure. No more manual sorting.
- **📄 Broad Format Support** — PDF, DOCX, PPTX, XLSX, CSV, ZIP, TAR, RAR, 7z, TXT, code files, and images (OCR optional).
- **📦 Archive Handling** — ZIP/TAR/RAR files are extracted and their *contents* are analyzed, not just the archive name.
- **🔍 Full-Text Search** — Every organized file is indexed with SQLite FTS5. Search by content, not just filename.
- **🗑️ Safe Delete** — Files are soft-deleted (moved to `.trash/`) with confirmation prompts.
- **🎨 Beautiful Terminal UI** — Color-coded output, category trees, and progress indicators via `rich`.
- **🌐 Chinese & English** — Categories adapt to the detected language of your content.

### AI Skills
- **📓 Weekly Journal** — AI-assisted journal writing. Reflect on your week and get AI-generated insights across entries.
- **📝 Exam Review** — Generate comprehensive study guides with topic maps, practice questions, and study schedules.
- **📊 Subject Summary** — Synthesize all files in a category into a structured summary with knowledge connections.
- **📋 File Inventory** — Export a complete file manifest in Markdown, CSV, or JSON with metadata.

---

## Installation

### Prerequisites

- Python 3.9 or higher
- A [DeepSeek API key](https://platform.deepseek.com/api_keys)

### Install from source

```bash
git clone https://github.com/YOUR_USERNAME/file-organizer.git
cd file-organizer
pip install -e .
```

### Optional: OCR support for images

```bash
pip install pytesseract
# Also install Tesseract on your system:
#   macOS:    brew install tesseract
#   Ubuntu:   sudo apt install tesseract-ocr tesseract-ocr-chi-sim
#   Windows:  https://github.com/UB-Mannheim/tesseract/wiki
```

---

## Quick Start

### 1. Initialize

Run the setup wizard. You'll be prompted for your DeepSeek API key and a vault folder location.

```bash
file-organizer init
```

```
═══ File Organizer — First-time Setup ═══

Enter your DeepSeek API key: sk-xxxxxxxxxxxxxxxx
Vault folder path (default: /Users/you/FileVault):

✓ Setup complete! Vault created at: /Users/you/FileVault
```

### 2. Add files

Organize a single file:

```bash
file-organizer add ./homework/math_chapter5.pdf
```

Or an entire folder (recursively):

```bash
file-organizer add ~/Downloads/
```

Output:

```
Found 12 file(s) to organize.

  Processing: math_chapter5.pdf
    → FileVault/学习资料/数学/线性代数/math_chapter5.pdf
  Processing: budget_2024.xlsx
    → FileVault/财务/预算/budget_2024.xlsx
  Processing: lecture_slides.pptx
    → FileVault/学习资料/计算机科学/机器学习/lecture_slides.pptx
  ...

✓ Organized 12 file(s) into 5 categories.
```

### 3. Search files

```bash
file-organizer search "budget"
```

```
Found 2 result(s) for 'budget':

1. budget_2024.xlsx
   Category: 财务/预算
   Path: /Users/you/FileVault/财务/预算/budget_2024.xlsx
   → Q1 marketing spend was $45,000...

2. project_plan_budget.docx
   Category: 工作/项目计划
   Path: /Users/you/FileVault/工作/项目计划/project_plan_budget.docx
```

### 4. Browse by category

```bash
file-organizer list
```

```
FileVault
├── 学习资料/
│   ├── 计算机科学/
│   │   └── 机器学习/
│   │       ├── lecture1_intro.pdf
│   │       └── assignment3.py
│   └── 数学/
│       └── 线性代数/
│           └── math_chapter5.pdf
├── 财务/
│   └── 预算/
│       └── budget_2024.xlsx
└── 工作/
    └── 项目计划/
        └── project_plan_budget.docx
```

### 5. Delete a file

```bash
file-organizer delete "math_chapter5"
```

```
Found 1 matching file(s):

1. math_chapter5.pdf
   Category: 学习资料/数学/线性代数
   Path: /Users/you/FileVault/学习资料/数学/线性代数/math_chapter5.pdf

Delete 'math_chapter5.pdf' from 学习资料/数学/线性代数? [y/N]: y

✓ Deleted: math_chapter5.pdf (moved to .trash/)
```

---

## AI Skills

Beyond basic file organization, File Organizer includes four AI-powered skills for students and professionals.

### 6. Journal (周记日记)

AI-assisted weekly journal writing. The agent asks about your week, then generates a structured Markdown journal entry.

```bash
# Write a new journal entry (AI-assisted)
file-organizer journal write

# Write for a specific week
file-organizer journal write --week last
file-organizer journal write --week 2026-W23

# List all journal entries
file-organizer journal list

# Read the current week's journal
file-organizer journal read

# Read a specific week
file-organizer journal read 2026-W22
```

Each journal entry includes:
- **本周概览** — Week overview
- **学习/工作进展** — Study/work progress
- **收获与反思** — Insights & reflection
- **下周计划** — Next week plan
- **心情记录** — Mood note

When reading past entries, you can optionally generate an AI reflection that identifies patterns and growth across your journal history.

### 7. Review (期末复习)

Generate a comprehensive exam review guide from your organized study materials.

```bash
# Generate a review guide for a subject
file-organizer review "学习资料/数学"

# With 10 practice questions, save to file
file-organizer review "学习资料/计算机科学" --questions 10 --output review_CS.md
```

The review guide includes:
1. **知识点图谱** — Knowledge map with topic importance (⭐⭐⭐)
2. **重点复习内容** — Key concepts, formulas, common pitfalls
3. **练习题** — AI-generated practice questions with answers
4. **复习计划建议** — Day-by-day study schedule
5. **薄弱环节提醒** — Knowledge gap alerts

### 8. Summarize (学科总结)

Synthesize all files in a category into a structured summary.

```bash
# Normal depth summary
file-organizer summarize "工作/项目"

# Deep comprehensive summary, save to file
file-organizer summarize "学习资料/机器学习" --depth deep --output ML_summary.md

# Brief overview
file-organizer summarize "财务" --depth brief
```

Depth levels:
| Level | Files Read | Detail |
|-------|-----------|--------|
| `brief` | Up to 8k chars | Quick overview |
| `normal` | Up to 15k chars | Comprehensive (default) |
| `deep` | Up to 25k chars | Exhaustive analysis |

The summary includes: topic overview, core knowledge points, file index table, knowledge connections, recommended reading order, and knowledge gaps.

### 9. Inventory (文件清单)

Export a detailed manifest of all organized files.

```bash
# Markdown table (default)
file-organizer inventory

# Filter by category
file-organizer inventory --category "学习资料"

# Export as CSV
file-organizer inventory --format csv --output my_files.csv

# Export as JSON
file-organizer inventory --format json --output inventory.json
```

Output formats:
- **Markdown** — Human-readable table with name, category, size, date, keywords
- **CSV** — Import into Excel/Sheets for further analysis
- **JSON** — Machine-readable for scripts and automation

---

## Supported File Formats

| Format | Extension | Extraction Method |
|--------|-----------|-------------------|
| PDF | `.pdf` | pdfplumber (text extraction) |
| Word | `.docx`, `.doc` | python-docx |
| PowerPoint | `.pptx`, `.ppt` | python-pptx |
| Excel | `.xlsx`, `.xls` | openpyxl |
| CSV | `.csv` | Direct read |
| Text/Code | `.txt`, `.md`, `.py`, `.json`, etc. | Direct read (auto-encoding) |
| ZIP Archive | `.zip` | zipfile + recursive read |
| TAR/GZ Archive | `.tar`, `.gz` | tarfile + recursive read |
| RAR Archive | `.rar` | rarfile + recursive read |
| 7z Archive | `.7z` | External `7z` command |
| Images | `.png`, `.jpg`, `.bmp`, `.tiff` | Tesseract OCR (optional) |

---

## How It Works

```
┌──────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  You drop a  │────▶│  Text extracted   │────▶│  DeepSeek API   │
│  file in     │     │  (PDF→text, etc)  │     │  analyzes &     │
│              │     │                    │     │  calls function │
└──────────────┘     └──────────────────┘     └────────┬────────┘
                                                       │
                                              categorize_file()
                                                       │
┌──────────────┐     ┌──────────────────┐     ┌────────▼────────┐
│  Full-text   │◀────│  File moved to   │◀────│  Category path  │
│  search via  │     │  vault/category/ │     │  determined:     │
│  SQLite FTS5 │     │                  │     │  "学习资料/数学"  │
└──────────────┘     └──────────────────┘     └─────────────────┘
```

1. **Read** — File content is extracted using format-specific parsers.
2. **Analyze** — Content + filename sent to DeepSeek. The AI calls `categorize_file()` with a suggested folder path and keywords.
3. **Move** — File is moved into `{vault}/{category_path}/`.
4. **Index** — Content, keywords, and metadata stored in SQLite FTS5 for instant full-text search.

---

## Configuration

All settings are stored in `~/.file_organizer/`:

- `config.json` — Vault path and preferences
- `.env` — Your DeepSeek API key (kept local, never shared)

To change your vault location:

```bash
# Edit manually or re-run init --force
file-organizer init --force
```

---

## Project Structure

```
file-organizer/
├── README.md
├── pyproject.toml
├── requirements.txt
├── .env.example
├── file_organizer/
│   ├── __init__.py
│   ├── main.py              # CLI entry point (argparse, 9 commands)
│   ├── config.py            # Configuration management
│   ├── agent.py             # DeepSeek API + function calling + streaming
│   ├── file_reader.py       # Multi-format text extraction
│   ├── organizer.py         # File move/delete operations
│   ├── indexer.py           # SQLite FTS5 full-text search
│   ├── display.py           # Rich terminal output
│   └── skills/              # AI-powered skill modules
│       ├── __init__.py
│       ├── journal.py       # Weekly journal / diary
│       ├── review.py        # Exam review generator
│       ├── summarize.py     # Subject summary synthesizer
│       └── inventory.py     # File manifest exporter
```

---

## Requirements

- `openai` — DeepSeek API (OpenAI-compatible)
- `pdfplumber` — PDF text extraction
- `python-docx` — Word documents
- `python-pptx` — PowerPoint presentations
- `openpyxl` — Excel spreadsheets
- `rich` — Beautiful terminal output
- `python-dotenv` — Environment variable loading
- `Pillow` — Image handling
- `rarfile` — RAR archive support

See `requirements.txt` for full version pins.

---

## License

MIT © 2025

---

## Contributing

Pull requests are welcome! For major changes, please open an issue first to discuss what you'd like to change.

### Ideas for future versions

- [ ] `file-organizer watch <folder>` — Watch a folder and auto-organize new files
- [ ] `file-organizer restore` — Restore files from `.trash/`
- [ ] `file-organizer dedupe` — Find and merge duplicate files
- [ ] `file-organizer export` — Export the vault as a ZIP
- [ ] `file-organizer journal stats` — Journal analytics (streaks, mood tracking)
- [ ] `file-organizer review --compare` — Compare review guides across semesters
- [ ] Multi-user support — Separate vaults for different people
- [ ] Web UI (Flask/FastAPI) for browsing
