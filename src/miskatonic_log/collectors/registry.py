"""The one place collectors are registered, and running them together."""

from collections.abc import Sequence
from datetime import datetime

from miskatonic_log.collectors.base import Collector, Runner, run_command
from miskatonic_log.collectors.git import (
    DEFAULT_IGNORED_FILES,
    AgentsFileCollector,
    GitCollector,
    github_folders,
)
from miskatonic_log.collectors.github import GitHubCollector
from miskatonic_log.collectors.notes import InboxCollector, NoteFilesCollector
from miskatonic_log.config import Config
from miskatonic_log.events import Event

INBOX_NAME = "inbox.md"


def build_collectors(config: Config, run: Runner = run_command) -> list[Collector]:
    """Return every collector, set up from the user's config."""
    return [
        GitCollector(config.repos, run, (*DEFAULT_IGNORED_FILES, *config.ignored_files)),
        AgentsFileCollector(config.repos, run),
        GitHubCollector(config.github_user, run, github_folders(run, config.repos)),
        InboxCollector(config.journal / INBOX_NAME, [repo.name for repo in config.repos]),
        NoteFilesCollector(config.notes_paths, config.repos, run),
    ]


def collect_events(collectors: Sequence[Collector], start: datetime, end: datetime) -> list[Event]:
    """Run every collector for `start <= time < end` and return their events, oldest first."""
    events = [event for collector in collectors for event in collector.collect(start, end)]
    return sorted(events, key=lambda event: event.time)
