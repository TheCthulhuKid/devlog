"""Questions about the week: proposed by the LLM, answered in a file, added to their threads."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from string import Template

from pydantic import BaseModel, ConfigDict

from miskatonic_log.entry import thread_line
from miskatonic_log.events import Event
from miskatonic_log.llm import LLMClient, LLMError
from miskatonic_log.summarise import ThreadSummary
from miskatonic_log.templates import load
from miskatonic_log.threads import Thread

LIMIT = 3
QUESTION_NAME = "questions.md"
_HOW_TO_ANSWER = 'Write your answer under each question. "I can\'t remember" is an answer too.'
_QUESTION = "## "
_THREAD = "Thread: "


class QuestionsError(ValueError):
    """The questions file has a question that cannot be read back."""


@dataclass(frozen=True)
class Answer:
    """One question of the questions file: the link of its thread and what is written under it.

    `text` is empty while the question is unanswered.
    """

    question: str
    link: str
    text: str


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
) -> list[tuple[Thread, ThreadSummary, str]]:
    """Return the LLM's questions about the week, each with its thread and that thread's summary.

    The threads are listed by number and a question names its thread by that number. Of more
    than `LIMIT` questions the first `LIMIT` are kept; no question at all is a valid answer.
    Raises `LLMError` when a question names a number that was not listed.
    """
    if not summarised:
        return []
    system = Template(load("questions.prompt.md")).substitute(limit=LIMIT)
    listing = "\n\n".join(
        _listed(number, thread, summary)
        for number, (thread, summary) in enumerate(summarised, start=1)
    )
    asked = llm.complete(system, listing, Questions).questions
    listed = range(1, len(summarised) + 1)
    if unlisted := sorted({question.thread for question in asked} - set(listed)):
        raise LLMError(f"the model asked about threads that were not listed: {unlisted}")
    return [(*summarised[question.thread - 1], question.text) for question in asked[:LIMIT]]


def questions_page(week: str, asked: Sequence[tuple[Thread, ThreadSummary, str]]) -> str:
    """Return the text of the questions file for `week`, with room for an answer under each.

    A question is tied to its thread by the link of the thread's first event that is not a
    note, because the inbox notes of one day share a link.
    """
    blocks = [_block(thread, summary, text) for thread, summary, text in asked]
    return f"# Questions for {week}\n\n{_HOW_TO_ANSWER}\n\n" + "".join(blocks)


def _block(thread: Thread, summary: ThreadSummary, text: str) -> str:
    return (
        f"{_QUESTION}{text}\n"
        f"About {thread.repo or 'notes'}: {summary.what_changed}\n"
        f"{_THREAD}{_link(thread)}\n\n"
    )


def read_answers(page: str) -> list[Answer]:
    """Return the questions of a page written by `questions_page`, each with its answer.

    The answer is everything between a question's `Thread:` line and the next question.
    Raises `QuestionsError` for a question that has no `Thread:` line.
    """
    blocks = re.split(f"^{_QUESTION}", page, flags=re.MULTILINE)[1:]
    return [_answer(block) for block in blocks]


def _answer(block: str) -> Answer:
    question, *lines = block.splitlines()
    marks = [number for number, line in enumerate(lines) if line.startswith(_THREAD)]
    if not marks:
        raise QuestionsError(f"this question has no `{_THREAD.strip()}` line: {question}")
    link = lines[marks[0]].removeprefix(_THREAD).strip()
    return Answer(question, link, "\n".join(lines[marks[0] + 1 :]).strip())


def with_answers(
    threads: Sequence[Thread], answers: Sequence[Answer]
) -> tuple[list[Thread], list[str]]:
    """Return `threads` with each answer added as the last event of its thread, and a report.

    An answer belongs to the one thread that has an event with the answer's link, and can be
    cited by its own link, the file's name and the question's number. A question that is not
    answered adds nothing. An answer whose link no thread holds, or several hold, is left
    out, and the report has a line for it.
    """
    added: dict[str, list[Event]] = {}
    report = []
    for number, answer in enumerate(answers, start=1):
        if not answer.text:
            continue
        holders = [thread for thread in threads if _holds(thread, answer.link)]
        if len(holders) != 1:
            reason = "several threads hold" if holders else "no thread holds"
            report.append(f"- week: answer not used ({reason} {answer.link}): {answer.question}")
            continue
        added.setdefault(holders[0].id, []).append(_event(holders[0], answer, number))
    answered = [
        thread.model_copy(update={"events": (*thread.events, *added.get(thread.id, []))})
        for thread in threads
    ]
    return answered, report


def _holds(thread: Thread, link: str) -> bool:
    return any(event.link == link for event in thread.events)


def _event(thread: Thread, answer: Answer, number: int) -> Event:
    return Event(
        time=thread.events[-1].time,
        source="answer",
        repo=thread.repo,
        title=answer.question,
        body=answer.text,
        link=f"{QUESTION_NAME}#{number}",
    )


def _link(thread: Thread) -> str:
    linked = [event for event in thread.events if event.source != "notes"]
    return (linked or thread.events)[0].link


def _listed(number: int, thread: Thread, summary: ThreadSummary) -> str:
    claims = [f"[{claim.kind}] {claim.text}" for claim in summary.claims]
    return "\n".join([f"Thread {number}", thread_line(thread, summary), *claims])
