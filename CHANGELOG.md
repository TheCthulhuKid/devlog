# Changelog

Versions follow [semantic versioning](https://semver.org/); each one is a git tag.

## [0.4.1] - 2026-11-30

### Changed

- `devlog --help` lists the commands in the order they are used (collect, draft, sample, pick,
  evaluate, stats, note, notes, repos), no longer alphabetically.

### Fixed

- A note's title no longer keeps spaces or tabs typed after its text in the inbox.

## [0.4.0] - 2026-11-30

### Added

- `devlog repos` lists the repos in the config file and marks one whose folder is gone.
- `devlog repos add` adds the repo of the current folder, or of the path given, to the config
  file. A path under your home folder is stored with `~`.
- `devlog repos remove <name>` takes a repo out of the config file, also when its folder is gone.
  Both commands keep the file's comments and layout.

## [0.3.0] - 2026-11-30

### Added

- `devlog notes` prints a week's inbox notes under their day, each with its repo and branch. Its
  default is the current week; `--week` names another.
- `devlog note --edit` opens the editor of `$VISUAL` or `$EDITOR` to write a note of several lines.

### Changed

- An empty bullet in the inbox (`-` with nothing after it) is an error that names its line.
  Before, it was collected as an empty note.

### Fixed

- A date heading in the inbox that is no date (`## 2026-13-45`) is reported with its line.

## [0.2.0] - 2026-11-27

### Added

- `devlog note` writes a note into the inbox from any folder. Run inside one of your repos, it
  records that repo and the branch it is on; `--repo` and `--branch` name others.
- A note that starts with `[repo]` or `[repo branch]` belongs to that repo and joins that
  branch's work in the draft.
- `devlog --version` prints the installed version.
- `python -m devlog` runs the command line.

### Changed

- A commit keeps its branch after its GitHub pull request is merged and the branch is deleted.
  Before, such a commit was read as `main` and grouped by the files it changed, so collecting a
  past week again can now group its work differently.

### Fixed

- Commits are matched by the whole email address, so a similar address no longer counts.
- A pick that is empty or names a claim that was not listed is asked again on the next run, not
  reused.
- A claim or thread line with a line break in it stays on one line of the entry.

## [0.1.0] - 2026-11-26

The first release: `collect`, `draft`, `sample`, `pick`, `stats` and `evaluate`.

[0.3.0]: https://github.com/TheCthulhuKid/devlog/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/TheCthulhuKid/devlog/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/TheCthulhuKid/devlog/releases/tag/v0.1.0
