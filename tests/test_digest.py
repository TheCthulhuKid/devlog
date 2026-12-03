from datetime import UTC, datetime
from types import SimpleNamespace

from miskatonic_log.digest import RepoDigest, digest_threads
from miskatonic_log.events import Event
from miskatonic_log.llm import LLMError, Usage
from miskatonic_log.summarise import ThreadSummary
from miskatonic_log.threads import Thread


def summarised(repo: str, number: int) -> tuple[Thread, ThreadSummary]:
    time = datetime(2026, 11, 17, tzinfo=UTC)
    opened = Event(time=time, source="github", repo=repo, title="Opened a PR", body="", link="x")
    thread = Thread(id=f"{repo}-{number}", repo=repo, events=(opened,))
    return thread, ThreadSummary(what_changed=f"Change {number}.", why="Needed.", claims=())


def fake(complete) -> SimpleNamespace:
    return SimpleNamespace(complete=complete, model="fake", usage=Usage())


WEEK = [summarised("shortener", 1), summarised("billing", 2), summarised("shortener", 3)]


def test_a_repo_with_several_threads_gets_one_digest_and_a_single_thread_keeps_its_line():
    def complete(system, prompt, output, tools=()):
        assert "Change 1." in prompt and "Change 3." in prompt
        return RepoDigest(text="Rate limiting\nlanded.")

    lines, report = digest_threads(WEEK, fake(complete))

    digest, single = lines
    assert "shortener" in digest and "Rate limiting landed." in digest
    assert "billing" in single and "Change 2." in single
    assert report == []


def test_a_repo_whose_digest_fails_keeps_its_thread_lines():
    def complete(system, prompt, output, tools=()):
        raise LLMError("the model refused")

    lines, report = digest_threads(WEEK, fake(complete))

    assert "Change 1." in lines[0] and "Change 3." in lines[1]
    [failure] = report
    assert "shortener" in failure and "the model refused" in failure


def test_the_repo_with_the_most_threads_comes_first():
    week = [summarised("billing", 1), summarised("shortener", 2), summarised("shortener", 3)]

    lines, _ = digest_threads(week, fake(lambda *_: RepoDigest(text="Rate limiting landed.")))

    first, second = lines
    assert "shortener" in first and "billing" in second
