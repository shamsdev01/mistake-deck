"""Turn mistakes you make while learning Python into practice cards."""

import argparse
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.text import Text


DATA_FILE = Path("mistakes.json")
console = Console()


@dataclass
class MistakeCard:
    """One prompt and the fix you want to remember."""

    prompt: str
    fix: str


def load_cards(path: Path) -> list[MistakeCard]:
    """Read the deck, or start with an empty one on the first run."""
    try:
        with path.open(encoding="utf-8") as file:
            saved_cards = json.load(file)
    except FileNotFoundError:
        return []

    # Read JSON as ordinary Python values, then check the shape before using it.
    if not isinstance(saved_cards, list):
        raise ValueError("The deck must contain a JSON list of cards.")

    cards = []
    for number, item in enumerate(saved_cards, start=1):
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("prompt"), str)
            or not isinstance(item.get("fix"), str)
        ):
            raise ValueError(f"Card {number} must have a text prompt and fix.")
        cards.append(MistakeCard(item["prompt"], item["fix"]))
    return cards


def save_cards(path: Path, cards: list[MistakeCard]) -> None:
    """Turn cards into dictionaries so JSON can store them."""
    saved_cards = [asdict(card) for card in cards]
    json_text = json.dumps(saved_cards, indent=2, ensure_ascii=False)
    path.write_text(json_text + "\n", encoding="utf-8")


def show_cards(cards: list[MistakeCard]) -> None:
    """List prompts without spoiling the fixes."""
    if not cards:
        console.print('No cards yet. Use add "prompt" "fix" to create one.')
        return

    table = Table(title="Mistake Deck")
    table.add_column("#", justify="right")
    table.add_column("Practice prompt")
    for number, card in enumerate(cards, start=1):
        table.add_row(str(number), Text(card.prompt))
    console.print(table)


def practice(cards: list[MistakeCard]) -> None:
    """Pick a random card and wait before revealing its fix."""
    if not cards:
        console.print('No cards yet. Use add "prompt" "fix" to create one.')
        return

    card = random.choice(cards)
    console.print("[bold]Can you fix this?[/bold]")
    console.print(Text(card.prompt))
    try:
        input("Think of the fix, then press Enter to reveal it: ")
    except (EOFError, KeyboardInterrupt):
        console.print("\nPractice cancelled.")
        return

    console.print("[bold green]The fix:[/bold green]")
    console.print(Text(card.fix))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add_command = commands.add_parser("add", help="Save a new mistake card")
    add_command.add_argument("prompt", help="A question about the mistake")
    add_command.add_argument("fix", help="The answer to remember")
    commands.add_parser("list", help="Show saved prompts")
    commands.add_parser("practice", help="Review one random card")
    args = parser.parse_args()

    try:
        cards = load_cards(DATA_FILE)
        if args.command == "add":
            prompt = args.prompt.strip()
            fix = args.fix.strip()
            if not prompt or not fix:
                raise ValueError("Both the prompt and the fix must contain text.")
            cards.append(MistakeCard(prompt, fix))
            save_cards(DATA_FILE, cards)
            console.print("[green]Card saved.[/green]")
        elif args.command == "list":
            show_cards(cards)
        else:
            practice(cards)
    except json.JSONDecodeError:
        console.print("[red]mistakes.json is not valid JSON.[/red] Fix it before trying again.")
        return 1
    except (OSError, ValueError) as error:
        console.print(Text(f"Error: {error}", style="red"))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
