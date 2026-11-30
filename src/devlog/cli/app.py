"""The `devlog` command: parses arguments and prints results."""

import argparse
import os
import subprocess
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import date, datetime
from importlib.metadata import version
from itertools import groupby
from pathlib import Path

from devlog.cli.context import Context
from devlog.collectors.base import Collector, run_command
from devlog.collectors.git import current_branch
from devlog.collectors.registry import INBOX_NAME, build_collectors, collect_events
from devlog.config import (
    DEFAULT_CONFIG_PATH,
    Config,
    add_repo,
    listed_repos,
    load_config,
    remove_repo,
)
from devlog.drafts import (
    DraftResult,
    EntryEditedError,
    UnknownEvidenceError,
    draft_week,
    pick_week,
    sample_week,
)
from devlog.evaluate import MARKS, UNMARKED, Evaluation, LinkStatus, evaluate_week
from devlog.events import write_events
from devlog.inbox import (
    InboxError,
    Note,
    OpenEditor,
    note_from_editor,
    note_repo,
    notes_between,
    write_note,
)
from devlog.llm import LLMClient, LLMError, Usage, connect_anthropic
from devlog.stats import journal_stats, total
from devlog.week import last_complete_week, week_bounds, week_of


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="devlog", description="Write a weekly engineering journal."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="config file (default: %(default)s)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('devlog')}")
    parser.set_defaults(run=_other_commands)
    commands = parser.add_subparsers(dest="command", required=True)
    helps = {
        "collect": "gather a week's events",
        "draft": "write the week's draft entry",
        "evaluate": "check a draft's commits and score it against the gold entry",
        "note": "add a note to the inbox",
        "notes": "show a week's notes",
        "pick": "try the selection prompt on the week's claims",
        "repos": "list, add or remove the repos devlog reads",
        "sample": "try the summary prompt on a few of the week's threads",
        "stats": "show how much of each draft you kept",
    }
    parsers = {name: commands.add_parser(name, help=text) for name, text in helps.items()}
    for name in ("collect", "draft", "evaluate", "pick", "sample"):
        parsers[name].add_argument(
            "--week", help="ISO week such as 2026-W47 (default: last complete week)"
        )
    parsers["draft"].add_argument(
        "--overwrite", action="store_true", help="replace an entry you have edited"
    )
    parsers["note"].add_argument(
        "text", nargs="*", help="the note (default: read from standard input)"
    )
    parsers["note"].add_argument(
        "--edit", action="store_true", help="write the note in the editor of $VISUAL or $EDITOR"
    )
    parsers["note"].add_argument(
        "--repo", help="the repo the note is about (default: the repo of the current folder)"
    )
    parsers["note"].add_argument(
        "--branch", help="the branch the note is about (default: the branch that repo is on)"
    )
    parsers["notes"].add_argument(
        "--week", help="ISO week such as 2026-W47 (default: the current week)"
    )
    parsers["pick"].add_argument(
        "--again",
        action="store_true",
        help="ask the pick afresh instead of reusing its saved answer, and don't save it",
    )
    parsers["repos"].set_defaults(run=_repos)
    actions = parsers["repos"].add_subparsers(dest="action")
    add = actions.add_parser("add", help="read a repo from now on")
    add.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=Path("."),
        help="the repo's top folder (default: the current folder)",
    )
    remove = actions.add_parser("remove", help="stop reading a repo")
    remove.add_argument("name", help="its folder name, or its path when two repos share a name")
    parsers["sample"].add_argument(
        "--again",
        action="store_true",
        help="ask afresh instead of reusing saved answers, and save nothing",
    )
    parsers["sample"].add_argument(
        "evidence",
        nargs="+",
        help="a commit hash or part of a link, copied from a claim",
    )
    return parser


def _collect(
    week: str, config: Config, collectors: Sequence[Collector], start: datetime, end: datetime
) -> int:
    events = collect_events(collectors, start, end)
    events_file = config.journal / ".devlog" / week / "events.jsonl"
    events_file.parent.mkdir(parents=True, exist_ok=True)
    write_events(events, events_file)
    print(f"{week}: {len(events)} events written to {events_file}")
    for source, count in sorted(Counter(event.source for event in events).items()):
        print(f"  {source}: {count}")
    return 0


def _report_draft(week: str, result: DraftResult) -> int:
    print(f"{week}: draft written to {result.draft}")
    print(f"  entry to edit: {result.entry}")
    failed = " (selection failed)" if result.selection_failed else ""
    print(f"  claims kept: {result.kept} of {result.kept + result.left_out}{failed}")
    print(f"  claims left out: {result.unselected}")
    print(f"  claims dropped: {result.dropped}")
    print(f"  threads not summarised: {result.failed}")
    print(f"  repos not digested: {result.undigested}")
    print(f"  every thread: {result.threads}")
    print(f"  {_tokens(result.usage)}")
    print(f"  details: {result.report}")
    return 1 if result.failed or result.selection_failed or result.undigested else 0


def _stats(journal: Path) -> int:
    weeks = journal_stats(journal)
    if not weeks:
        print("no week has both a draft and an entry yet")
        return 0
    print(f"{'week':<10}{'drafted':>8}{'kept':>6}{'removed':>9}{'added':>7}{'edit rate':>11}")
    for week in weeks:
        row = total(week.sections)
        print(
            f"{week.week:<10}{row.drafted:>8}{row.kept:>6}{row.removed:>9}{row.added:>7}"
            f"{_percent(row.edit_rate):>11}"
        )
    return 0


def _percent(rate: float | None) -> str:
    return "-" if rate is None else f"{rate:.0%}"


def _show_progress(done: int, total: int) -> None:
    print(f"  {done}/{total} threads summarised", file=sys.stderr)


def _load(parser: argparse.ArgumentParser, path: Path) -> Config:
    try:
        return load_config(path)
    except (OSError, ValueError) as error:
        parser.error(str(error))


def _week(
    parser: argparse.ArgumentParser, given: str | None, today: date
) -> tuple[str, datetime, datetime]:
    week = given or last_complete_week(today)
    try:
        return week, *week_bounds(week)
    except ValueError as error:
        parser.error(str(error))


def _draft(
    parser: argparse.ArgumentParser, week: str, config: Config, llm: LLMClient, overwrite: bool
) -> int:
    try:
        result = draft_week(
            week, config.journal, config.repos, llm, run_command, _show_progress, overwrite
        )
    except (FileNotFoundError, EntryEditedError) as error:
        parser.error(str(error))
    return _report_draft(week, result)


def _sample(
    parser: argparse.ArgumentParser,
    week: str,
    config: Config,
    llm: LLMClient,
    evidence: Sequence[str],
    again: bool,
) -> int:
    try:
        text = sample_week(
            week, config.journal, config.repos, llm, run_command, evidence, _show_progress, again
        )
    except (FileNotFoundError, UnknownEvidenceError) as error:
        parser.error(str(error))
    print(text)
    print(_tokens(llm.usage))
    return 0


def _pick(
    parser: argparse.ArgumentParser, week: str, config: Config, llm: LLMClient, again: bool
) -> int:
    try:
        text = pick_week(
            week, config.journal, config.repos, llm, run_command, _show_progress, again
        )
    except (FileNotFoundError, LLMError) as error:
        parser.error(str(error))
    print(text)
    print(_tokens(llm.usage))
    return 0


def _evaluate(parser: argparse.ArgumentParser, week: str, config: Config) -> int:
    try:
        result = evaluate_week(week, config.journal, config.repos, run_command)
    except (FileNotFoundError, ValueError) as error:
        parser.error(str(error))
    return _report_evaluation(week, result)


def _report_evaluation(week: str, result: Evaluation) -> int:
    statuses = Counter(link.status for link in result.links)
    found = ", ".join(f"{statuses[status]} {status}" for status in LinkStatus)
    print(f"{week}: commits cited: {found}")
    for link in result.links:
        if link.status != LinkStatus.OK:
            print(f"  {link.label}: {link.status}")
    print(f"  score sheet: {result.sheet}")
    marks = ", ".join(f"{mark} {result.marks[mark]}" for mark in (*MARKS, UNMARKED))
    print(f"  {marks}")
    return 1 if statuses[LinkStatus.BROKEN] else 0


def _note(
    parser: argparse.ArgumentParser,
    config: Config,
    args: argparse.Namespace,
    today: date,
    edit: OpenEditor,
) -> int:
    inbox = config.journal / INBOX_NAME
    try:
        repo = note_repo(config.repos, Path.cwd(), args.repo)
        branch = args.branch or (current_branch(run_command, repo) if repo else None)
        name = repo.name if repo else None
        write_note(inbox, _written(args.text, args.edit, edit), today, name, branch)
    except ValueError as error:
        parser.error(str(error))
    print(f"note added to {inbox} (repo: {name or 'none'}, branch: {branch or 'none'})")
    return 0


def _written(words: Sequence[str], in_editor: bool, edit: OpenEditor) -> str:
    if not in_editor:
        return " ".join(words) or sys.stdin.read()
    if words:
        raise ValueError("give the note as words or with --edit, not both")
    return note_from_editor(os.environ.get("VISUAL") or os.environ.get("EDITOR"), edit)


def _open_editor(command: Sequence[str]) -> None:
    subprocess.run(command, check=True)


def _notes(
    parser: argparse.ArgumentParser, config: Config, week: str, start: datetime, end: datetime
) -> int:
    inbox = config.journal / INBOX_NAME
    repos = [repo.name for repo in config.repos]
    try:
        notes = notes_between(inbox, repos, start.date(), end.date())
    except InboxError as error:
        parser.error(f"{inbox}: {error}")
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


def _repos(context: Context) -> int:
    args = context.args
    try:
        if args.action == "add":
            return _add_repo(args.config, args.path)
        if args.action == "remove":
            return _remove_repo(args.config, args.name)
        return _list_repos(args.config)
    except (OSError, ValueError) as error:
        context.parser.error(str(error))


def _list_repos(path: Path) -> int:
    repos = listed_repos(path)
    if not repos:
        print(f"no repos in {path}")
        return 0
    width = max(len(repo.name) for repo in repos)
    for repo in repos:
        missing = "" if repo.expanduser().is_dir() else "  (missing)"
        print(f"{repo.name:<{width}}   {repo}{missing}")
    return 0


def _add_repo(path: Path, folder: Path) -> int:
    print(f"{add_repo(path, folder)} added to {path}")
    return 0


def _remove_repo(path: Path, name: str) -> int:
    print(f"{remove_repo(path, name)} removed from {path}")
    return 0


def _tokens(usage: Usage) -> str:
    return f"tokens: {usage.input:,} in ({usage.cached:,} from cache), {usage.output:,} out"


def main(
    argv: Sequence[str] | None = None,
    *,
    today: date | None = None,
    build: Callable[[Config], Sequence[Collector]] = build_collectors,
    connect: Callable[[str], LLMClient] = connect_anthropic,
    edit: OpenEditor = _open_editor,
) -> int:
    """Run the command line. `today`, `build`, `connect` and `edit` are only passed in by tests."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    run: Callable[[Context], int] = args.run
    return run(Context(parser, args, today or date.today(), build, connect, edit))


def _other_commands(context: Context) -> int:
    parser, args, today = context.parser, context.args, context.today
    config = _load(parser, args.config)
    if args.command == "stats":
        return _stats(config.journal)
    if args.command == "note":
        return _note(parser, config, args, today, context.edit)
    if args.command == "notes":
        return _notes(parser, config, *_week(parser, args.week or week_of(today), today))
    week, start, end = _week(parser, args.week, today)
    if args.command == "collect":
        return _collect(week, config, context.build(config), start, end)
    if args.command == "evaluate":
        return _evaluate(parser, week, config)
    llm = context.connect(config.model)
    if args.command == "sample":
        return _sample(parser, week, config, llm, args.evidence, args.again)
    if args.command == "pick":
        return _pick(parser, week, config, llm, args.again)
    return _draft(parser, week, config, llm, args.overwrite)
