# Worktimer

**English** · [Ελληνικά](README.el.md)

A small Linux desktop timer that counts down your work time and your break time, one after the other.

<img src="assets/worktimer.svg" width="96" alt="Worktimer icon">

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
