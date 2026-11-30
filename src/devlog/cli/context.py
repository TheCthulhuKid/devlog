"""What `main` hands to every command."""

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

from devlog.collectors.base import Collector
from devlog.config import Config
from devlog.inbox import OpenEditor
from devlog.llm import LLMClient


@dataclass(frozen=True)
class Context:
    """One run of the command line: its arguments, today's date and the effects it may use."""

    parser: argparse.ArgumentParser
    args: argparse.Namespace
    today: date
    build: Callable[[Config], Sequence[Collector]]
    connect: Callable[[str], LLMClient]
    edit: OpenEditor
