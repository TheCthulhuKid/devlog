"""The `stats` command: how much of each week's draft was kept."""

import argparse

from miskatonic_log.cli.context import Context
from miskatonic_log.stats import journal_stats, total


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `stats` to the command line."""
    stats = commands.add_parser("stats", help="show how much of each draft you kept")
    stats.set_defaults(run=_stats)


def _stats(context: Context) -> int:
    weeks = journal_stats(context.config().journal)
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
