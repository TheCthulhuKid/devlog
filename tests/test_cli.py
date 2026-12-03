import io
import subprocess
import tomllib
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from miskatonic_log.cli import main
from miskatonic_log.collectors.notes import InboxCollector
from miskatonic_log.events import Event, read_events, write_events
from miskatonic_log.interview import Questions
from miskatonic_log.llm import LLMAccessError, LLMError, Usage
from miskatonic_log.summarise import Claim, ClaimKind, ThreadSummary

GUESS = Claim(text="Redis would be faster.", kind=ClaimKind.LESSON, evidence=())
SUMMARY = ThreadSummary(what_changed="Added a cache.", why="Slow redirects.", claims=(GUESS,))


def event(source: str, day: int) -> Event:
    time = datetime(2026, 11, day, tzinfo=UTC)
    return Event(time=time, source=source, repo=None, title=f"{source} {day}", body="", link="x")


def collector(*events: Event) -> SimpleNamespace:
    return SimpleNamespace(collect=lambda start, end: list(events))


@pytest.fixture
def config_file(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(f'github_user = "octocat"\njournal = "{tmp_path}"\nrepos = []\n')
    return path


@pytest.fixture
def week_folder(tmp_path):
    folder = tmp_path / ".miskatonic-log" / "2026-W47"
    folder.mkdir(parents=True)
    write_events([event("git", 17)], folder / "events.jsonl")
    return folder


def run(config_file, complete, command: str, *options: str) -> int:
    def answer(system, prompt, output, tools=()):
        if output is Questions:
            return Questions(questions=())
        return complete(system, prompt, output, tools)

    llm = SimpleNamespace(complete=answer, model="fake", usage=Usage(1200, 1000, 340, 150))
    arguments = ["--config", str(config_file), command, "--week", "2026-W47", *options]
    return main(arguments, connect=lambda model: llm)


def draft(config_file, complete, *options: str) -> int:
    return run(config_file, complete, "draft", *options)


@pytest.fixture
def inside_repo(repo, monkeypatch):
    (repo / "src").mkdir()
    monkeypatch.chdir(repo / "src")
    path = repo / "config.toml"
    path.write_text(f'github_user = "octocat"\njournal = "{repo}"\nrepos = ["{repo}"]\n')
    return path


def note(config, *arguments: str, **effects) -> str:
    main(["--config", str(config), "note", *arguments], today=date(2026, 11, 27), **effects)
    return (config.parent / "inbox.md").read_text()


def test_note_written_inside_a_repo_names_that_repo(inside_repo, capsys):
    name = inside_repo.parent.name

    assert f"- [{name} main] chose FTS5" in note(inside_repo, "chose", "FTS5")
    assert f"repo: {name}, branch: main" in capsys.readouterr().out


def test_note_takes_the_branch_given(inside_repo):
    name = inside_repo.parent.name

    assert f"- [{name} search] chose FTS5" in note(inside_repo, "--branch", "search", "chose FTS5")


def test_note_takes_the_kind_given(config_file):
    text = note(config_file, "--kind", "dead-end", "embeddings were too slow")

    assert "- dead end: embeddings were too slow" in text


def test_note_reads_standard_input_when_no_text_is_given(config_file, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("chose FTS5\n"))

    assert "- chose FTS5" in note(config_file)


def test_a_note_written_in_the_editor_is_added(config_file, monkeypatch):
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.setenv("EDITOR", "edit --wait")
    opened = []

    def edit(command):
        opened.append(command[:-1])
        Path(command[-1]).write_text("chose FTS5\n\nkeyword search is enough\n")

    text = note(config_file, "--edit", edit=edit)

    assert opened == [["edit", "--wait"]]
    assert "- chose FTS5\n  keyword search is enough" in text


def test_a_weeks_notes_are_listed_under_their_day(inside_repo, capsys):
    name = inside_repo.parent.name
    (inside_repo.parent / "inbox.md").write_text(
        "## 2026-11-20\n- last week\n\n"
        f"## 2026-11-24\n- [{name} search] chose FTS5\n  it needs no server\n"
    )

    main(["--config", str(inside_repo), "notes"], today=date(2026, 11, 27))

    out = capsys.readouterr().out
    day, listed, further = (out.index(text) for text in ("Tue 2026-11-24", "chose", "it needs"))
    assert day < listed < further
    assert f"[{name} search]" in out and "last week" not in out


def test_a_week_without_notes_says_so(config_file, capsys):
    main(["--config", str(config_file), "notes", "--week", "2026-W47"])

    assert "2026-W47: no notes" in capsys.readouterr().out


def test_repos_lists_each_repo_and_marks_a_missing_folder(tmp_path, capsys):
    (tmp_path / "devlog").mkdir()
    config = tmp_path / "config.toml"
    config.write_text(f'repos = ["{tmp_path}/devlog", "{tmp_path}/kult"]\n')

    main(["--config", str(config), "repos"])

    present, gone = capsys.readouterr().out.splitlines()
    assert f"{tmp_path}/devlog" in present and "missing" not in present
    assert f"{tmp_path}/kult" in gone and "missing" in gone


def test_repos_remove_says_what_was_removed(tmp_path, capsys):
    config = tmp_path / "config.toml"
    config.write_text('repos = ["/gone/kult"]\n')

    assert main(["--config", str(config), "repos", "remove", "kult"]) == 0
    assert "/gone/kult removed" in capsys.readouterr().out


def test_repos_add_takes_the_current_folder_by_default(config_file, repo, monkeypatch, capsys):
    monkeypatch.chdir(repo)

    assert main(["--config", str(config_file), "repos", "add"]) == 0
    assert f"{repo} added" in capsys.readouterr().out
    assert tomllib.loads(config_file.read_text())["repos"] == [str(repo)]


def test_version_prints_the_version_in_pyproject(capsys):
    pyproject = Path(__file__).parents[1] / "pyproject.toml"
    version = tomllib.loads(pyproject.read_text())["project"]["version"]

    with pytest.raises(SystemExit):
        main(["--version"])
    assert version in capsys.readouterr().out


def test_a_config_naming_a_missing_repo_is_refused_in_one_line(tmp_path, capsys):
    config_file = tmp_path / "config.toml"
    config_file.write_text(f'github_user = "octocat"\njournal = "{tmp_path}"\nrepos = ["/gone"]\n')

    with pytest.raises(SystemExit):
        main(["--config", str(config_file), "notes"])
    assert "repos: /gone is not a directory" in capsys.readouterr().err.splitlines()[-1]


def test_a_config_that_is_not_toml_is_refused_with_its_file(config_file, capsys):
    config_file.write_text("journal = \n")

    with pytest.raises(SystemExit):
        main(["--config", str(config_file), "notes"])
    assert str(config_file) in capsys.readouterr().err


def test_collect_writes_all_sources_in_time_order(config_file, tmp_path, capsys):
    collectors = [collector(event("git", 20), event("git", 17)), collector(event("notes", 18))]

    main(
        ["--config", str(config_file), "collect"],
        today=date(2026, 11, 23),
        build=lambda config: collectors,
    )

    events_file = tmp_path / ".miskatonic-log" / "2026-W47" / "events.jsonl"
    assert [e.title for e in read_events(events_file)] == ["git 17", "notes 18", "git 20"]
    out = capsys.readouterr().out
    assert "git: 2" in out and "notes: 1" in out


def test_a_failing_collector_stops_the_run(config_file, tmp_path):
    def fail(start, end):
        raise RuntimeError("gh is not logged in")

    collectors = [collector(event("git", 17)), SimpleNamespace(collect=fail)]

    with pytest.raises(RuntimeError, match="gh is not logged in"):
        main(["--config", str(config_file), "collect"], build=lambda config: collectors)
    assert not (tmp_path / ".miskatonic-log").exists()


def test_collect_reports_a_failed_command_with_its_stderr(config_file, capsys):
    def fail(config):
        raise subprocess.CalledProcessError(1, ["gh", "api", "graphql"], stderr="run gh auth login")

    with pytest.raises(SystemExit):
        main(["--config", str(config_file), "collect"], build=fail)
    assert "run gh auth login" in capsys.readouterr().err


def test_collect_reports_a_broken_inbox_with_its_line(config_file, tmp_path, capsys):
    inbox = tmp_path / "inbox.md"
    inbox.write_text("- a note under no date heading\n")

    with pytest.raises(SystemExit):
        main(
            ["--config", str(config_file), "collect"],
            build=lambda config: [InboxCollector(inbox, [])],
        )
    err = capsys.readouterr().err
    assert str(inbox) in err and "line 1" in err


def test_draft_prints_where_the_entry_is_and_what_was_dropped(
    config_file, week_folder, tmp_path, capsys
):
    status = draft(config_file, lambda system, prompt, output, tools: SUMMARY)

    out = capsys.readouterr().out
    assert status == 0
    assert str(tmp_path / "entries" / "2026-W47.md") in out
    assert "claims dropped: 1" in out


def test_draft_without_an_api_key_asks_no_thread(config_file, week_folder, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    # Whatever else the SDK finds to sign in with, no request of this test leaves the machine.
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")

    with pytest.raises(SystemExit):
        main(["--config", str(config_file), "draft", "--week", "2026-W47"])
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_a_rejected_api_key_ends_draft_with_one_line(config_file, week_folder, capsys):
    def reject(system, prompt, output, tools):
        raise LLMAccessError("the API key was rejected")

    with pytest.raises(SystemExit):
        draft(config_file, reject)
    assert "rejected" in capsys.readouterr().err


def test_draft_overwrite_replaces_an_edited_entry(config_file, week_folder, tmp_path):
    def complete(system, prompt, output, tools):
        return SUMMARY

    draft(config_file, complete)
    entry = tmp_path / "entries" / "2026-W47.md"
    entry.write_text("My own words.")

    with pytest.raises(SystemExit):
        draft(config_file, complete)
    assert draft(config_file, complete, "--overwrite") == 0
    assert entry.read_text() == (week_folder / "draft.md").read_text()


def test_draft_exits_with_1_when_a_thread_failed(config_file, week_folder):
    def refuse(system, prompt, output, tools):
        raise LLMError("the model refused")

    assert draft(config_file, refuse) == 1


def test_draft_shows_progress_apart_from_its_result(config_file, week_folder, capsys):
    draft(config_file, lambda system, prompt, output, tools: SUMMARY)

    printed = capsys.readouterr()
    assert "1/1 threads" in printed.err
    assert "1/1 threads" not in printed.out


def test_sample_prints_the_claims_of_the_chosen_threads(config_file, week_folder, capsys):
    status = run(config_file, lambda system, prompt, output, tools: SUMMARY, "sample", "x")

    out = capsys.readouterr().out
    assert status == 0
    assert "Added a cache." in out and "Redis would be faster." in out
    assert "1,200 in" in out and "150 written" in out


def test_pick_prints_the_kept_claims(config_file, week_folder, capsys):
    backed = SUMMARY.model_copy(update={"claims": (GUESS.model_copy(update={"evidence": ("x",)}),)})

    status = run(config_file, lambda system, prompt, output, tools: backed, "pick", "--again")

    out = capsys.readouterr().out
    assert status == 0
    assert "Redis would be faster." in out
    assert "kept 1 of 1" in out


def test_evaluate_prints_the_links_and_the_counts(config_file, week_folder, tmp_path, capsys):
    (week_folder / "draft.md").write_text("## Decisions\n\n- Chose a sliding window. (`abc1234`)\n")
    (tmp_path / "gold").mkdir()
    (tmp_path / "gold" / "2026-W47.md").write_text("## Decisions\n\n- Drop Redis (def5678)\n")

    status = main(["--config", str(config_file), "evaluate", "--week", "2026-W47"])

    out = capsys.readouterr().out
    assert status == 1
    assert "1 broken" in out and "abc1234: broken" in out
    assert "unmarked 2" in out


def test_stats_prints_each_weeks_edit_rate(config_file, tmp_path, capsys):
    (tmp_path / ".miskatonic-log" / "2026-W47").mkdir(parents=True)
    draft_file = tmp_path / ".miskatonic-log" / "2026-W47" / "draft.md"
    draft_file.write_text("## Decisions\n\n- Use Redis.\n- Cache redirects.\n", encoding="utf-8")
    (tmp_path / "entries").mkdir()
    (tmp_path / "entries" / "2026-W47.md").write_text("## Decisions\n\n- Use Redis.\n")

    assert main(["--config", str(config_file), "stats"]) == 0

    week_row = capsys.readouterr().out.splitlines()[1]
    assert week_row.split() == ["2026-W47", "2", "1", "1", "0", "50%"]
