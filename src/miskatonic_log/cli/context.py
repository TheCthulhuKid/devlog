"""What `main` hands to every command."""

import argparse
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from pydantic import ValidationError

from miskatonic_log.collectors.base import Collector
from miskatonic_log.config import Config, load_config
from miskatonic_log.inbox import OpenEditor
from miskatonic_log.llm import LLMClient
from miskatonic_log.week import last_complete_week, week_bounds


@dataclass(frozen=True)
class Context:
    """One run of the command line: its arguments, today's date and the effects it may use."""

    parser: argparse.ArgumentParser
    args: argparse.Namespace
    today: date
    build: Callable[[Config], Sequence[Collector]]
    connect: Callable[[str], LLMClient]
    edit: OpenEditor

    def config(self) -> Config:
        """The config file, read and validated. An unusable file ends the command."""
        try:
            return load_config(self.args.config)
        except ValidationError as error:
            self.parser.error(f"{self.args.config}: {_problems(error)}")
        except tomllib.TOMLDecodeError as error:
            self.parser.error(f"{self.args.config}: {error}")
        except (OSError, ValueError) as error:
            self.parser.error(str(error))

    def week(
        self, default: Callable[[date], str] = last_complete_week
    ) -> tuple[str, datetime, datetime]:
        """The week named with `--week`, or the default one, with its first and last moment."""
        week = self.args.week or default(self.today)
        try:
            return week, *week_bounds(week)
        except ValueError as error:
            self.parser.error(str(error))


def _problems(error: ValidationError) -> str:
    return "; ".join(
        f"{problem['loc'][0]}: {problem['msg'].removeprefix('Value error, ')}"
        for problem in error.errors()
    )
