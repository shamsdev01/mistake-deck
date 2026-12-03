"""Checks that a deck survives a save and load round trip."""

import tempfile
import unittest
from pathlib import Path

from mistake_deck import MistakeCard, load_cards, save_cards


class DeckTests(unittest.TestCase):
    def test_cards_come_back_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "deck.json"
            original = [MistakeCard("What is a str?", "Text between quotes.")]
            save_cards(path, original)
            self.assertEqual(load_cards(path), original)

    def test_missing_file_starts_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(load_cards(Path(folder) / "deck.json"), [])

    def test_a_file_that_is_not_a_list_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "deck.json"
            path.write_text('{"prompt": "x", "fix": "y"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_cards(path)


if __name__ == "__main__":
    unittest.main()
