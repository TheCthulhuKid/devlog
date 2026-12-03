"""The commands that work on one week: `collect`, `draft`, `sample`, `pick` and `evaluate`."""

import argparse
import subprocess
import sys
from collections import Counter

from miskatonic_log.cli.context import Context
from miskatonic_log.collectors.base import run_command
from miskatonic_log.collectors.registry import INBOX_NAME, collect_events
from miskatonic_log.config import Config
from miskatonic_log.drafts import (
    DraftResult,
    EntryEditedError,
    NoEventsError,
    UnknownEvidenceError,
    draft_week,
    pick_week,
    sample_week,
)
from miskatonic_log.evaluate import MARKS, UNMARKED, Evaluation, LinkStatus, evaluate_week
from miskatonic_log.events import write_events
from miskatonic_log.inbox import InboxError
from miskatonic_log.interview import QuestionsError
from miskatonic_log.llm import LLMAccessError, LLMClient, LLMError, Usage

_WEEK_ERRORS = (NoEventsError, QuestionsError, LLMAccessError)


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the five week commands to the command line."""
    collect = commands.add_parser("collect", help="gather a week's events")
    collect.set_defaults(run=_collect)
    draft = commands.add_parser("draft", help="write the week's draft entry")
    draft.set_defaults(run=_draft)
    draft.add_argument("--overwrite", action="store_true", help="replace an entry you have edited")
    sample = commands.add_parser(
        "sample", help="try the summary prompt on a few of the week's threads"
    )
    sample.set_defaults(run=_sample)
    sample.add_argument(
        "--again",
        action="store_true",
        help="ask afresh instead of reusing saved answers, and save nothing",
    )
    sample.add_argument(
        "evidence", nargs="+", help="a commit hash or part of a link, copied from a claim"
    )
    pick = commands.add_parser("pick", help="try the selection prompt on the week's claims")
    pick.set_defaults(run=_pick)
    pick.add_argument(
        "--again",
        action="store_true",
        help="ask the pick afresh instead of reusing its saved answer, and don't save it",
    )
    evaluate = commands.add_parser(
        "evaluate", help="check a draft's commits and score it against the gold entry"
    )
    evaluate.set_defaults(run=_evaluate)
    for command in (collect, draft, sample, pick, evaluate):
        command.add_argument(
            "--week", help="ISO week such as 2026-W47 (default: last complete week)"
        )


def _collect(context: Context) -> int:
    config = context.config()
    week, start, end = context.week()
    try:
        events = collect_events(context.build(config), start, end)
    except subprocess.CalledProcessError as error:
        context.parser.error(_failed_command(error))
    except InboxError as error:
        context.parser.error(f"{config.journal / INBOX_NAME}: {error}")
    events_file = config.journal / ".miskatonic-log" / week / "events.jsonl"
    events_file.parent.mkdir(parents=True, exist_ok=True)
    write_events(events, events_file)
    print(f"{week}: {len(events)} events written to {events_file}")
    for source, count in sorted(Counter(event.source for event in events).items()):
        print(f"  {source}: {count}")
    return 0


def _draft(context: Context) -> int:
    week, config, llm = _week_config_llm(context)
    try:
        result = draft_week(
            week,
            config.journal,
            config.repos,
            llm,
            run_command,
            _show_progress,
            context.args.overwrite,
        )
    except (*_WEEK_ERRORS, EntryEditedError) as error:
        context.parser.error(str(error))
    return _report_draft(week, result)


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
    if result.questions_failed:
        print("  questions: not asked")
    elif result.unanswered:
        print(f"  questions to answer: {result.unanswered} in {result.questions}")
    if result.unused:
        print(f"  answers not used: {result.unused}")
    print(f"  {_tokens(result.usage)}")
    print(f"  details: {result.report}")
    problems = (result.failed, result.selection_failed, result.undigested, result.questions_failed)
    return 1 if any(problems) or result.unused else 0


def _sample(context: Context) -> int:
    week, config, llm = _week_config_llm(context)
    args = context.args
    try:
        text = sample_week(
            week,
            config.journal,
            config.repos,
            llm,
            run_command,
            args.evidence,
            _show_progress,
            args.again,
        )
    except (*_WEEK_ERRORS, UnknownEvidenceError) as error:
        context.parser.error(str(error))
    print(text)
    print(_tokens(llm.usage))
    return 0


def _pick(context: Context) -> int:
    week, config, llm = _week_config_llm(context)
    try:
        text = pick_week(
            week,
            config.journal,
            config.repos,
            llm,
            run_command,
            _show_progress,
            context.args.again,
        )
    except (*_WEEK_ERRORS, LLMError) as error:
        context.parser.error(str(error))
    print(text)
    print(_tokens(llm.usage))
    return 0


def _evaluate(context: Context) -> int:
    config = context.config()
    week, _, _ = context.week()
    try:
        result = evaluate_week(week, config.journal, config.repos, run_command)
    except (FileNotFoundError, ValueError) as error:
        context.parser.error(str(error))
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


def _week_config_llm(context: Context) -> tuple[str, Config, LLMClient]:
    config = context.config()
    week, _, _ = context.week()
    try:
        return week, config, context.connect(config.model)
    except LLMAccessError as error:
        context.parser.error(str(error))


def _show_progress(done: int, total: int) -> None:
    print(f"  {done}/{total} threads summarised", file=sys.stderr)


def _failed_command(error: subprocess.CalledProcessError) -> str:
    return f"{' '.join(error.cmd[:3])} failed: {error.stderr.strip()}"


def _tokens(usage: Usage) -> str:
    cache = f"{usage.cached:,} from cache, {usage.written:,} written to it"
    return f"tokens: {usage.input:,} in ({cache}), {usage.output:,} out"
