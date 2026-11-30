from pathlib import Path

import pytest
from pydantic import ValidationError

from devlog.config import listed_repos, load_config, remove_repo


def test_config_with_a_missing_repo_path_is_rejected(tmp_path):
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        f'github_user = "octocat"\njournal = "{tmp_path}"\nrepos = ["{tmp_path}/missing"]\n'
    )

    with pytest.raises(ValidationError, match="missing is not a directory"):
        load_config(config_file)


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
