from datetime import UTC, datetime
from pathlib import Path

from miskatonic_log.events import Event, read_events
from miskatonic_log.threads import Thread, group_events

FIXTURES = Path(__file__).parent / "fixtures"
RATE_LIMIT_COMMITS = {
    "feat: count requests per api key",
    "refactor: switch to a sliding window",
    "test: pass the clock into the limiter",
    "feat: answer 429 with retry-after",
}
RUNNER_COMMITS = {
    "feat: add a retrieval-only baseline",
    "fix: score ties as half a win",
    "feat: add a reranking stage",
    "revert: remove the reranking stage",
}
NOTE = "Fixed window lets a burst through at the boundary"


def thread_with(week: str, title: str) -> Thread:
    threads = group_events(read_events(FIXTURES / f"{week}.jsonl"))
    [thread] = [thread for thread in threads if title in {event.title for event in thread.events}]
    return thread


def thread_of(week: str, title: str) -> set[str]:
    return {event.title for event in thread_with(week, title).events}


def test_commits_on_one_branch_form_one_thread():
    thread = thread_of("week_feature_branch", "feat: count requests per api key")

    assert thread >= RATE_LIMIT_COMMITS


def test_pr_and_the_issue_it_references_share_a_thread():
    thread = thread_of("week_feature_branch", "Opened PR #15: Rate limit redirects per API key")

    assert "Opened issue #14: Bots hammer the redirect endpoint" in thread


def test_commits_touching_the_same_files_share_a_thread():
    assert thread_of("week_two_repos", "feat: add a retrieval-only baseline") >= RUNNER_COMMITS


def test_unrelated_note_gets_its_own_thread():
    assert thread_of("week_feature_branch", NOTE) == {NOTE}


def test_unrelated_work_on_main_stays_apart():
    thread = thread_of("week_two_repos", "fix: undo keeps the names typed since")

    assert "feat: fold the initiative tracker" not in thread


def test_shared_files_do_not_join_separate_branches():
    def commit(branch: str) -> Event:
        return Event(
            time=datetime(2026, 11, 17, tzinfo=UTC),
            source="git",
            repo="shortener",
            title=f"docs: describe {branch}",
            body="",
            link=f"shortener@{branch}",
            files=("README.md",),
            branch=branch,
        )

    assert len(group_events([commit("rate-limit"), commit("billing")])) == 2


def test_thread_lists_its_branch_numbers_and_files():
    thread = thread_with("week_feature_branch", "feat: count requests per api key")

    assert thread.branches == ("rate-limit",)
    assert thread.issue_refs == (14, 15)
    assert thread.files == (
        "src/shortener/api.py",
        "src/shortener/limits.py",
        "tests/test_api.py",
        "tests/test_limits.py",
    )


def test_a_number_in_a_note_files_body_joins_no_thread():
    first = Event(
        time=datetime(2026, 11, 17, tzinfo=UTC),
        source="github",
        repo="shortener",
        title="Opened PR #1: Rate limit redirects",
        body="",
        link="shortener#1",
        branch="rate-limit",
    )
    second = first.model_copy(update={"title": "Opened PR #2: Bill per request", "branch": "bills"})
    plan = {"source": "notes", "title": "PLAN.md changed", "body": "Merged in #1 and #2."}
    note = first.model_copy(update={**plan, "branch": "plan"})

    assert len(group_events([first, second, note])) == 3
