# Project Structure Design

## Overview

A Python application with a single operating mode, `game`: create characters,
items and abilities; attack, heal, equip. It runs in a PyQt6 window by default
(`python main.py`) or as a terminal REPL with `python main.py --cli`.

The mode runs inside an interactive shell that provides saving, loading, undo,
step history and HTTP fetching.

## Architectural Layers

```
            ┌────────────────────────────────────────────┐
            │ GUI      PyQt6 window, QtConsole (optional)│
            └───────────────┬────────────────────────────┘
                            │ depends on
            ┌───────────────▼────────────────────────────┐
 main.py →  │ CLI      shell loop, undo history, console │
            └───────────────┬────────────────────────────┘
                            │ depends on
            ┌───────────────▼────────────────────────────┐
            │ Infra    mode workers, persistence, web    │
            └───────────────┬────────────────────────────┘
                            │ depends on
            ┌───────────────▼────────────────────────────┐
            │ Core    domain models                      │
            └────────────────────────────────────────────┘
```

`Core` knows nothing about `Infra`, `CLI` or `GUI`. `GUI` only talks to the shell
through the console interface; the shell and workers are unaware of Qt.
Domain events (`Core/events.py`) let `Core` report what happened without
printing, so formatting stays in `Infra`.

Workers do not import `CLI.Presenter`. `main.py` supplies the `Console` (or `QtConsole`), passes
it to `shell`, and the shell injects it into the active worker (see Key Contracts).

## Components

### Entry point — `main.py`
- `parse_arguments(tokens)` splits argv into positional args and `-flag [value]` options.
- `main()` parses options, creates `DataManager` and `WebWorker`, and defines
  `build(console)`, which returns `shell(CharacterShell, console, data, web, "game")`.
  Unless `--cli` is given it calls `GUI.app.run_gui(build, data)`; otherwise it
  runs `build(Console())` in the terminal. It is the composition root.

### CLI layer
**`Commands.shell`** — the REPL.
- Owns the injected `Console` and hands it to the active worker via `_adopt`
  (on startup, after `load`, and after `undo`), so workers rebuilt through
  `from_dict` still get it.
- Reads a line, tokenises with `shlex`, resolves the command.
- *Meta commands* (mode-independent): `help`, `save`, `load`, `fetch`, `undo`, `history`.
  Stop words: `exit`, `quit`, `stop`.
- *Worker commands* come from `worker.COMMANDS` (a name → bound-method dict).- `load` in game mode can import from the web (SuperHero API) or a local file

**`History`** — undo support and step history.
- `Command` (ABC) → `WorkerCommand`: wraps a worker handler call.
- `Memento`: snapshot of a worker via `to_dict()`, restored via `from_dict()`.
- `WorkerCommand.execute()` snapshots before/after; the command is pushed onto
  `CommandHistory` only if state actually changed (`changed_state`).
- `CommandHistory.labels()` returns the command lines of the recorded steps;
  the `history` meta command prints them numbered, oldest first. Only
  state-changing steps appear, and undone steps are removed.
- Loading a save clears the history.

**`Presenter.Console`** — thin I/O wrapper (`console_log`, `get_str`, `get_int`),
making output replaceable in tests. Used by `shell` and, through it, by workers.

### GUI layer (`GUI/`)
Optional front end, imported lazily by `main.py` so `--cli` needs no PyQt6.

**`app.run_gui(build_shell, data_manager)`** — creates the `QApplication` and a
`QtConsole`, builds the shell with `build_shell(console)`, shows `MainWindow`
and runs the Qt event loop.

**`qt_console.QtConsole`** — Qt implementation of the `Console` interface
(`console_log`, `get_str`, `get_int`), so the shell and workers run unchanged.
- The shell runs in a worker thread (`ShellThread`) and blocks in
  `get_str`/`get_int` on a queue until the window calls `submit()`.
- Output goes back to the window through signals, delivered on the main thread:
  `logged(str)` (output line), `waiting(str)` (shell is asking for input; payload
  is the prompt), `echoed(str)` (a submitted line, shown in the output).
- `MAIN_PROMPT = ">"` is the shell's top-level prompt; any other prompt means a
  sub-dialogue is in progress.
- `close()` unblocks the shell with `EOFError` so the thread can end on exit.

**`window.MainWindow`**
- Left: read-only output (`QPlainTextEdit`, 5000-line cap) and an input row — a
  static prompt label (`>` or the current prompt, outside the input box) next to
  a `QLineEdit`. Enter submits through `QtConsole.submit`.
- Right: saves panel — an editable combo of `*.json` saves found in
  `DataManager.base_dir`, plus Save, Load and Refresh buttons. Save/Load inject
  the `save <name>` / `load local <name>` lines into the shell and are enabled
  only while the shell waits at `MAIN_PROMPT`; the list refreshes then.
- Closing the window calls `console.close()` and waits for the shell thread;
  when the shell exits (`exit`/`quit`), the window closes.

### Core layer
**`character.py`**
- `Character`: name, HP, armor, attack power, inventory (`Item`s), abilities.
  Actions: `attack`, `heal`, `use_ability`, `equip_item`, `remove_item`,
  `learn_ability`, `forget_ability`. Derived stats include item bonuses.
- `Item`: stat bonuses (HP / armor / attack).
- `Ability`: typed (`attack` | `heal`) with power; delegates to a **Strategy**
  (`AbilityEffect` → `AttackEffect`, `HealEffect`) looked up in `EFFECTS`.
- All classes serialise via `to_dict` / `from_dict`.

**`events.py`**
- `EventKind` enum, immutable `CharacterEvent` dataclass, and `EventEmitter`
  (**Observer**: `subscribe` / `unsubscribe` / `emit`).
- `Character` emits events (damage, kill, heal, equip, …) instead of printing.

### Infra layer
**`Data.DataManager`** — saves/loads JSON under
`.local/share/text-character-game/` (`characters/` for
individual characters). Names are validated and `.json` is appended, writes are atomic.
Save file = `{"shell": {"history": [labels]}, "worker": {...}}`. Loaded history is not undoable. 
`savechar <id/name> [file]` / `loadchar <file>` export or
import one character (with items and abilities) (fresh ids; `loadchar` is undoable).

**`Display/characterWorker.CharacterShell`** — game-mode state
(`characters`, `items`, `abilities` keyed by id) and commands:
`create`, `add`, `act`, `ls`. Subscribes to each character's events and prints
them through `characterEvents.format_event` to `self.console`.

**`WebApi/`** — layered HTTP access:
`WebWorker.fetch_json(url)` → `WebCaller.get` (network, `WebCallerError`) →
`WebValidator` (status / empty / JSON errors, all `WebValidationError`).
`SuperheroImporter` maps powerstats to a character save dict
(HP = intelligence + combat + speed, armor = durability, attack = strength).

## Key Contracts

**Worker contract** — any class passed to `shell` must provide:
- `COMMANDS: dict[str, Callable[[list[str]], None]]`
- `to_dict() -> dict` and `@classmethod from_dict(data) -> Self`
- a constructor callable without arguments, with an optional `console` parameter
- a `console` attribute (`console_log`, `get_str`, `get_int`; `Console` or `QtConsole`), assigned by the
  shell via `_adopt`; workers use `self.console` for all input and output

This single protocol powers save/load and undo, and is the
extension point for adding a new mode.

## Data Flow

```
user input ─► (GUI: QLineEdit ─► QtConsole.submit ─► queue) ─► shell._read ─► shlex.split ─► _resolve(command)
                                   │
              meta command? ───────┤──► handler(args)
                                   │
              worker command ──────┴──► WorkerCommand.execute
                                         ├─ Memento(before)
                                         ├─ worker.cmd_*(args) ─► Core model
                                         │        └─ emits CharacterEvent ─► format_event ─► Console
                                         ├─ Memento(after)
                                         └─ push to CommandHistory if state changed
```

## Design Patterns

| Pattern   | Where                                             |
|-----------|---------------------------------------------------|
| Command   | `CLI/History.py` (`WorkerCommand`)                |
| Memento   | `CLI/History.py` (`Memento`)                      |
| Observer  | `Core/events.py` (`EventEmitter`)                 |
| Strategy  | `Core/character.py` (`AbilityEffect` subclasses)  |
| Facade    | `Infra/WebApi/WebWorker.py`                       |
| Adapter  | `GUI/qt_console.py` (`QtConsole` implements the `Console` interface) |
| Dependency injection | `main.py` → `shell`, `WebWorker`; `shell` → worker `console` |