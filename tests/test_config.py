from pathlib import Path

import pytest
from pydantic import ValidationError

from devlog.config import listed_repos, load_config


def test_config_with_a_missing_repo_path_is_rejected(tmp_path):
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        f'github_user = "octocat"\njournal = "{tmp_path}"\nrepos = ["{tmp_path}/missing"]\n'
    )

    with pytest.raises(ValidationError, match="missing is not a directory"):
        load_config(config_file)


def test_listed_repos_include_one_whose_folder_is_gone(tmp_path):
    config_file = tmp_path / "config.toml"
    config_file.write_text('repos = ["~/projects/devlog", "/gone/kult"]\n')

    assert listed_repos(config_file) == [Path("~/projects/devlog"), Path("/gone/kult")]
