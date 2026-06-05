"""Built-in skills for File Organizer.

Skills provide specialized AI-powered workflows beyond basic file operations:

- journal   : Weekly journal / diary writing assistant
- review    : Final exam review plan generator
- summarize : Subject / category summary generator
- inventory : File manifest / inventory exporter
"""

from file_organizer.skills.journal import (
    cmd_journal_write,
    cmd_journal_list,
    cmd_journal_read,
)
from file_organizer.skills.review import cmd_review
from file_organizer.skills.summarize import cmd_summarize
from file_organizer.skills.inventory import cmd_inventory

__all__ = [
    "cmd_journal_write",
    "cmd_journal_list",
    "cmd_journal_read",
    "cmd_review",
    "cmd_summarize",
    "cmd_inventory",
]
