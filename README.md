# Worktimer

**English** · [Ελληνικά](README.el.md)

A small Linux desktop timer that counts down your work time and your break time, one after the other.

<img src="assets/worktimer.svg" width="96" alt="Worktimer icon">

| Ready | Work | Break |
|:---:|:---:|:---:|
| <img src="docs/screenshots/idle-en.png" width="260" alt="Ready to start"> | <img src="docs/screenshots/work-en.png" width="260" alt="Work phase, round 2 of 4"> | <img src="docs/screenshots/break-en.png" width="260" alt="Break phase, round 3 of 4"> |
| Set the times and press Start | Red while you work | Green during the break |

Greek interface: see [README.el.md](README.el.md#στιγμιότυπα).

- Custom work and break length (minutes) and number of rounds (`0` = run forever)
- Start / pause, skip to the next phase, reset
- Sound and desktop notification when a phase ends; the window comes to the front
- Small fixed-size window (no resize, no maximize)
- Interface in English and Greek: picked from your system language, switch with the `EL` / `EN` button at the top right
- Settings are remembered in `~/.config/worktimer/config.json`
- Keys: `Space` start / pause, `Esc` reset
- Pure Python + Tkinter, no runtime dependencies

## Run from source

```bash
sudo apt install python3-tk   # if Tkinter is missing
python3 -m worktimer
```

## Build and install (Linux)

```bash
./build.sh      # creates dist/worktimer (single executable, PyInstaller)
./install.sh    # ~/.local/bin/worktimer + menu entry + icon
./uninstall.sh  # removes them (settings stay)
```

`build.sh` needs `python3-venv`. Sound uses `paplay` and notifications use `notify-send` when they are present.

## License

MIT, see [LICENSE](LICENSE) ([Greek translation](LICENSE.el.md), for information only).
