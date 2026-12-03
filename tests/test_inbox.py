import subprocess
from datetime import date

import pytest

from miskatonic_log.inbox import (
    InboxError,
    note_from_editor,
    note_repo,
    notes_between,
    read_notes,
    write_note,
)

TODAY = date(2026, 11, 27)


def test_a_note_is_added_under_todays_heading(tmp_path):
    inbox = tmp_path / "inbox.md"
    inbox.write_text("## 2026-11-26\n- typed by hand, no newline at the end")

    write_note(inbox, "chose FTS5 over embeddings", TODAY)

    assert inbox.read_text() == (
        "## 2026-11-26\n- typed by hand, no newline at the end\n\n"
        "## 2026-11-27\n- chose FTS5 over embeddings\n"
    )


def test_a_second_note_the_same_day_shares_the_heading(tmp_path):
    inbox = tmp_path / "inbox.md"

    write_note(inbox, "first", TODAY)
    write_note(inbox, "second", TODAY)

    assert inbox.read_text() == "## 2026-11-27\n- first\n- second\n"


def test_a_note_names_its_repo(tmp_path):
    inbox = tmp_path / "inbox.md"

    write_note(inbox, "chose FTS5 over embeddings", TODAY, repo="devlog")

    assert inbox.read_text() == "## 2026-11-27\n- [devlog] chose FTS5 over embeddings\n"


def test_a_note_is_written_with_its_kind(tmp_path):
    inbox = tmp_path / "inbox.md"

    write_note(inbox, "a squash loses the branch", TODAY, repo="devlog", kind="lesson")

    assert inbox.read_text() == "## 2026-11-27\n- [devlog] lesson: a squash loses the branch\n"


def test_a_note_of_several_lines_stays_one_note(tmp_path):
    inbox = tmp_path / "inbox.md"

    write_note(inbox, "chose FTS5\n\nkeyword search is enough\n", TODAY)

    assert inbox.read_text() == "## 2026-11-27\n- chose FTS5\n  keyword search is enough\n"


def test_a_note_belongs_to_the_repo_of_the_folder_it_is_written_in(tmp_path):
    repos = [tmp_path / "devlog", tmp_path / "bake-off"]

    assert note_repo(repos, tmp_path / "bake-off" / "src") == tmp_path / "bake-off"
    assert note_repo(repos, tmp_path) is None


def test_a_repo_that_is_not_configured_is_refused(tmp_path):
    with pytest.raises(ValueError, match="devlgo is not one of your repos"):
        note_repo([tmp_path / "devlog"], tmp_path, given="devlgo")


def test_a_weeks_notes_are_read_in_day_order(tmp_path):
    inbox = tmp_path / "inbox.md"
    inbox.write_text(
        "## 2026-11-25\n- later\n\n## 2026-11-20\n- last week\n\n## 2026-11-23\n- earlier\n"
    )

    notes = notes_between(inbox, [], date(2026, 11, 23), date(2026, 11, 30))

    assert [(note.day.day, note.title) for note in notes] == [(23, "earlier"), (25, "later")]


def test_a_notes_title_has_no_trailing_spaces(tmp_path):
    inbox = tmp_path / "inbox.md"
    inbox.write_text("## 2026-11-24\n- chose FTS5 \t\n")

    [note] = read_notes(inbox, [])

    assert note.title == "chose FTS5"


def test_an_impossible_date_heading_is_reported_with_its_line(tmp_path):
    inbox = tmp_path / "inbox.md"
    inbox.write_text("## 2026-11-24\n- fine\n\n## 2026-13-45\n- lost\n")

    with pytest.raises(InboxError, match="line 4: 2026-13-45 is not a date"):
        read_notes(inbox, [])


def test_an_empty_bullet_is_reported_with_its_line(tmp_path):
    inbox = tmp_path / "inbox.md"

    for empty in ("- ", "-"):
        inbox.write_text(f"## 2026-11-24\n- fine\n{empty}\n")
        with pytest.raises(InboxError, match="line 3: this bullet is empty"):
            read_notes(inbox, [])


def test_no_editor_set_is_refused():
    with pytest.raises(ValueError, match="set VISUAL or EDITOR"):
        note_from_editor(None, lambda command: None)


def test_an_editor_that_ends_with_an_error_is_refused():
    def fail(command):
        raise subprocess.CalledProcessError(1, command)

    with pytest.raises(ValueError, match="no note was added"):
        note_from_editor("vim", fail)
