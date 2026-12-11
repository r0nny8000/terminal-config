---
status: goal-ready
priority: medium
acceptance: bare `v` opens an fzf pick in nvim, proven by tests/test_v.py and `uv run --with pytest pytest -q` with 0 failed
---

# Goal: bare `v` picks a file with fzf

## Goal

Running `v` with no arguments opens fzf and then nvim on the picked file, like
`nvim (fzf)`. Every other call to `v` behaves exactly as today.

## Context

- Repo state: `main`, clean tree, in sync with `origin/main` at ca6e2e8 when
  this goal was written (plus the commit that adds this file).
- Relevant files: `fish/functions/v.fish`, today verbatim:

  ```fish
  function v --description 'Neovim shortcut'
      nvim $argv
  end
  ```

- `tests/test_play.py` is the model for the new test: fake `fzf` and a fake
  player in a tmp bin, PATH set to only that bin, then
  `fish --no-config -c "source <file>; <cmd>"`, with calls logged to `$FAKE_LOG`.
  Its fake fzf exits 130 to simulate a cancel.
- Decisions to respect: b043ccb says fzf colours come from `FZF_DEFAULT_OPTS`
  (set in `fish/conf.d/fzf.fish`), so `v` must not pass `--color`. CLAUDE.md
  commit rules: `type: what changed`, one concern per commit.
- deploy.py links the whole `fish/functions` dir and already has `nvim` and
  `fzf` in `TOOLS`, so no deploy change is needed.
- Verified facts (2026-12-11): `fish_indent --check fish/**/*.fish` passes;
  `uv run --with pytest pytest -q` passes 34 tests, none for `v`;
  `./bootstrap.sh --dry` reports zero changes; fzf 0.75.0 and nvim are
  installed.
- Files left by validation runs: none.

## Acceptance checklist

- [ ] `tests/test_v.py` exists and was run once and failed before `v.fish`
      changed. Proven by that failing pytest output in the transcript.
- [ ] Bare `v` with a picked `notes.md` runs `nvim notes.md`. Proven by a
      test in tests/test_v.py.
- [ ] Bare `v` with a picked `my notes.md` passes it to nvim as one
      argument. Proven by a test in tests/test_v.py.
- [ ] Bare `v` with fzf cancelled (exit 130) never calls nvim, and
      `v` returns non-zero. Proven by a test in tests/test_v.py.
- [ ] `v a.txt b.txt`, `v -R a.txt` and `v +10 a.txt` call nvim with exactly
      those arguments and never call fzf. Proven by a test in tests/test_v.py.
- [ ] Full suite green. Proven by `uv run --with pytest pytest -q` with
      0 failed and at least 34 + the new tests passed.
- [ ] Formatting. Proven by `fish -c 'fish_indent --check fish/**/*.fish; echo $status'` printing 0.
- [ ] Only the intended files changed. Proven by
      `git diff --stat ca6e2e8 HEAD` listing only `fish/functions/v.fish`,
      `tests/test_v.py` and this goal file.
- [ ] Deploy unchanged. Proven by `./bootstrap.sh --dry` reporting zero
      changes.
- [ ] Committed on `main` and pushed. Proven by `git status -sb` showing
      `## main...origin/main` with nothing ahead, and `git status --short` empty.

## Verification

Run, in this order, and show each output in the transcript:
`uv run --with pytest pytest -q` (0 failed);
`fish -c 'fish_indent --check fish/**/*.fish; echo $status'` (0);
`git diff --stat ca6e2e8 HEAD`; `./bootstrap.sh --dry` (zero changes);
`git status -sb` and `git log --oneline -3`.

## Guardrails

- No test is deleted, skipped, or weakened to make a check pass.
- No edits outside `fish/functions/v.fish` and the new `tests/test_v.py`,
  except this goal file (see "When done"). Scratch files go in `/tmp`.
- Keep `v.fish` minimal: no `-h` help, no argparse, no tool probing, no
  `--color` or other fzf options.
- Tests never call the real nvim or fzf; only fakes on PATH.
- Commit on `main` per CLAUDE.md, e.g. `feat: v without arguments picks a file with fzf`,
  then `git push origin main`. Push only after every other check passes. No
  amend, no force push, no other branches.

## Out of scope

- Opening fzf when only flags are given (`v -R`); only zero arguments trigger it.
- Multi-select in fzf, previews, a custom file list or `FZF_DEFAULT_COMMAND`.
- `-h` help and a README `## Functions` entry (README lists only functions with `-h`).
- Any change to deploy.py, conf.d, or other functions.

## Approach hints

- `set -l file (fzf); or return` keeps one list element per line, so a file
  name with spaces stays one argument, and a cancel returns without nvim,
  like play.fish line 48.
- The fake fzf in the test can ignore stdin; run fish with
  `stdin=subprocess.DEVNULL` so nothing blocks.

## When done

Ask the user whether to delete this file. Deleting is fine: it stays in git
history if it was committed.

## Open questions

None

## Condition

```text
Bare `v` (no arguments) opens fzf and runs nvim on the picked file; any other call to `v` runs `nvim $argv` exactly as before. Proven by a new tests/test_v.py that was run and failed once before fish/functions/v.fish changed, and uses only fake fzf and nvim on PATH. It covers: a picked notes.md runs `nvim notes.md`; a picked `my notes.md` reaches nvim as one argument; a cancelled fzf (exit 130) calls no nvim and v returns non-zero; `v a.txt b.txt`, `v -R a.txt` and `v +10 a.txt` pass those exact args to nvim and never call fzf. Also: `uv run --with pytest pytest -q` 0 failed with at least 34 plus the new tests passed; `fish -c 'fish_indent --check fish/**/*.fish; echo $status'` prints 0; `git diff --stat ca6e2e8 HEAD` lists only fish/functions/v.fish, tests/test_v.py and docs/backlog/goal-v-fzf.md; `./bootstrap.sh --dry` reports zero changes; committed on main per CLAUDE.md and pushed, `git status -sb` shows main in sync with origin/main and `git status --short` is empty. Guardrails: no test deleted, skipped or weakened; edits only to v.fish, tests/test_v.py and this goal file; v.fish stays minimal (no -h, argparse, tool probing or fzf options such as --color); tests never call real nvim or fzf; push only after all other checks pass, no amend or force push. Out of scope: fzf on flag-only calls, multi-select, previews, custom file list, -h help, README, deploy.py, conf.d, other functions. Show the output of each check in the transcript. Or stop after 10 turns and report what remains.
```
