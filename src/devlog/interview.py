"""Proposes questions about the week: the reasons its threads do not show."""

from collections.abc import Sequence
from string import Template

from pydantic import BaseModel, ConfigDict

from devlog.entry import thread_line
from devlog.llm import LLMClient, LLMError
from devlog.summarise import ThreadSummary
from devlog.templates import load
from devlog.threads import Thread

LIMIT = 3


class Question(BaseModel):
    """One question for the dev, with the number its thread was listed under."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    thread: int
    text: str


class Questions(BaseModel):
    """The questions the LLM asks about the week."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    questions: tuple[Question, ...]


def propose_questions(
    summarised: Sequence[tuple[Thread, ThreadSummary]], llm: LLMClient
) -> list[tuple[Thread, str]]:
    """Return the LLM's questions about the week, each with the thread it is about.

    The threads are listed by number and a question names its thread by that number. Of more
    than `LIMIT` questions the first `LIMIT` are kept; no question at all is a valid answer.
    Raises `LLMError` when a question names a number that was not listed.
    """
    system = Template(load("questions.prompt.md")).substitute(limit=LIMIT)
    listing = "\n\n".join(
        _listed(number, thread, summary)
        for number, (thread, summary) in enumerate(summarised, start=1)
    )
    asked = llm.complete(system, listing, Questions).questions
    listed = range(1, len(summarised) + 1)
    if unlisted := sorted({question.thread for question in asked} - set(listed)):
        raise LLMError(f"the model asked about threads that were not listed: {unlisted}")
    return [(summarised[question.thread - 1][0], question.text) for question in asked[:LIMIT]]


def _listed(number: int, thread: Thread, summary: ThreadSummary) -> str:
    claims = [f"[{claim.kind}] {claim.text}" for claim in summary.claims]
    return "\n".join([f"Thread {number}", thread_line(thread, summary), *claims])
