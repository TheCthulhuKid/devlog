"""Work threads: a week's events grouped into pieces of work, without any LLM."""

import re
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from miskatonic_log.events import Event


class Thread(BaseModel):
    """The events of one piece of work, with what ties them together."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    repo: str | None
    events: tuple[Event, ...] = Field(min_length=1)
    branches: tuple[str, ...] = ()
    issue_refs: tuple[int, ...] = ()
    files: tuple[str, ...] = ()


Key = tuple[str, str, str | int]


def group_events(events: Sequence[Event]) -> list[Thread]:
    """Group a week's events into threads by repo, branch, issue references and file overlap.

    Every event belongs to exactly one thread, and thread ids are unique within the week.
    """
    groups: list[tuple[list[Event], set[Key]]] = []
    for event in events:
        keys = _keys(event)
        members = [event]
        merged_keys = set(keys)
        untouched = []
        for group in groups:
            group_members, group_keys = group
            if keys & group_keys:
                members += group_members
                merged_keys |= group_keys
            else:
                untouched.append(group)
        groups = [*untouched, (members, merged_keys)]
    return [
        _thread(number=number, members=members)
        for number, (members, _) in enumerate(groups, start=1)
    ]


def _numbers(event: Event) -> set[int]:
    return {int(number) for number in re.findall(r"#(\d+)", _numbered_text(event))}


def _numbered_text(event: Event) -> str:
    if event.source == "notes":
        return event.title
    return f"{event.title}\n{event.body}"


def _keys(event: Event) -> set[Key]:
    keys: set[Key] = set()

    if not event.repo:
        return keys

    for number in _numbers(event):
        keys.add((event.repo, "issue", int(number)))

    if event.branch and event.branch not in {"main", "master"}:
        keys.add((event.repo, "branch", event.branch))
        return keys

    # Only for files changed on main, otherwise it groups everything too greedily
    for file in event.files:
        keys.add((event.repo, "file", file))
    return keys


def _thread(number: int, members: list[Event]) -> Thread:
    members = sorted(members, key=lambda event: event.time)
    return Thread(
        id=f"thread-{number}",
        repo=members[0].repo,
        events=tuple(members),
        branches=tuple(sorted({event.branch for event in members if event.branch})),
        issue_refs=tuple(sorted({n for event in members for n in _numbers(event)})),
        files=tuple(sorted({file for event in members for file in event.files})),
    )
