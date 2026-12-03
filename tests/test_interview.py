import pytest
from test_selection import PR, fake, summarised

from miskatonic_log.interview import (
    LIMIT,
    Answer,
    Question,
    Questions,
    QuestionsError,
    propose_questions,
    questions_page,
    read_answers,
    with_answers,
)
from miskatonic_log.llm import LLMError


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


def test_a_question_without_its_thread_line_is_an_error():
    with pytest.raises(QuestionsError, match="Why Redis"):
        read_answers("## Why Redis?\nIt was one service too many.\n")


def test_an_answer_becomes_the_last_event_of_its_thread():
    thread, _ = summarised("shortener", 0)
    answers = [Answer("Why a window?", PR, ""), Answer("Why Redis?", PR, "One service too many.")]

    [answered], report = with_answers([thread], answers)

    last = answered.events[-1]
    assert len(answered.events) == 2
    assert (last.source, last.title, last.body) == ("answer", "Why Redis?", "One service too many.")
    assert last.link == "questions.md#2"
    assert report == []


def test_an_answer_whose_thread_is_not_found_is_reported():
    thread, _ = summarised("shortener", 0)
    lost = Answer("Why Redis?", "inbox.md#2026-11-30", "One service too many.")

    threads, report = with_answers([thread], [lost])

    assert threads == [thread]
    assert "Why Redis?" in report[0]
