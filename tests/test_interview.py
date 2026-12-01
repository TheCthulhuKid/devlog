import pytest
from test_selection import PR, fake, summarised

from devlog.interview import (
    LIMIT,
    Answer,
    Question,
    Questions,
    propose_questions,
    questions_page,
    read_answers,
)
from devlog.llm import LLMError


def asking(*threads: int):
    questions = tuple(Question(thread=number, text=f"Why {number}?") for number in threads)
    return fake(lambda system, prompt, output, tools=(): Questions(questions=questions))


def test_at_most_three_questions_are_asked():
    week = [summarised("shortener", 1)]

    asked = propose_questions(week, asking(*[1] * (LIMIT + 1)))

    assert len(asked) == LIMIT


def test_each_question_names_its_thread():
    week = [summarised("shortener", 1), summarised("billing", 0)]

    asked = propose_questions(week, asking(2))

    assert asked == [(*week[1], "Why 2?")]


def test_a_question_about_an_unlisted_thread_fails():
    week = [summarised("shortener", 1)]

    with pytest.raises(LLMError, match="2"):
        propose_questions(week, asking(1, 2))


def test_questions_are_written_with_an_empty_answer():
    thread, summary = summarised("shortener", 0)

    page = questions_page("2026-W47", [(thread, summary, "Why Redis?")])

    assert page.endswith(f"## Why Redis?\nAbout shortener: Changed.\nThread: {PR}\n\n")


def test_a_question_is_tied_to_an_event_that_is_not_a_note():
    thread, summary = summarised("shortener", 0)
    note = thread.events[0].model_copy(update={"source": "notes", "link": "inbox.md#2026-11-17"})
    noted = thread.model_copy(update={"events": (note, *thread.events)})

    page = questions_page("2026-W47", [(noted, summary, "Why Redis?")])

    assert f"Thread: {PR}\n" in page


def test_answers_are_read_back_with_their_thread_link():
    asked = [(*summarised("shortener", 0), text) for text in ("Why Redis?", "Why a window?")]
    page = questions_page("2026-W47", asked)
    page = page.replace(f"{PR}\n\n", f"{PR}\nIt was one service too many.\n\n", 1)

    assert read_answers(page) == [
        Answer(question="Why Redis?", link=PR, text="It was one service too many."),
        Answer(question="Why a window?", link=PR, text=""),
    ]
