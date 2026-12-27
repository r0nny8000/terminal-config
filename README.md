# terminal-config

My terminal environment as code: the tools, the fish configuration and the login
shell. `deploy.py` is a [pyinfra](https://pyinfra.com) deploy that makes a machine
match this repo — macOS via Homebrew, Debian via apt.

## What it does

1. Keeps `~/.config/fish` a real directory and links `config.fish`, `conf.d` and
   `functions` inside it into this repo, so editing a function here is live.
   Anything already at those paths is moved aside to `<name>.<timestamp>`.
2. Creates an empty `config.local.fish` if nothing is there — untracked, for
   secrets and machine-specific values. Under `@local`, `fish/config.local.fish`
   and `fish/fish_variables` in this checkout link back to the real files in
   `~/.config/fish`, so every fish config is visible here; both are gitignored.
3. Links `~/.config/foot` into this repo on Linux and `~/.config/ghostty` on
   macOS. On macOS it also removes the old link that the retired
   ghostty-config repo left in Ghostty's Application Support folder.
   On both it links the Herdr app's `settings.json`, `keys.json` and
   `themes/tokyo-night.json`, but only those files: Herdr writes the rest of
   `~/.config/herdr-app` itself. Herdr reads themes only at start: if it was
   already running, restart it with `herdr-app do app.restart`.
4. Installs the tools the fish functions call, from the `TOOLS` table in
   `deploy.py`. On Debian, bandwhich and the 0xProto Nerd Font come from
   their releases and `vcgencmd` only on a Raspberry Pi. On macOS, Ghostty and its font come
   from the `CASKS` list.
5. Installs the Herdr app and herdr-core (`hc`) with Herdr's own installer if
   either is missing: into `~/.local` on Linux, `~/Applications/Herdr.app` on
   macOS. Herdr updates itself after that.
6. Reports the tools no package manager has: claude, pyenv.
7. Lists fish in `/etc/shells` and makes it the login shell.

Re-running completes whatever is missing and touches nothing already in place.

To update bandwhich or the 0xProto font on Debian, bump `BANDWHICH` or
`NERD_FONTS` in `deploy.py` and run again.

## Run

    ./bootstrap.sh --dry     # preview, changes nothing
    ./bootstrap.sh           # apply; shows the changes, then asks

Nothing has to be installed first. On its first run `bootstrap.sh` puts pyinfra
in a virtualenv under `~/.local/share/terminal-config-venv` using Python's own
`venv` — no package manager, no sudo, and nothing added to `PATH`, so it also
works in a shell whose fish config this repo has not linked yet. Debian needs
`python3-venv` present; the script says so if it is missing. To move pyinfra
forward, delete that directory and run again.

A run with nothing to install needs no sudo. One that does — a missing package,
or `/etc/shells` on a fresh machine — asks for the password. `bootstrap.sh`
forces `LC_ALL=C` so that it can: pyinfra decides whether to prompt by matching
sudo's own output against the English `sudo: a password is required`, and under
any other locale it never asks, dropping the host with `could not load fact`
instead.

On macOS, an app or font from `CASKS` that was installed by hand rather than by
Homebrew makes every run fail on it, because Homebrew will not overwrite files
it did not install. Hand it over to Homebrew once, then run again:

    brew install --cask --adopt <cask>    # files identical to the cask's
    brew install --cask --force <cask>    # otherwise: replace them

## Fresh Raspberry Pi OS Lite

Lite, the image without a desktop, is enough: Herdr runs full-screen in cage,
straight on the console. Lite has neither git nor cage; git is installed by hand
and `deploy.py` brings the rest.

Before wiping the old system, back up what this repo does not hold:

- `~/.config/fish/config.local.fish`, `~/.ssh` and `~/.claude`
- other repos, including unpushed commits
- the home directories of other users

Then log in on the new system and run:

    sudo apt update && sudo apt install git
    mkdir -p ~/code/r0nny8000 && cd ~/code/r0nny8000
    git clone https://github.com/r0nny8000/terminal-config.git
    cd terminal-config
    ./bootstrap.sh

HTTPS, because a fresh system has no SSH key for GitHub yet.

1. Log out and back in on the Pi's own console, so fish is the login shell.
2. Type `h` to open Herdr.
3. Install claude and pyenv, which the run only reports as missing.
4. If you reach the Pi remotely, continue with the remote setup below.

If you install cage by hand instead, leave out `--no-install-recommends`: it
skips `mesa-vulkan-drivers`, which Herdr uses.

## Remote setup (optional)

For a Linux machine you reach remotely, such as the Pi. A Mac or a desktop you
work at directly doesn't need it, and a run without the option leaves an
existing setup alone.

    ./bootstrap.sh --data remote=yes

1. Turns on systemd lingering, which keeps your user session running from boot
   to shutdown, logged in or not. Without it, systemd may stop herdr-core and
   its terminals once your last SSH session closes. This needs sudo once.
2. Enables `claude-sessions.service`, which starts herdr-core at boot and
   resumes the Claude sessions that were open in it. herdr-core runs the
   terminals and agents the Herdr app on the iPad or Mac connects to.

The service only knows sessions that Claude's hooks have saved. Add them once
to `~/.claude/settings.json`; the run warns while they are missing:

    "hooks": {
      "SessionStart": [{"hooks": [{"type": "command", "command": "~/.local/bin/claude-sessions save"}]}],
      "SessionEnd": [{"hooks": [{"type": "command", "command": "~/.local/bin/claude-sessions forget"}]}]
    }

To see the sessions from the Claude app without opening Herdr first, also set
`"remoteControlAtStartup": true` there.

- Restored: sessions in a herdr-core terminal with at least one message.
- Not restored: sessions you closed, and sessions outside herdr-core.
- Work that was running at shutdown stops until you send a message.

What was saved is in `~/.local/state/claude-sessions/`. To turn it off:
`systemctl --user disable claude-sessions.service`.

## Verify

    ./bootstrap.sh --dry -vv    # the exact shell commands
    ./bootstrap.sh              # apply, then run it again:
    ./bootstrap.sh              # every operation must no-op
    fish_indent --check fish/**/*.fish
    uv run --with pytest pytest -q

Then open a new terminal and check `l`, `ll`, `c README.md`, `g`, `z`, Ctrl-R,
and that `readlink ~/.config/fish/functions` resolves into this repo.

On the Pi's own screen, log in and type `term`: foot opens full-screen with
24-bit colour, and `colors` shows a smooth gradient.

`h` opens the Herdr app. On the Pi, type it on the Pi's own console, not over
SSH: Herdr opens full-screen in cage at 2x scale, for a 4K screen. The Windows
key is Herdr's `cmd` there, and the keyboard layout is the console's.

## Theme

TokyoNight Night everywhere. Its home for terminals and tools is
[folke/tokyonight.nvim](https://github.com/folke/tokyonight.nvim), a port of
the VS Code theme whose `extras/` folder generates it for each tool.

| Tool    | Colours come from                                     | Kept in this repo                       |
| ------- | ----------------------------------------------------- | --------------------------------------- |
| foot    | Debian's `foot-themes` package                        | one `include=` line in `foot/foot.ini`  |
| Ghostty | its built-in theme, from iTerm2-Color-Schemes         | `theme = TokyoNight Night`              |
| fish    | folke's `extras/fish`, values as of v4.14.1           | 20 hex lines in `fish/config.fish`      |
| Herdr   | Ghostty's built-in theme, copied                      | `herdr-app/themes/tokyo-night.json`     |

Everything that uses the terminal's 16 basic colours, such as fzf, lsd, git,
tig and glow, follows foot's or Ghostty's palette, so none of them needs a
theme of its own. Only tools drawing their own 24-bit colours do: fish here,
Neovim in its own repo through the tokyonight.nvim plugin. btop is left on
its default because it rewrites `btop.conf` on exit, which would dirty a
linked file.

## Layout

    bootstrap.sh  gets pyinfra, then runs deploy.py — the entry point
    deploy.py     the whole installer; the TOOLS table is the part you edit
    fish/         config.fish, conf.d/, functions/ — linked into ~/.config/fish;
                  config.local.fish, fish_variables — untracked links back out
    foot/         foot.ini — linked as ~/.config/foot, Linux only
    ghostty/      config — linked as ~/.config/ghostty, macOS only
    herdr-app/    settings.json, keys.json, themes/ — linked into ~/.config/herdr-app
    remote/       claude-sessions.py and its systemd service — the optional remote setup, Linux only
    tests/        pytest tests for the fish functions and claude-sessions.py
    scripts/      tokyonight-colors.py — prints the palette with each colour's role
    CLAUDE.md     conventions for working in here

Why anything is the way it is: `git log --grep='^Decision:'`.

## Functions

Each except `h` prints its own help with `-h`.

    wifi       per-process Wi-Fi bandwidth, via bandwhich
    cpu        system monitor; --temp for temperature, frequency and throttling
    speedtest  download speed from Hetzner Nuremberg in MB/s and Mbit/s
    signal     every visible Wi-Fi access point as a signal diagram; -t for a table
    h          the Herdr app; full-screen in cage on the Linux console
    play       stream a di.fm channel by name with mpv, or pick one with fzf

:-)
