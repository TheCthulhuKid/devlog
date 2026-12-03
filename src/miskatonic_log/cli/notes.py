"""The `note` and `notes` commands: the inbox written to and read back."""

import argparse
import os
import sys
from collections.abc import Sequence
from itertools import groupby
from pathlib import Path

from miskatonic_log.cli.context import Context
from miskatonic_log.collectors.base import run_command
from miskatonic_log.collectors.git import current_branch
from miskatonic_log.collectors.registry import INBOX_NAME
from miskatonic_log.inbox import (
    KINDS,
    InboxError,
    Note,
    OpenEditor,
    note_from_editor,
    note_repo,
    notes_between,
    write_note,
)
from miskatonic_log.week import week_of


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `note` and `notes` to the command line."""
    note = commands.add_parser("note", help="add a note to the inbox")
    note.set_defaults(run=_note)
    note.add_argument("text", nargs="*", help="the note (default: read from standard input)")
    note.add_argument(
        "--edit", action="store_true", help="write the note in the editor of $VISUAL or $EDITOR"
    )
    note.add_argument(
        "--repo", help="the repo the note is about (default: the repo of the current folder)"
    )
    note.add_argument(
        "--branch", help="the branch the note is about (default: the branch that repo is on)"
    )
    typed = ", ".join(kind.replace(" ", "-") for kind in KINDS)
    note.add_argument(
        "--kind",
        type=lambda word: word.replace("-", " "),
        choices=KINDS,
        metavar="KIND",
        help=f"what the note is, written before its text: {typed}",
    )
    notes = commands.add_parser("notes", help="show a week's notes")
    notes.set_defaults(run=_notes)
    notes.add_argument("--week", help="ISO week such as 2026-W47 (default: the current week)")


def _note(context: Context) -> int:
    config, args = context.config(), context.args
    inbox = config.journal / INBOX_NAME
    try:
        repo = note_repo(config.repos, Path.cwd(), args.repo)
        branch = args.branch or (current_branch(run_command, repo) if repo else None)
        name = repo.name if repo else None
        text = _written(args.text, args.edit, context.edit)
        write_note(inbox, text, context.today, name, branch, args.kind)
    except ValueError as error:
        context.parser.error(str(error))
    print(f"note added to {inbox} (repo: {name or 'none'}, branch: {branch or 'none'})")
    return 0


def _written(words: Sequence[str], in_editor: bool, edit: OpenEditor) -> str:
    if not in_editor:
        return " ".join(words) or sys.stdin.read()
    if words:
        raise ValueError("give the note as words or with --edit, not both")
    return note_from_editor(os.environ.get("VISUAL") or os.environ.get("EDITOR"), edit)


def _notes(context: Context) -> int:
    config = context.config()
    week, start, end = context.week(week_of)
    inbox = config.journal / INBOX_NAME
    repos = [repo.name for repo in config.repos]
    try:
        notes = notes_between(inbox, repos, start.date(), end.date())
    except InboxError as error:
        context.parser.error(f"{inbox}: {error}")
    if not notes:
        print(f"{week}: no notes")
        return 0
    print(week)
    for day, of_day in groupby(notes, key=lambda note: note.day):
        print(f"{day:%a %Y-%m-%d}")
        for note in of_day:
            print(_note_text(note))
    return 0


def _note_text(note: Note) -> str:
    names = " ".join(name for name in (note.repo, note.branch) if name)
    prefix = f"[{names}] " if names else ""
    further = [f"    {line}" for line in note.body.splitlines()]
    return "\n".join([f"  - {prefix}{note.title}", *further])
