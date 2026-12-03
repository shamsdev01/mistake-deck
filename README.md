# Mistake Deck

A command line tool that turns the mistakes you make while learning Python into
flashcards, then quizzes you on them.

You write down what went wrong and the fix you want to remember. The tool keeps
the answers hidden until you try to recall them, which is the part that actually
makes the lesson stick.

```text
$ python mistake_deck.py practice
Can you fix this?
Why does my list change when I reassign it?
Think of the fix, then press Enter to reveal it:
The fix:
z = x makes both names point at the same list; use x.copy() for a new one.
```

## Setup

Once, inside this folder:

```bash
python3 -m venv .venv           # a private Python for this project
source .venv/bin/activate       # use it (Windows: .venv\Scripts\activate)
pip install -r requirements.txt # the one outside library: rich
```

Every later session starts with `source .venv/bin/activate`.

## Use it

```bash
python mistake_deck.py add "Why is my function returning None?" "A function with no return statement returns None."
python mistake_deck.py list
python mistake_deck.py practice
```

Cards live in `mistakes.json`, next to the script. It is plain text, so you can
read it, and it is in `.gitignore` because it is your personal study notes.

## Where the course requirements live

| Requirement | In the code | What it means |
| --- | --- | --- |
| Classes | `@dataclass class MistakeCard` | A dataclass writes `__init__`, `__eq__` and `__repr__` for you. Two fields, one object. |
| File I/O | `load_cards()` and `save_cards()` | `Path.open()` reads the file, `Path.write_text()` writes it. No database, no server. |
| Error handling | `try` / `except` in `main()` | Bad JSON, missing file and empty input each get a readable message and a non-zero exit code. |
| External library | `from rich...` | `rich` draws the table and the colours. Installed with pip, listed in `requirements.txt`. |

## The ideas in the code, in reading order

1. **`@dataclass`** (top of the file) is a class with almost no typing. Instead of
   writing `def __init__(self, prompt, fix)`, you list the fields and Python
   builds the rest.
2. **`Path`** is the modern way to name a file. `Path("mistakes.json")` is a path
   object; `.open()` and `.write_text()` are its methods. Prefer it over joining
   strings with `/`.
3. **`load_cards()`** reads JSON, which arrives as ordinary Python values (lists,
   dicts, strings, numbers). JSON has no idea what a `MistakeCard` is, so the
   function checks the shape and then builds the objects. That check is the
   reason a corrupted file gives you a message instead of a crash halfway
   through your deck.
4. **`save_cards()`** goes the other way. `asdict()` turns each card into a dict
   JSON can store, and `indent=2` keeps the file human readable.
5. **`argparse`** at the bottom of `main()` reads what you typed after the script
   name. `add_subparsers()` creates the `add`, `list` and `practice` commands, and
   `required=True` means running the script with no command prints help instead
   of doing nothing.
6. **`try` / `except`** wraps the whole body of `main()`. One place catches the
   problems that can happen anywhere: a broken file, a disk error, an empty
   argument. `return 1` tells the shell it failed, which is how a CLI reports a
   problem to a script that called it.
7. **`Text(...)`** inside the `rich` calls matters. Without it, rich treats text
   like `[bold]` in your card as formatting. `Text()` says: print these
   characters exactly.
8. **`if __name__ == "__main__":`** lets the file run as a script and also be
   imported by `test_mistake_deck.py` without running the CLI.

## Check it

```bash
python -m unittest -v
```

Three tests: a deck survives save and load, a missing file means an empty deck,
and a file with the wrong shape is rejected.

## Ideas for extending it

- `practice 5` to review five random cards instead of one.
- `delete 2` to remove a card by its number from `list`.
- A `--deck` option so you keep separate files for separate topics.
- `mistake_deck.py stats` showing how many cards you have.

## If something breaks

| Message | Fix |
| --- | --- |
| `No module named rich` | The virtual environment is not active. Run `source .venv/bin/activate`. |
| `mistakes.json is not valid JSON.` | Open the file and check the brackets and commas, or delete it to start over. |
| `Both the prompt and the fix must contain text.` | You passed an empty string. Give both arguments real text. |
