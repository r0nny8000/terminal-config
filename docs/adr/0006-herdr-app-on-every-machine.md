# 6. The Herdr app on every machine, installed by deploy.py

Status: accepted
Date: 2026-12-27
Amends: 0004 (the Pi had only herdr-core, config linked on macOS only),
0005 (herdr-core installed only with `remote=yes`)

## Context

The Pi has a 4K screen of its own, and the Herdr app also runs on Linux.
Until now the Pi had only herdr-core, and `deploy.py` installed the app on
neither machine.

Checked on the Pi with herdr-app 0.1.21 and herdr-core 0.1.23:

- Herdr's installer puts the app and herdr-core under `~/.local` and leaves an
  existing herdr-core alone. If only the herdr-core part fails, it still
  exits 0.
- On a Mac, by reading the script, the app goes to `~/Applications/Herdr.app`.
- The app runs in cage on the Pi's GPU. cage has no scale option, but
  `wlr-randr --scale 2` inside it gives sharp text at 4K.
- Herdr on Linux treats Super, the Windows key, as `cmd`, so the repo's
  `keys.json` works on both systems. The console's `compose:lwin` option takes
  that role from the left Windows key.

## Decision

`deploy.py` installs the Herdr app with Herdr's own installer on every
machine, when the app or herdr-core is missing, and relies on it for
herdr-core. Neither is pinned, because Herdr updates itself. The run fails if
herdr-core is missing afterwards.

`settings.json`, `keys.json` and `themes/tokyo-night.json` are linked on both
systems.

The fish function `h` starts the app: on macOS as an app, on Linux in cage at
2x scale and without `compose:lwin`.

Lingering and the boot service stay behind `remote=yes`.

## Alternatives

| Alternative                     | Why not                                                                                    |
| ------------------------------- | ------------------------------------------------------------------------------------------ |
| The Homebrew cask on macOS      | Installs to `/Applications`, and Herdr recommends turning its own updates off there        |
| A separate `keys.json` on Linux | Two files to maintain                                                                      |
| Herdr's `zoom` setting for 4K   | `settings.json` is shared with the Mac, which would be zoomed too                          |

## Consequences

- A Linux machine set up without `remote=yes` now gets herdr-core too.
- ADR 0002's pinning still holds for bandwhich and the Nerd Font.
