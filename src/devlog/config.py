"""The user's configuration: which repos, notes and journal devlog works with."""

import tomllib
from pathlib import Path
from typing import Annotated

import tomlkit
from pydantic import AfterValidator, BaseModel, ConfigDict

DEFAULT_CONFIG_PATH = Path("~/.config/devlog/config.toml")


def _existing_directory(path: Path) -> Path:
    if not path.is_dir():
        raise ValueError(f"{path} is not a directory")
    return path.resolve()


UserPath = Annotated[Path, AfterValidator(Path.expanduser)]
ExistingDirectory = Annotated[UserPath, AfterValidator(_existing_directory)]


class Config(BaseModel):
    """Settings read from the config file. Paths may start with `~`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    github_user: str
    journal: ExistingDirectory
    repos: tuple[ExistingDirectory, ...]
    notes_paths: tuple[UserPath, ...] = ()
    ignored_files: tuple[str, ...] = ()
    model: str = "claude-opus-5-5"


def load_config(path: Path) -> Config:
    """Read and validate the TOML config file at `path`."""
    with path.expanduser().open("rb") as file:
        return Config.model_validate(tomllib.load(file))


def listed_repos(path: Path) -> list[Path]:
    """The repos in the config file at `path` as written there. A folder may be gone."""
    with path.expanduser().open("rb") as file:
        settings = tomllib.load(file)
    if "repos" not in settings:
        raise ValueError(f"{path} has no repos list")
    return [Path(repo) for repo in settings["repos"]]


def remove_repo(path: Path, name: str) -> Path:
    """Take the repo called `name` out of the config file at `path` and return its path.

    `name` is the repo's folder name, or its path when two repos share a name.
    """
    path = path.expanduser()
    document = tomlkit.parse(path.read_text())
    repos = document["repos"]
    matches = [repo for repo in repos if _is_called(repo, name)]
    if not matches:
        raise ValueError(f"{name} is not a repo in {path}")
    if len(matches) > 1:
        raise ValueError(f"{name} names {len(matches)} repos, five the path of one")
    repos.remove(matches[0])
    path.write_text(tomlkit.dumps(document))
    return Path(matches[0])


def _is_called(repo: str, name: str) -> bool:
    return name == Path(repo).name or Path(name).expanduser() == Path(repo).expanduser()
