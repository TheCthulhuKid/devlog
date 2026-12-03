# Changelog

Versions follow [semantic versioning](https://semver.org/); each one is a git tag.

## [Unreleased]

### Changed

- The project is now called MiskatonicLog. The command is `mlog`; `devlog` still works for now.
  The package to install is `miskatonic-log`, and `python -m miskatonic_log` runs the command
  line.
- The config file is now `~/.config/miskatonic-log/config.toml`. A file left at
  `~/.config/devlog/config.toml` is still read while the new one does not exist.
- The working folder in the journal is now `.miskatonic-log/`, no longer `.devlog/`. Rename the
  folder in your journal once (`mv .devlog .miskatonic-log`); the old one is not read.

## [0.5.3] - 2026-12-02

### Changed

- `draft` and `sample` cost less: while Claude reads diffs and files for a thread, the earlier
  turns of that conversation are read from Anthropic's prompt cache. On two sample runs this
  took 13% and 25% off the cost of the input tokens.
- The `tokens:` line also shows what was written to the cache, such as
  `tokens: 412,300 in (118,400 from cache, 131,700 written to it), 96,150 out`. A token read
  from the cache costs a fraction of the input price, a token written to it a little more.

## [0.5.2] - 2026-12-02

### Changed

- A mistake in the setup ends a command with one line that says what to fix, where it used to end
  in a Python traceback:
  - `collect` names the `git` or `gh` command that failed and shows what it printed, such as `gh`
    not being logged in, and names the line of a note in `inbox.md` it cannot read.
  - `draft`, `sample` and `pick` stop before asking Claude anything when `ANTHROPIC_API_KEY` is
    not set, and stop at the first request when the key is rejected.
  - A mistake in the config file is shown as the file, the setting and the problem, without
    Pydantic's validation text.
- Every command now refuses a config whose `notes_paths` names a file or folder that does not
  exist, as it already did for a missing repo. Before, only `collect` failed on it.

## [0.5.1] - 2026-12-02

### Changed

- The Threads section of an entry lists the repo with the most threads first; repos with the same
  number of threads keep the order of their first thread.

### Fixed

- A pull request, issue, review or comment now joins its commits when the repo's folder is named
  differently from its GitHub repository: the GitHub event is named after the folder whose `origin`
  is that repository. A week collected before keeps the old names until it is collected again,
  and its regrouped threads are then summarised again.
- A `#number` in the body of a note file no longer joins the pull requests or issues it mentions
  into one thread. A number in a note's title, such as an inbox note naming `#12`, still does.

## [0.5.0] - 2026-12-01

### Added

- `devlog note --kind lesson "..."` writes what a note is before its text: `decision`, `dead-end`,
  `lesson`, `question` or `next`. The label is plain text (`- [devlog search] lesson: ...`), so
  you can type it by hand too.
- The draft takes a labelled note at its word and files it under that kind. Without a label, a
  note is kept only if it passes the draft's own test of a decision or a lesson.
- `devlog draft` asks up to three questions about the week, where work was reverted, replaced or
  abandoned, or its reason is not recorded, and writes them to `.devlog/<week>/questions.md`.
  The file is written once and never replaced; delete it to have the questions asked again.
- An answer written under a question is used by the next `devlog draft`: it joins its thread, only
  that thread is summarised again, and a statement can cite the answer as `questions.md#1`.
  `draft` prints how many questions are still unanswered.

### Changed

- The summary prompt changed, so drafting a week again asks about every one of its threads again.
- `devlog draft` also exits with status 1 when the questions could not be asked, or when an answer
  is not used because its thread is no longer found. Both are listed in `dropped.md`.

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

[0.5.3]: https://github.com/TheCthulhuKid/miskatonic-log/compare/v0.5.2...v0.5.3
[0.5.2]: https://github.com/TheCthulhuKid/miskatonic-log/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/TheCthulhuKid/miskatonic-log/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/TheCthulhuKid/miskatonic-log/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/TheCthulhuKid/miskatonic-log/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/TheCthulhuKid/miskatonic-log/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/TheCthulhuKid/miskatonic-log/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/TheCthulhuKid/miskatonic-log/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/TheCthulhuKid/miskatonic-log/releases/tag/v0.1.0
