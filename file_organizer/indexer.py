"""SQLite FTS5 full-text search index for organized files."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from file_organizer.config import Config


class Indexer:
    """Manages the SQLite full-text search index."""

    def __init__(self, config: Config):
        self.config = config
        self._db_path = config.index_db_path
        self._init_db()

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def add_file(
        self,
        file_path: str,
        original_name: str,
        category: str,
        content_text: str,
        keywords: list[str],
    ) -> None:
        """Index a newly organized file.

        Args:
            file_path: Absolute path of the file in the vault.
            original_name: Original filename before organizing.
            category: Category path (e.g. '学习资料/数学').
            content_text: Extracted text content (up to 10k chars).
            keywords: List of 3-5 keyword strings.
        """
        added_date = datetime.now().isoformat()
        kw_json = json.dumps(keywords, ensure_ascii=False)

        with self._connect() as conn:
            # Delete existing entry for this path (re-index case)
            conn.execute(
                "DELETE FROM files_fts WHERE file_path = ?",
                (file_path,),
            )
            conn.execute(
                """INSERT INTO files_fts
                   (file_path, original_name, category, content_text, keywords, added_date)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (file_path, original_name, category, content_text, kw_json, added_date),
            )

    def search(self, query: str, limit: int = 20) -> list[dict]:
        """Full-text search across indexed files.

        Args:
            query: Search terms (FTS5 query syntax supported).
            limit: Maximum number of results.

        Returns:
            List of dicts with keys: file_path, original_name, category,
            keywords, added_date, snippet.
        """
        # Sanitize query for FTS5
        clean_query = query.replace('"', '""')
        fts_query = f'"{clean_query}"'

        with self._connect() as conn:
            try:
                rows = conn.execute(
                    """SELECT file_path, original_name, category, keywords, added_date,
                              snippet(files_fts, 2, '<match>', '</match>', '...', 40) AS snippet
                       FROM files_fts
                       WHERE files_fts MATCH ?
                       ORDER BY rank
                       LIMIT ?""",
                    (fts_query, limit),
                ).fetchall()
            except sqlite3.OperationalError:
                # FTS5 query syntax error — fall back to LIKE search
                like_q = f"%{clean_query}%"
                rows = conn.execute(
                    """SELECT file_path, original_name, category, keywords, added_date,
                              substr(content_text, 1, 200) AS snippet
                       FROM files_fts
                       WHERE original_name LIKE ? OR content_text LIKE ?
                       ORDER BY added_date DESC
                       LIMIT ?""",
                    (like_q, like_q, limit),
                ).fetchall()

        results: list[dict] = []
        for row in rows:
            try:
                kw = json.loads(row[3])
            except (json.JSONDecodeError, TypeError):
                kw = []

            snippet = row[5] if row[5] else ""
            # Clean up FTS5 snippet markers for display
            snippet = snippet.replace("<match>", "").replace("</match>", "").strip()

            results.append({
                "file_path": row[0],
                "original_name": row[1],
                "category": row[2],
                "keywords": kw,
                "added_date": row[4],
                "snippet": snippet,
            })

        return results

    def remove_file(self, file_path: str) -> None:
        """Remove a file from the index."""
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM files_fts WHERE file_path = ?",
                (file_path,),
            )

    def list_by_category(self) -> dict:
        """Return a nested dict representing the category tree.

        Returns:
            Nested dict like:
            {
                "学习资料": {
                    "数学": {"__files__": ["笔记.pdf", "作业.docx"]},
                    "英语": {"__files__": ["单词表.xlsx"]},
                },
                "工作": {"__files__": ["report.pdf"]},
            }
        """
        tree: dict = {}

        with self._connect() as conn:
            rows = conn.execute(
                """SELECT original_name, category
                   FROM files_fts
                   ORDER BY category, original_name"""
            ).fetchall()

        for original_name, category in rows:
            parts = [p.strip() for p in category.split("/") if p.strip()]
            current = tree
            for part in parts:
                current = current.setdefault(part, {})
            current.setdefault("__files__", []).append(original_name)

        return tree

    def get_stats(self) -> dict:
        """Return statistics about the index."""
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM files_fts").fetchone()[0]
            categories = conn.execute(
                "SELECT COUNT(DISTINCT category) FROM files_fts"
            ).fetchone()[0]
        return {"total_files": total, "total_categories": categories}

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _init_db(self) -> None:
        """Create the FTS5 table if it doesn't exist."""
        # Ensure parent directory exists
        self._db_path.parent.mkdir(parents=True, exist_ok=True)

        with self._connect() as conn:
            conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS files_fts USING fts5(
                    file_path,
                    original_name,
                    category,
                    content_text,
                    keywords,
                    added_date,
                    tokenize='unicode61'
                )
            """)

    def _connect(self) -> sqlite3.Connection:
        """Get a database connection with WAL mode for better concurrency."""
        conn = sqlite3.connect(str(self._db_path))
        conn.execute("PRAGMA journal_mode=WAL")
        conn.row_factory = sqlite3.Row
        return conn
