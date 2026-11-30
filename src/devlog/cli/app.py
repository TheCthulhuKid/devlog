"""`main`: builds the command line from the command modules and runs the chosen command."""

import argparse
import subprocess
from collections.abc import Callable, Sequence
from datetime import date
from importlib.metadata import version
from pathlib import Path

from devlog.cli import notes, repos, stats, weeks
from devlog.cli.context import Context
from devlog.collectors.base import Collector
from devlog.collectors.registry import build_collectors
from devlog.config import DEFAULT_CONFIG_PATH, Config
from devlog.inbox import OpenEditor
from devlog.llm import LLMClient, connect_anthropic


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
    commands = parser.add_subparsers(dest="command", required=True)
    for module in (weeks, stats, notes, repos):
        module.register(commands)
    return parser


def _open_editor(command: Sequence[str]) -> None:
    subprocess.run(command, check=True)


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
