"""The `repos` command: the config file's list of repos, shown and changed."""

import argparse
from pathlib import Path

from miskatonic_log.cli.context import Context
from miskatonic_log.config import add_repo, listed_repos, remove_repo


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `repos` and its `add` and `remove` actions to the command line."""
    repos = commands.add_parser("repos", help="list, add or remove the repos MiskatonicLog reads")
    repos.set_defaults(run=_repos)
    actions = repos.add_subparsers(dest="action")
    add = actions.add_parser("add", help="read a repo from now on")
    add.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=Path("."),
        help="the repo's top folder (default: the current folder)",
    )
    remove = actions.add_parser("remove", help="stop reading a repo")
    remove.add_argument("name", help="its folder name, or its path when two repos share a name")


def _repos(context: Context) -> int:
    args = context.args
    try:
        if args.action == "add":
            return _add_repo(args.config, args.path)
        if args.action == "remove":
            return _remove_repo(args.config, args.name)
        return _list_repos(args.config)
    except (OSError, ValueError) as error:
        context.parser.error(str(error))


def _list_repos(path: Path) -> int:
    repos = listed_repos(path)
    if not repos:
        print(f"no repos in {path}")
        return 0
    width = max(len(repo.name) for repo in repos)
    for repo in repos:
        missing = "" if repo.expanduser().is_dir() else "  (missing)"
        print(f"{repo.name:<{width}}   {repo}{missing}")
    return 0


def _add_repo(path: Path, folder: Path) -> int:
    print(f"{add_repo(path, folder)} added to {path}")
    return 0


def _remove_repo(path: Path, name: str) -> int:
    print(f"{remove_repo(path, name)} removed from {path}")
    return 0
