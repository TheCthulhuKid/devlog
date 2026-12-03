# MiskatonicLog

An engineering journal for the things you'd rather not forget.

Turns a week of git history, GitHub activity and notes into an engineering journal entry: what the
week's work was, the decisions made, the dead ends, the lessons and what is still open. Every
statement names the commit, pull request or note behind it, and a statement with no evidence is
left out.

I built it because I find it hard to look back on what I have done and learn from it, especially
when I work with a coding agent.

It is a command-line tool. `mlog collect` gathers the week's events, `mlog draft` asks Claude
to summarise them into an entry, you edit the entry, and `mlog stats` and `mlog evaluate`
measure how good the draft was.

## A sample entry

From the draft of 2026-W46, a week spent on a public repo:

> **Threads**
>
> - **bake-off:** An eval harness landed for comparing the PydanticAI, LangGraph and Anthropic
>   tool-runner implementations on quality, safety, cost and latency under the same run limits,
>   with provenance-stamped results showing which runs compare fairly. […]
>
> **Decisions**
>
> - Bake-off telemetry first kept the run deadline in a pydantic PrivateAttr on RunStats. It was
>   moved to its own ContextVar beside the stats so RunStats stays plain data that loads back from
>   a results file unchanged, and so code running in a copied context can see both.
>   ([47f360f](https://github.com/TheCthulhuKid/bake-off/commit/47f360fb348b1650d99d8e175164eeee646fc061))

The whole week is in [`examples/`](examples/README.md): the draft, the edited entry, the entry
written by hand and the score sheet.

## How good the drafts are

These numbers come from four past weeks, 2026-W43 to 2026-W46. For each one I first wrote an
entry by hand, from memory (the gold entry). Then the week was drafted, the draft was edited, and
its decisions were marked against the gold entry.

### How much of a draft is kept?

The edit rate is the share of a draft's lines that did not survive editing.

| Week | Drafted | Removed | Added | Edit rate |
| --- | ---: | ---: | ---: | ---: |
| 2026-W43 | 3 | 1 | 8 | 33% |
| 2026-W44 | 17 | 4 | 4 | 24% |
| 2026-W45 | 12 | 1 | 6 | 8% |
| 2026-W46 | 6 | 1 | 2 | 17% |
| Together | 38 | 7 | 20 | 18% |

Few lines were removed, but 20 were added to the 38 drafted. The edit rate does not count added
lines, so on its own it flatters the drafts.

### Does the evidence exist?

The drafts cite 29 commits, and all 29 exist in the repos. Of these, 28 are on a remote branch
and one was never pushed, so its link is dead. Links to pull requests are not checked yet.

### Do the drafts find the decisions that mattered?

No.

| Week | Gold decisions | Matched | Missed | Drafted decisions | Wrong | True, but not in gold |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-W43 | 3 | 0 | 3 | 0 | 0 | 0 |
| 2026-W44 | 3 | 0 | 3 | 6 | 0 | 6 |
| 2026-W45 | 3 | 0 | 3 | 4 | 0 | 4 |
| 2026-W46 | 2 | 0 | 2 | 4 | 0 | 4 |
| Together | 11 | 0 | 11 | 14 | 0 | 14 |

None of the 11 decisions in the gold entries is in a draft. The 14 decisions the drafts do hold
were each checked against the commit they cite and are true, so the drafts are accurate about the
wrong things. They record how something was built (a tarball instead of a zip, a `ContextVar` for
a deadline). The gold entries record why the work took a direction (a browser version because a
terminal is unfamiliar to players, a rewrite because the first version was not my own). A commit
shows the first and rarely the second. In 2026-W43, 28 commits in one repo became a single thread
that produced no decision at all.

The measurement has two limits. The gold entries are short, and I wrote them a month later, when
I could hardly recall the dead ends and lessons, so only decisions are scored. And four weeks of
one person's work are a small sample.

Improving this is the first item on the [roadmap](#roadmap).

## Install

MiskatonicLog needs Python 3.14 or later, `git`, and the GitHub CLI (`gh`), logged in. `draft` also
needs an Anthropic API key in the `ANTHROPIC_API_KEY` environment variable; a busy week of about
240 commits costs a few dollars.

I use Claude through the Anthropic API with a key, so that is the only way to sign in that
MiskatonicLog supports, and the only provider. If you need another one, open an issue.

```sh
uv tool install git+https://github.com/TheCthulhuKid/miskatonic-log
```

## Configuration

MiskatonicLog reads `~/.config/miskatonic-log/config.toml`, or the file given with `--config`. While
that file does not exist, a config left at `~/.config/devlog/config.toml` is read instead. Paths may
start with `~`.

```toml
github_user = "octocat"
journal = "~/notes/journal"            # the notes repo entries are written to; must exist
repos = ["~/projects/devlog"]          # git repos to read; each must exist
notes_paths = ["~/projects/devlog/PLAN.md"]  # optional: Markdown files or folders; each must exist
ignored_files = ["*.snap"]             # optional: extra patterns for files to leave out of commits
model = "claude-opus-5-5"              # optional: the Claude model that writes drafts (the default)
```

The `repos` list can also be changed with `mlog repos add` and `mlog repos remove` (see
[repos](#repos)), which keep the file's comments and layout.

Lockfiles, minified files and other generated files are always left out of commits. Claude Code's
memory notes (`~/.claude/projects/*/memory/`) are never read, even inside a `notes_paths` folder.

## Inbox notes

Quick thoughts go in `inbox.md` in the journal folder. Each bullet under a date heading is one note; lines
after a bullet belong to it, also after a blank line. Text under a date before its first bullet is a
note of its own.

A heading that is not a date ends the day above it: text under it is ignored, and a bullet under it
is an error, as is a bullet with no heading above it, so no note is lost. An empty bullet and a date
that does not exist (`## 2026-13-45`) are errors too. Each error names the line.

```markdown
## 2026-11-18
- Caching was a dead end
  Invalidation cost more than it saved.
- Ask about rate limits
- [devlog search] Chose FTS5 over embeddings
- [devlog search] lesson: FTS5 needs a tokenizer setting for code
```

A note that starts with the name of one of your `repos` in square brackets belongs to that repo, and a
second word in the brackets is the branch it was written on: the note then joins that branch's commits
in the draft. Any other bracket is part of the note. `mlog note` writes notes in this format, and
you can always edit the file by hand.

A commit keeps its branch after the branch is merged through a GitHub pull request and deleted, so
the note still joins it. A squash or rebase merge leaves no record of the branch; the note is then
listed as work of its own.

A note can say what it is: `decision:`, `dead end:`, `lesson:`, `question:` or `next:` before its
text, after the brackets if it has them. The draft then takes your word for it and files the note
under that kind, where an unlabelled note is kept only if it passes the draft's own test of a
decision or a lesson.

## Usage

```sh
mlog collect                  # the last complete week (Monday to Sunday)
mlog collect --week 2026-W47  # a given ISO week
mlog draft --week 2026-W47    # write that week's draft entry from its collected events
mlog sample --week 2026-W47 57bfef1 pull/15  # summarise only the threads holding this evidence
mlog sample --week 2026-W47 --again 57bfef1  # ask afresh, to see how much the answers vary
mlog pick --week 2026-W47     # try the selection prompt on that week's claims
mlog pick --week 2026-W47 --again  # ask the pick afresh, to see how much it varies
mlog stats                    # how much of each week's draft you kept
mlog evaluate --week 2026-W45 # check a draft's commits and score it against your gold entry
mlog note "chose FTS5 over embeddings"  # add a note to the inbox, from any folder
mlog note --kind lesson "FTS5 needs a tokenizer setting for code"  # say what the note is
mlog notes                    # this week's inbox notes, day by day
mlog repos                    # the repos MiskatonicLog reads
mlog repos add                # read the repo of the current folder from now on
mlog repos remove kult        # stop reading a repo
mlog --version                # the installed version; CHANGELOG.md lists what each one changed
```

### collect

`collect` reads your commits, your GitHub pull requests, issues, reviews and comments (through the `gh`
command, which must be logged in), your inbox and your note files, and writes them, oldest first, to
`.miskatonic-log/<week>/events.jsonl` in the journal folder. A week runs from Monday 00:00 to the next Monday
00:00 in your local timezone. If any source fails, nothing is written.

A repo is known by its folder name. GitHub activity in a repository that is the `origin` of one of
your `repos` is filed under that folder's name, so a folder named differently from its GitHub
repository is still one repo in the entry. Other GitHub repositories keep GitHub's name.

A note file that git tracks in one of your `repos` is collected from its commits: one event for each
commit of yours that changes it, holding the change. Collecting a past week again finds the same
notes, but an edit is not seen until it is committed. A note file git does not track is collected in
the week it last changed, with its current text; once it is edited again, collecting the earlier
week no longer finds it.

### draft

`draft` groups the week's events into threads of work, asks Claude to summarise each one, and writes the
entry twice in the journal folder: to `.miskatonic-log/<week>/draft.md`, which stays as generated, and to
`entries/<week>.md`, which is yours to edit. Running `draft` again replaces both, unless you have
edited the entry: then it stops before asking Claude anything, and `--overwrite` replaces your edits
with the new draft. It needs the week's `events.jsonl`, so run `collect` first, and an Anthropic API
key in the `ANTHROPIC_API_KEY` environment variable. Each thread is one paid API request, or a few
when the model reads a diff or a file. Four threads are summarised at a time, and a line such as
`12/54 threads summarised` is printed as each one finishes.

Each summary is saved in `.miskatonic-log/<week>/summaries/` as soon as it is made, so running `draft` again only
pays for threads that are new or whose events changed, and a run that stops halfway keeps what it has
done. Changing the summary prompt or the `model` asks for every thread again. Saved summaries are never
deleted; remove the folder to start the week afresh. `draft` ends by printing the tokens the run spent,
such as `tokens: 412,300 in (118,400 from cache, 131,700 written to it), 96,150 out`; a run that reused
every summary spends none. Tokens read from the cache cost a fraction of the input price, tokens written
to it a little more than the input price.

The entry opens with what the week's work was, one line per repo, the repo with the most threads
first. A repo with several threads gets a digest of them, written by one more request per such repo; a
repo with one thread keeps that thread's line. The line of every thread is in `.miskatonic-log/<week>/threads.md`. If a digest fails, the entry lists
that repo's threads instead and the command exits with status 1.

A week's threads claim more than anyone rereads, so when they make more than 20 claims, one more
request asks Claude to pick at most 20 for the entry. It picks by number: the claims are printed as the
thread summaries wrote them. `draft` prints how many were kept, and the rest are in
`.miskatonic-log/<week>/unselected.md`, written as entry lines under their kind so one can be pasted back. If
the pick fails, the draft holds every claim and the command exits with status 1. A pick that
keeps nothing, or a number that was not listed, is not saved, so the next run asks again.

One more request asks Claude for up to three questions about the week: work that was reverted or
replaced, an attempt that was abandoned, a reason the commits do not give. Each names what it is
about and offers a likely reason, so you confirm or correct a guess. They are written to
`.miskatonic-log/<week>/questions.md`, each with its thread and room for your answer, and `draft` prints
how many are unanswered and where the file is. The file is written once: running `draft` again
leaves it alone, so an answer is never lost. Delete it to have the questions asked again, for
example after collecting the week again. A week with nothing to ask gets no file. If the request
fails, the draft is still written and the command exits with status 1.

Write each answer under its question and run `draft` again. An answer joins its thread like a note,
so only the threads you answered are summarised again, and a statement can cite it as
`questions.md#1`: the file and the question's number in it. Anything written under a question
counts as an answer, also "I can't remember". Answer before you edit the entry, because a new
draft does not replace an entry you have edited. An answer whose thread is no longer found, for
example after the week was collected again, is not used: it is listed in `dropped.md` and the
command exits with status 1. Keep each question's `Thread:` line, which says where its answer
belongs; without it `draft`, `sample` and `pick` stop and name the question.

Every statement in the draft names the commit, pull request, note or answer behind it. Evidence on
GitHub is a link; evidence with no web page (a note, an answer, or a commit from a repo with no
GitHub remote) is named in
code style instead. A statement is left out when it cites no evidence, or evidence from outside its own
thread. `draft` prints how many were dropped and lists them in `.miskatonic-log/<week>/dropped.md`. All
three files are rewritten on every run. A thread the model could not summarise is skipped and
listed there too, and the command then exits with status 1.

### sample and pick

`sample` is for trying a change to the summary prompt without paying for the whole week. Give it one
or more pieces of evidence copied from claims, such as a commit hash or part of a link, and it
summarises only the threads that hold them. It prints each thread's line and claims, the threads and
claims `draft` would have left out, and the tokens spent. It writes no draft and no entry. The
summaries it makes are saved with the week's others, so a later `draft` does not pay for them again.
Evidence that no thread holds is an error.

The model does not give the same answer twice, so one run says little about a wording. With
`--again`, `sample` asks every chosen thread afresh instead of reusing its saved summary, and saves
nothing: run it two or three times and compare what is printed. Each run is paid for in full.

`pick` tries the selection prompt on a week's claims: it prints the claims the pick keeps and
how many of each kind, and writes no draft. The threads' saved summaries are reused, so only the
pick is paid for. With `--again` the pick is asked afresh and its answer is not saved, so the same
prompt can be run several times.

### stats

`stats` compares every week's `draft.md` with its entry and prints one row per week, oldest first:

```
week       drafted  kept  removed  added  edit rate
2026-W47        24    21        3      2        12%
```

The edit rate is the share of the draft's lines that are not in the entry: 1 - kept / drafted. Only
non-blank lines under a `## ` heading count, and a line is kept when the same section of the entry
holds it unchanged, so a reworded line counts as one removed and one added. Lines you add do not
move the rate, and neither does the `Nothing this week.` line of an empty section. A week with no
entry is left out. The same numbers, with each section's own, are written to `.miskatonic-log/metrics.jsonl`,
one line per week; the file is rewritten on every run.

### evaluate

`evaluate` compares a week's draft with the entry you wrote for it by hand in
`gold/<week>.md`. It looks up every commit the draft cites in your repos and reports the ones that
are missing or not pushed, and exits with status 1 if one is missing. It also writes
`.miskatonic-log/<week>/scores.md`: each gold decision with the drafted decisions that cite one of its
commits, then the drafted decisions that cite none. Write `matched` or `missed` in the brackets of a
gold decision, and `wrong` or `extra` for a drafted one, and run the command again to see the
counts. The sheet is never replaced; delete it to start again.

### note

`note` adds a note to `inbox.md` under today's date heading, which it adds when the last heading is
another day. It only appends, so nothing you typed is changed. The words after `note` are the note;
with none, it is read from standard input, and every further line stays part of the same note.

For a longer note, `mlog note --edit` opens your editor (`$VISUAL`, else `$EDITOR`, which may hold
arguments, as in `code --wait`) on an empty file; what you save is the note. Nothing is added if you
save nothing, if the editor ends with an error or if neither variable is set.

Run inside one of your `repos`, the note names that repo and the branch it is on (`[devlog search]`),
so `collect` puts it with that branch's work. `--repo` names another of your repos and `--branch`
another branch. Outside every repo the note has neither.

`--kind` writes what the note is before its text: `decision`, `dead-end`, `lesson`, `question` or
`next` (`- [devlog search] dead end: ...`). The label is plain text, so you can type it by hand too.

### notes

`notes` prints the inbox notes of a week under their day, each with its repo and branch, so you can
see what is already noted without opening `inbox.md`. It only reads. Unlike the other commands, its
default is the week today falls in; `--week` names another.

```text
2026-W47
Wed 2026-11-18
  - Caching was a dead end
    Invalidation cost more than it saved.
  - Ask about rate limits
  - [devlog search] Chose FTS5 over embeddings
  - [devlog search] lesson: FTS5 needs a tokenizer setting for code
```

A week with no notes prints `2026-W47: no notes`.

### repos

`repos` lists the repos in the config file, each with its folder name and its path as written
there. A repo whose folder no longer exists is marked, and the command still works; every other
command refuses a config that names a missing folder.

```text
devlog   ~/projects/devlog
kult     ~/projects/kult  (missing)
```

`repos add` adds the repo of the current folder, or of the path given. It takes the repo's top
folder (the one holding `.git`) and stores a path under your home folder with `~`. It refuses a
folder that is not a git repo, a repo that is already listed, a folder name another listed repo
has, and a folder name holding a space or a `]`, which no note could name.

`repos remove <name>` takes a repo out of the list by its folder name. When two repos share a
name, give the path of one. Neither command creates a config file: write it first, as shown under
[Configuration](#configuration).

## Roadmap

Not built yet, in the order planned:

1. Improve from the evaluation. One round of changes aimed at the result above, so that a draft
   gives the reason for a direction and not only the mechanism.
2. Search past entries. `mlog search "channels"` prints the matching passages with their week.
3. Carry open questions forward. A question under "What's open?" appears in the next draft until
   evidence resolves it.
4. A monthly roll-up of the themes and skills practised, each linked to its weekly entries.
5. A weekly schedule: one command for the last complete week, safe to run twice, run by a
   scheduler.

## Development

```sh
uv sync --locked --group dev
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy
```

In a clone, the tool itself runs the same way: `.venv/bin/python -m miskatonic_log collect`.

To have git refuse a commit that fails the Ruff lint or format check, turn on the repo's hook once
per clone:

```sh
git config core.hooksPath .githooks
```

## Licence

[MIT](LICENSE)
