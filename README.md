# Homebrew pinball

Game software for home-built pinball machines on FAST Pinball hardware and
the Mission Pinball Framework (MPF).

- **Jetsons**: a Spooky Pinball Jetsons (2017) moved from its pinHeck board
  to FAST boards and an LCD, with a new game written from the ground up.
- **Futurama**: a scratch build, later, on the same hardware and the same core.

## Layout

| Folder | What |
|---|---|
| `core/` | Everything every game shares. It never names a game's switch, coil, light or shot. |
| `machines/<game>/` | One game: its devices, its wiring, its modes, shows and assets. |
| `tools/assemble.py` | Lays `core/` and one game over each other into `build/<game>`, the folder MPF runs and the folder that goes on the machine's disk. |
| `tools/dev.py` | Boots a game on this PC with its display window and the dev console (http://localhost:8052): the live playfield, a button and key for every switch, and every event, mode and value as they change. `dev.cmd` runs it for the Jetsons. |
| `tools/run.py` | Assembles a game and runs it, on virtual hardware unless `--real`. |
| `tests/` | Games played on virtual hardware. |
| `docs/research/` | What is known about each machine and its source material. |

Inside a game, `config/devices.yaml` says what is on the playfield by name
and `config/wiring_fast.yaml` says which board pin each name is on. Rewiring
a machine touches the second file only.

## Set up

The site has the wiring plan, the rules chart and these steps with pictures:
https://davidvanderburgh.github.io/homebrew-pinball/

On Windows, double-click `setup.cmd`. It installs Git, Python 3.13 and Godot
with winget if they are missing, then MPF and the display add-on. Then
double-click `dev.cmd` to play the Jetsons with its dev console.

The cartoon clips and sounds are not in this repo. They are in a private one
that `publish-media.cmd` fills and the installed game syncs from at every
start, with a read-only key. Without them the TV screen stays dark and the
game is silent. Everything else works.

The installer for people who only play is on the site. It is built by
`tools/install/build.cmd`, and an installed copy updates itself to the newest
commit on `main` at every start.

By hand (needs Python 3.13, git and Godot 4.7):

```
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python tools\setup_gmc.py
.venv\Scripts\python -m pytest tests -q
.venv\Scripts\python tools\run.py jetsons
```

The last line opens the game's display and plays it on virtual hardware.
Keys stand in for switches (`machines/jetsons/gmc.cfg`): 1 Start, Space
Launch, Left and Right flippers, Esc quits. The dev console (`dev.cmd`)
lists the key for every other switch.

To make or change a screen, open `machines/jetsons` in the Godot editor.
Slides are in `slides/` there and in each mode's own `slides/` folder.
