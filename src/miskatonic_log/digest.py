"""Digests the week's threads: one line per repo for the entry, not one per thread."""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from miskatonic_log.entry import thread_line, work_line
from miskatonic_log.llm import LLMClient, LLMError
from miskatonic_log.summarise import ThreadSummary
from miskatonic_log.templates import load
from miskatonic_log.threads import Thread


class RepoDigest(BaseModel):
    """What a week's threads in one repo amounted to."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str


def digest_threads(
    summarised: Sequence[tuple[Thread, ThreadSummary]], llm: LLMClient
) -> tuple[list[str], list[str]]:
    """Return the entry's lines for the week's work, one per repo, and a report of failures.

    The repo with the most threads comes first. A repo with one thread keeps that thread's
    line. A repo the LLM fails on keeps all its thread lines, and the report has a line
    saying why.
    """
    by_repo: dict[str | None, list[str]] = {}
    for thread, summary in summarised:
        by_repo.setdefault(thread.repo, []).append(thread_line(thread, summary))

    lines, report = [], []
    for repo, threads in sorted(by_repo.items(), key=lambda item: len(item[1]), reverse=True):
        try:
            lines += _digested(repo, threads, llm)
        except LLMError as error:
            lines += threads
            report.append(f"- {repo or 'notes'}: not digested ({error})")
    return lines, report


def _digested(repo: str | None, threads: list[str], llm: LLMClient) -> list[str]:
    if len(threads) == 1:
        return threads
    digest = llm.complete(load("digest.prompt.md"), "\n".join(threads), RepoDigest)
    return [work_line(repo, digest.text)]
