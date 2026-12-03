"""The user's configuration: which repos, notes and journal MiskatonicLog works with."""

import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import tomlkit
from pydantic import AfterValidator, BaseModel, ConfigDict
from tomlkit import TOMLDocument

DEFAULT_CONFIG_PATH = Path("~/.config/miskatonic-log/config.toml")
OLD_CONFIG_PATH = Path("~/.config/devlog/config.toml")


def default_config_path(new: Path = DEFAULT_CONFIG_PATH, old: Path = OLD_CONFIG_PATH) -> Path:
    """The config file read when none is given: `old` only while `new` does not exist."""
    if old.expanduser().exists() and not new.expanduser().exists():
        return old
    return new


def _existing_directory(path: Path) -> Path:
    if not path.is_dir():
        raise ValueError(f"{path} is not a directory")
    return path.resolve()


def _existing_path(path: Path) -> Path:
    if not path.exists():
        raise ValueError(f"{path} does not exist")
    return path


UserPath = Annotated[Path, AfterValidator(Path.expanduser)]
ExistingDirectory = Annotated[UserPath, AfterValidator(_existing_directory)]
ExistingPath = Annotated[UserPath, AfterValidator(_existing_path)]


class Config(BaseModel):
    """Settings read from the config file. Paths may start with `~`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    github_user: str
    journal: ExistingDirectory
    repos: tuple[ExistingDirectory, ...]
    notes_paths: tuple[ExistingPath, ...] = ()
    ignored_files: tuple[str, ...] = ()
    model: str = "claude-opus-5-5"


def load_config(path: Path) -> Config:
    """Read and validate the TOML config file at `path`."""
    with path.expanduser().open("rb") as file:
        return Config.model_validate(tomllib.load(file))


def listed_repos(path: Path) -> list[Path]:
    """The repos in the config file at `path` as written there. A folder may be gone."""
    return [Path(repo) for repo in _document(path)["repos"]]


def add_repo(path: Path, folder: Path) -> Path:
    """Add the git repo at `folder` to the config file at `path` and return the path written."""
    folder = folder.expanduser().resolve()
    document = _document(path)
    _check_addable(folder, [Path(repo) for repo in document["repos"]])
    written = _with_tilde(folder)
    document["repos"].append(str(written))
    path.expanduser().write_text(tomlkit.dumps(document))
    return written


def remove_repo(path: Path, name: str) -> Path:
    """Take the repo called `name` out of the config file at `path` and return its path.

    `name` is the repo's folder name, or its path when two repos share a name.
    """
    document = _document(path)
    repos = document["repos"]
    matches = [repo for repo in repos if _is_called(repo, name)]
    if not matches:
        raise ValueError(f"{name} is not a repo in {path}")
    if len(matches) > 1:
        raise ValueError(f"{name} names {len(matches)} repos, give the path of one")
    repos.remove(matches[0])
    path.expanduser().write_text(tomlkit.dumps(document))
    return Path(matches[0])


def _document(path: Path) -> TOMLDocument:
    path = path.expanduser()
    if not path.is_file():
        raise ValueError(f"{path} does not exist; the README shows what a config file holds")
    document = tomlkit.parse(path.read_text())
    if "repos" not in document:
        raise ValueError(f"{path} has no repos list")
    return document


def _check_addable(folder: Path, listed: Sequence[Path]) -> None:
    if not (folder / ".git").exists():
        raise ValueError(f"{folder} is not the top folder of a git repo")
    if " " in folder.name or "]" in folder.name:
        raise ValueError(f"{folder.name} holds a space or ], so no note could name this repo")
    for other in listed:
        if other.expanduser().resolve() == folder:
            raise ValueError(f"{folder} is already listed")
        if other.name == folder.name:
            raise ValueError(f"{other} is already listed under the name {folder.name}")


def _with_tilde(folder: Path) -> Path:
    home = Path.home().resolve()
    return Path("~", folder.relative_to(home)) if folder.is_relative_to(home) else folder


def _is_called(repo: str, name: str) -> bool:
    return name == Path(repo).name or Path(name).expanduser() == Path(repo).expanduser()
