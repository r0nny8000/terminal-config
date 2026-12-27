---
status: goal-ready
priority: medium
due: none
acceptance: herdr-app is installed and configured by deploy.py on the Pi and the Mac and starts with h; pytest passes and a second ./bootstrap.sh -y reports zero changes
---

# Goal: herdr-app on the Pi and the Mac, started with h

## Goal

`deploy.py` installs herdr-app on both systems with Herdr's official installer
and links the repo's existing config, and the fish function `h` opens it: on
the Pi full-screen in cage, sharp at 4K with 2x scaling, on the Mac as an app.

## Context

- Repo state: `main`, clean, last commit 5213b2d.
- Relevant files: `deploy.py` (`TOOLS`, the `if darwin:` block that links
  `herdr-app/`, the herdr-core step in the `remote=yes` block),
  `fish/functions/term.fish` (cage and keyboard setup), `herdr-app/`,
  `tests/test_v.py` (how fish functions are tested with fake programs),
  `remote/claude-sessions.py` (needs `~/.local/bin/hc`), `README.md`.
- Decisions to respect: CLAUDE.md; ADR 0002 (pinned releases), 0004 and 0005.
  herdr-app stays unpinned for the reason 0004 and 0005 give for herdr-core:
  Herdr updates itself.
- User decisions: same installer, `settings.json`, `keys.json` and theme on
  both systems; real run on this Pi allowed; commit on `main`, no push.

Verified on the Pi on 2026-12-27 with herdr-app 0.1.21 and herdr-core 0.1.23:

- `https://releases.herdr.dev/app/install.sh`, run in an empty home, installs
  `~/.local/share/herdr-app/`, `~/.local/bin/herdr-app`, and herdr-core with
  `hc` in `~/.local/bin`. An existing herdr-core is left alone. If only the
  herdr-core part fails, the script prints a message and still exits 0.
- By reading the script, not run: on a Mac the app goes to
  `~/Applications/Herdr.app`, with the same `~/.local/bin/herdr-app` link.
- So the separate herdr-core step is redundant, provided the app step runs
  when either `herdr-app` or `herdr-core` is missing, runs before the
  `remote=yes` block, and fails if herdr-core is missing afterwards.
- herdr-app runs in cage 0.3.1 on the Pi's GPU (Vulkan, V3D).
  `wlr-randr --output <name> --scale 2` inside cage keeps the 3840x2160 mode
  and gives sharp text at a 1920x1080 layout.
- wlr-randr is installed here but is not in `TOOLS`.
- With the repo's `keys.json`, Super+T opens a tab and Super+ü switches the
  space: Herdr on Linux treats Super (the Windows key) as `cmd`.
- `/etc/default/keyboard` sets `XKBOPTIONS="compose:lwin"`, which takes the
  Super role from the left Windows key. `h` must not pass that option on.
- `HERDR_TELEMETRY=0` and `HERDR_APP_NO_UPDATE=1` switch off telemetry and
  updates for one run.
- Baseline: 42 tests pass and the dry run finishes.
- Files left by validation runs: none.

## Acceptance checklist

- [ ] One step in `deploy.py` runs the official installer on Linux and macOS,
      only when herdr-app or herdr-core is missing, and fails if herdr-core is
      missing afterwards — proven by `git diff 5213b2d -- deploy.py`
- [ ] The separate herdr-core install is gone — proven by
      `grep -c 'core/install.sh' deploy.py` printing 0
- [ ] `settings.json`, `keys.json` and `themes/tokyo-night.json` are linked on
      Linux too — proven by `readlink -f` on the three files in
      `~/.config/herdr-app` resolving into this repo
- [ ] `wlr-randr` is a Debian-only row in `TOOLS` — proven by
      `grep wlr-randr deploy.py`
- [ ] `h` has tests with fake programs: on Linux it starts herdr-app in cage
      with the German layout, without `compose:lwin`, after setting scale 2 on
      the output wlr-randr names; on Darwin it opens the app without cage —
      proven by `uv run --with pytest pytest -q` exiting 0 with more than 42
      passed
- [ ] `h` works for real — proven by the headless check under Verification
      printing `3840x2160`, or the headless default mode, and
      `Scale: 2.000000`, with herdr-app running
- [ ] README covers installing, linking and `h`, and no longer says macOS only
      — proven by `git diff 5213b2d -- README.md`
- [ ] ADR 0006 exists with the content below, and 0004 and 0005 each get only
      an "Amended by: 0006" line — proven by `git diff 5213b2d -- docs/adr`
- [ ] Applied on this Pi — proven by `./bootstrap.sh -y` succeeding, then a
      second `./bootstrap.sh -y` reporting zero changes, and
      `./bootstrap.sh --dry --data remote=yes` finishing without errors

ADR 0006, agreed content:

- Decision: `deploy.py` installs herdr-app with Herdr's own installer on every
  machine, unpinned, and relies on it for herdr-core. The config is linked on
  both systems. `h` starts the app, on Linux in cage at 2x scale.
- Amends 0004 (the Pi had only herdr-core, config linked on macOS only) and
  0005 (herdr-core installed only with `remote=yes`). Lingering and the boot
  service stay behind `remote=yes`.
- Ruled out: the Homebrew cask (installs to `/Applications`, and Herdr
  recommends turning its own updates off there); a separate Linux `keys.json`
  (two files to maintain); Herdr's `zoom` setting (shared with the Mac).

## Verification

Show the output of every command in the transcript:

1. `uv run --with pytest pytest -q` exits 0.
2. `fish -c 'fish_indent --check fish/**/*.fish'` exits 0.
3. `./bootstrap.sh -y` twice; the second run reports zero changes.
4. Headless check: run the real `h` with `WLR_BACKENDS=headless`,
   `WLR_LIBINPUT_NO_DEVICES=1`, `HERDR_TELEMETRY=0`, `HERDR_APP_NO_UPDATE=1`
   and a temporary `HOME` and `XDG_RUNTIME_DIR` (mode 700), under a `timeout`
   and without inherited `HC_*` variables. While it runs, call `wlr-randr`
   against its Wayland socket and show the herdr-app process. Then stop only
   the processes this check started, including its own herdr-core.

## Guardrails

- No test is deleted, skipped, or weakened to make a check pass.
- The running herdr-core, its terminals and `claude-sessions.service` are not
  stopped, restarted or updated.
- Edits only in `deploy.py`, `fish/functions/h.fish`, `tests/`, `README.md` and
  `docs/adr/`, except this goal file (see "When done").
- `term.fish`, `herdr-app/*` and `/etc/default/keyboard` stay unchanged.
- Commits on `main` following CLAUDE.md, one concern each. No push.

## Out of scope

- Testing on the Mac and on the Pi's real screen: the user does both.
- Removing or detecting a Herdr copy in `/Applications`.
- Starting Herdr at boot or login, and changing `term`.

## Approach hints

- `h` on the Mac: `open ~/Applications/Herdr.app` returns the prompt at once.
- `h` on Linux: cage runs a small `sh -c` that reads the output name from
  `wlr-randr`, sets the scale, then `exec`s herdr-app.
- README: say that `h` is started from the Pi's own console, not over SSH.

## When done

Tell the user what to test after pushing: `./bootstrap.sh` and `h` on the Mac;
`h` on the Pi's console with left Windows+T, ä and ü, mouse, and copy and
paste. Then ask whether to delete this file. Deleting is fine: it stays in git
history if it was committed.

## Open questions

None

## Condition

```text
Read docs/backlog/goal-herdr-app.md first. Done when herdr-app is installed and configured by deploy.py on Linux and macOS and starts with the fish function h, as shown by `uv run --with pytest pytest -q` exiting 0 with more than 42 passed and a second `./bootstrap.sh -y` on this Pi reporting zero changes. Also required:
- one deploy.py step runs https://releases.herdr.dev/app/install.sh on both systems, only when herdr-app or herdr-core is missing, and fails if herdr-core is missing afterwards; `grep -c 'core/install.sh' deploy.py` prints 0
- `readlink -f` shows settings.json, keys.json and themes/tokyo-night.json in ~/.config/herdr-app resolving into this repo
- wlr-randr is a Debian-only row in TOOLS
- tests with fake programs prove h: on Linux cage, German layout, no compose:lwin, scale 2, herdr-app; on Darwin it opens the app without cage
- the headless check from the file shows herdr-app running and wlr-randr printing Scale: 2.000000
- `fish -c 'fish_indent --check fish/**/*.fish'` exits 0 and `./bootstrap.sh --dry --data remote=yes` finishes without errors
- README is updated, ADR 0006 has the content agreed in the file, ADRs 0004 and 0005 gain only an "Amended by: 0006" line
- the work is committed on main, `git status --short` is empty
Guardrails: no test deleted, skipped or weakened; the running herdr-core, its terminals and claude-sessions.service are not stopped, restarted or updated; edits only in deploy.py, fish/functions/h.fish, tests/, README.md, docs/adr/ and the goal file; term.fish, herdr-app/* and /etc/default/keyboard unchanged; no push.
Out of scope: testing on the Mac or the real screen, copies in /Applications, autostart, changing term.
Show the output of each check in the transcript. Or stop after 25 turns and report what remains.
```
