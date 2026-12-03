from pathlib import Path

import pytest
from pydantic import ValidationError

from miskatonic_log.config import (
    add_repo,
    default_config_path,
    listed_repos,
    load_config,
    remove_repo,
)


def test_config_with_a_missing_repo_path_is_rejected(tmp_path):
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        f'github_user = "octocat"\njournal = "{tmp_path}"\nrepos = ["{tmp_path}/missing"]\n'
    )

    with pytest.raises(ValidationError, match="missing is not a directory"):
        load_config(config_file)


def test_config_with_a_missing_notes_path_is_rejected(tmp_path):
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        f'github_user = "octocat"\njournal = "{tmp_path}"\nrepos = []\n'
        f'notes_paths = ["{tmp_path}/PLAN.md"]\n'
    )

    with pytest.raises(ValidationError, match="PLAN.md does not exist"):
        load_config(config_file)


def test_the_old_config_file_is_read_until_the_new_one_exists(tmp_path):
    new, old = tmp_path / "miskatonic-log.toml", tmp_path / "devlog.toml"
    old.write_text("")

    assert default_config_path(new, old) == old

    new.write_text("")
    assert default_config_path(new, old) == new


@pytest.fixture
def two_repos(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('repos = ["~/projects/devlog", "/gone/kult"]  # what I work on\n')
    return path


def test_listed_repos_include_one_whose_folder_is_gone(two_repos):
    assert listed_repos(two_repos) == [Path("~/projects/devlog"), Path("/gone/kult")]


def test_removing_a_repo_keeps_the_files_comments(two_repos):
    assert remove_repo(two_repos, "kult") == Path("/gone/kult")

    assert listed_repos(two_repos) == [Path("~/projects/devlog")]
    assert "# what I work on" in two_repos.read_text()


def test_removing_an_unknown_repo_is_refused(two_repos):
    with pytest.raises(ValueError, match="bake-off is not a repo"):
        remove_repo(two_repos, "bake-off")


def test_an_added_repo_under_home_is_stored_with_a_tilde(two_repos, repo, monkeypatch):
    monkeypatch.setenv("HOME", str(repo.parent))

    add_repo(two_repos, repo)

    assert listed_repos(two_repos)[-1] == Path("~", repo.name)


def test_a_folder_that_is_no_git_repo_is_not_added(two_repos, tmp_path):
    with pytest.raises(ValueError, match="not the top folder of a git repo"):
        add_repo(two_repos, tmp_path)


def test_a_repo_already_listed_is_not_added(two_repos, repo):
    add_repo(two_repos, repo)

    with pytest.raises(ValueError, match="already listed"):
        add_repo(two_repos, repo)
