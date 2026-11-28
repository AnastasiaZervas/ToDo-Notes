# Contributing

Thanks for your interest in ToDo Notes. Bug reports, fixes and focused features are welcome.

## Principles

These keep the project small and trustworthy. Changes that go against them are unlikely to be accepted.

- **Local only.** No network access, no accounts, no telemetry.
- **Few dependencies.** The system's GTK 3 and PyGObject, and optionally `notify-send`. No pip packages.
- **Readable text first.** Anything that touches colours or transparency must keep text legible.
- **One file.** `todo_notes.py` stays a single, readable module. Split it only when the size justifies it.

## Development setup

Install the dependencies listed in the [README](README.md#requirements), then:

```sh
git clone https://github.com/AnastasiaZervas/ToDo-Notes.git todo-notes
cd todo-notes
python3 todo_notes.py
```

Use a throw-away data file while developing so you do not touch your real notes:

```sh
TODO_NOTES_DATA=/tmp/dev-notes.json python3 todo_notes.py
```

## Tests and lint

```sh
python3 -m unittest discover -s tests -v   # no display needed
ruff check .                                # optional, the CI runs it
bash -n install.sh                          # shell syntax
```

The tests cover everything that does not need a screen. Please add a test with every change to date
handling, colours, storage, wallpaper detection or CSS generation.

To try the installer without touching your own setup, point `HOME` at a scratch folder:

```sh
HOME=$(mktemp -d) XDG_CONFIG_HOME= XDG_DATA_HOME= XDG_STATE_HOME= bash install.sh --no-start --yes
```

The CI runs the same install, then `todo-notes --version` and `--purge`.

## Manual checklist

The GUI is verified by hand. Before opening a pull request that touches the UI, run the widget on a
throw-away data file and check:

- [ ] A note appears below your application windows and stays there after clicking into it
- [ ] Add, edit, complete, reorder-by-keyboard and delete a task (`×`, panel, `Backspace`)
- [ ] Set a deadline with the presets, the calendar and the time spinners; the chip updates
- [ ] `call mum friday 18:00` in the add field creates the task with a deadline
- [ ] The task panel and the settings panel are not clipped, close with `Esc` and on outside click
- [ ] Drag a note: the blurred background follows it, and the text stays readable on bright and dark areas
- [ ] Change theme, custom colour, accent and opacity; restart; the settings are kept
- [ ] A long task wraps onto several lines; making the note narrower or wider re-wraps it, nothing is cut off
- [ ] Resize a note; restart; the size is kept
- [ ] Two notes at once, and deleting one
- [ ] No traceback in the terminal

## Code style

- Python 3.9+. Follow the existing style: type-free, small functions, a comment for every non-obvious GTK
  behaviour (the `why`, not the `what`).
- Keep UI strings, comments and documentation in English.
- Lines up to 110 characters.
- GTK 3 CSS is not web CSS. Test selectors in a real window, and read
  [the architecture notes](docs/ARCHITECTURE.md) before changing the styling or the windows.

## Commits and pull requests

- One logical change per commit. Write the subject in the imperative mood, at most about 70 characters:
  `Fix deadline chip after midnight`.
- Explain *why* in the body when it is not obvious.
- Update [CHANGELOG.md](CHANGELOG.md) under an `Unreleased` heading, and the docs if behaviour changes.
- Describe how you tested the change, and attach a screenshot for visual changes.

## Reporting bugs

Use the bug report template. The most useful details: distribution and desktop versions, `echo $XDG_SESSION_TYPE`,
the terminal output, and steps to reproduce.

## License

By contributing you agree that your contributions are licensed under the [MIT License](LICENSE).
