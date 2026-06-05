"""File operations: move, categorize, and delete files in the vault."""

import shutil
from datetime import datetime
from pathlib import Path

from file_organizer.config import Config


class Organizer:
    """Handles physical file operations within the vault."""

    def __init__(self, config: Config):
        self.config = config

    # ------------------------------------------------------------------
    # Move / categorize
    # ------------------------------------------------------------------

    def move_file(self, src: Path, category_path: str) -> Path:
        """Move a file into the vault under its category folder.

        Args:
            src: Source file path (must exist).
            category_path: Relative category path, e.g. '学习资料/数学'.

        Returns:
            The destination path of the moved file.

        Raises:
            FileNotFoundError: If src doesn't exist.
            OSError: If the move fails.
        """
        if not src.is_file():
            raise FileNotFoundError(f"Source file not found: {src}")

        # Build destination directory
        dest_dir = self.config.vault_path / category_path
        dest_dir.mkdir(parents=True, exist_ok=True)

        # Resolve filename conflicts
        dest = self._unique_path(dest_dir / src.name)

        # Move the file
        shutil.move(str(src), str(dest))
        return dest

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------

    def delete_file(self, path: Path, force: bool = False) -> None:
        """Delete a file from the vault.

        By default, soft-deletes (moves to .trash/).
        With force=True, permanently deletes the file.

        Args:
            path: File path to delete.
            force: If True, permanently delete instead of moving to trash.
        """
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        if force:
            path.unlink()
        else:
            # Soft delete: move to .trash with timestamp
            trash_dir = self.config.trash_path
            trash_dir.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            trash_name = f"{timestamp}_{path.name}"
            dest = self._unique_path(trash_dir / trash_name)
            shutil.move(str(path), str(dest))

    def restore_file(self, trash_name: str) -> Path:
        """Restore a file from trash. (Future feature placeholder.)"""
        raise NotImplementedError("Restore not implemented yet.")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _unique_path(path: Path) -> Path:
        """If path exists, append (1), (2), etc. until we find a free name."""
        if not path.exists():
            return path

        stem = path.stem
        suffix = path.suffix
        parent = path.parent

        counter = 1
        while True:
            candidate = parent / f"{stem} ({counter}){suffix}"
            if not candidate.exists():
                return candidate
            counter += 1
