"""Reads and writes the inbox file, in the format the user types by hand."""

import re
import shlex
import subprocess
import tempfile
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

_HEADING = re.compile(r"#{1,6}\s+(?P<title>.*?)\s*")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_BULLET = re.compile(r"[-*+](?:\s+|$)")
_REPO_PREFIX = re.compile(r"\[(?P<repo>[^]\s]+)(?:\s+(?P<branch>[^]\s]+))?]\s+")

KINDS = ("decision", "dead end", "lesson", "question", "next")

type OpenEditor = Callable[[Sequence[str]], object]


class InboxError(ValueError):
    """The inbox file has a line that cannot be read as a note."""


@dataclass(frozen=True)
class Note:
    """One note of the inbox: a bullet under a `## 2026-11-23` date heading."""

    day: date
    repo: str | None
    branch: str | None
    title: str
    body: str


def read_notes(inbox: Path, repos: Collection[str]) -> list[Note]:
    """Return the notes in the `inbox` file, in the order they are written. A missing file has none.

    A note that starts with `[name]`, where `name` is one of `repos`, belongs to that repo.
    A second word given in the brackets is the branch. Any other bracket stays in the title.
    Raises `InboxError`, naming the line, for a note with no date heading above it, a date
    heading that is not a date and an empty bullet.
    """
    if not inbox.exists():
        return []
    text = inbox.read_text(encoding="utf-8")
    return [_note(day, lines, repos) for day, lines in _dated_notes(text)]


def notes_between(inbox: Path, repos: Collection[str], start: date, end: date) -> list[Note]:
    """Return the notes of `read_notes` dated in `start <= day < end`, oldest day first."""
    notes = [note for note in read_notes(inbox, repos) if start <= note.day < end]
    return sorted(notes, key=lambda note: note.day)


def note_repo(repos: Sequence[Path], folder: Path, given: str | None = None) -> Path | None:
    """Return the repo a note is about: the one named `given`, or the one that holds `folder`."""
    if given is None:
        return next((repo for repo in repos if folder.is_relative_to(repo)), None)
    named = {repo.name: repo for repo in repos}
    if given not in named:
        raise ValueError(f"{given} is not one of your repos: {', '.join(named)}")
    return named[given]


def write_note(
    inbox: Path,
    note: str,
    day: date,
    repo: str | None = None,
    branch: str | None = None,
    kind: str | None = None,
) -> None:
    """Append `note` to the inbox under the heading of the `day`, adding the heading if needed.

    A `kind`, one of `KINDS`, is written before the note's text.
    Raises `ValueError` if a note is empty or a branch without a repo is given.
    """
    existing = inbox.read_text(encoding="utf-8") if inbox.exists() else ""
    prefix = _prefix(repo, branch) + _label(kind)
    addition = _addition(existing, _bullet(note, prefix), day)
    with inbox.open("a", encoding="utf-8") as file:
        file.write(addition)


def note_from_editor(editor: str | None, open_editor: OpenEditor) -> str:
    """Return the text saved in the `editor`, which is opened on an empty temporary file.

    `editor` is a command such as `code --wait`; `open_editor` runs it with the file added.
    Raises `ValueError` if no editor is set, or it cannot be started or ends with an error.
    """
    if not editor:
        raise ValueError("no editor is set: set VISUAL or EDITOR")
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "note.md"
        file.touch()
        try:
            open_editor([*shlex.split(editor), str(file)])
        except OSError as error:
            raise ValueError(f"could not start the editor {editor}; no note was added") from error
        except subprocess.CalledProcessError as error:
            raise ValueError("the editor ended with an error; no note was added") from error
        return file.read_text(encoding="utf-8")


def _addition(existing: str, bullet: str, day: date) -> str:
    day_iso = day.isoformat()
    if _last_heading(existing) == day_iso:
        return _newlines(existing, 1) + bullet
    return _newlines(existing, 2) + f"## {day_iso}\n{bullet}"


def _last_heading(text: str) -> str | None:
    headings = [
        heading["title"] for line in text.splitlines() if (heading := _HEADING.fullmatch(line))
    ]
    return headings[-1] if headings else None


def _newlines(existing: str, wanted: int) -> str:
    """Return the newlines still missing for a non-empty `existing` to end with `wanted`."""
    if not existing:
        return ""
    present = len(existing) - len(existing.rstrip("\n"))
    return "\n" * max(wanted - present, 0)


def _prefix(repo: str | None, branch: str | None) -> str:
    if branch and not repo:
        raise ValueError(f"the branch {branch} needs a repo")
    if not repo:
        return ""
    return f"[{repo} {branch}] " if branch else f"[{repo}] "


def _label(kind: str | None) -> str:
    return f"{kind}: " if kind else ""


def _bullet(note: str, prefix: str) -> str:
    lines = [line.strip() for line in note.splitlines() if line.strip()]
    if not lines:
        raise ValueError("the note is empty")
    return f"- {prefix}" + "\n  ".join(lines) + "\n"


def _note(day: date, lines: list[str], repos: Collection[str]) -> Note:
    repo, branch, title = _repo_branch_title(lines[0], repos)
    return Note(day=day, repo=repo, branch=branch, title=title, body="\n".join(lines[1:]))


def _repo_branch_title(line: str, repos: Collection[str]) -> tuple[str | None, str | None, str]:
    prefix = _REPO_PREFIX.match(line)
    if prefix and prefix["repo"] in repos:
        return prefix["repo"], prefix["branch"], line[prefix.end() :]
    return None, None, line


def _dated_notes(text: str) -> list[tuple[date, list[str]]]:
    notes: list[tuple[date, list[str]]] = []
    day = None
    in_note = False
    for number, line in enumerate(text.splitlines(), start=1):
        heading = _HEADING.fullmatch(line)
        if heading:
            day = _heading_day(heading["title"], number)
            in_note = False
            continue
        bullet = _BULLET.match(line)
        if day is None:
            if bullet:
                raise InboxError(f"line {number}: this note has no date heading above it")
            continue
        if bullet and not line[bullet.end() :]:
            raise InboxError(f"line {number}: this bullet is empty")
        if bullet or (not in_note and line.strip()):
            notes.append((day, [(line[bullet.end() :] if bullet else line).strip()]))
            in_note = True
        elif in_note and line.strip():
            notes[-1][1].append(line.strip())
    return notes


def _heading_day(title: str, number: int) -> date | None:
    if not _DATE.fullmatch(title):
        return None
    try:
        return date.fromisoformat(title)
    except ValueError as error:
        raise InboxError(f"line {number}: {title} is not a date") from error
