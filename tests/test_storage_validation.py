"""Test additional processed dataset validation."""

import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from chess_analytics.models import Game
from chess_analytics.storage import save_games, load_games


class TestStorageValidation(unittest.TestCase):

    def setUp(self):

        """Prepare a valid processed chess dataset before each test."""

        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "games.parquet"

        # The following creates a valid chess game.

        game = Game(
            white_player="Alice",
            black_player="Bob",
            white_pre_rating=1500,
            black_pre_rating=1600,
            white_post_rating=1508,
            black_post_rating=1592,
            game_rating=1550.0,
            opening="Sicilian Defense",
            time_control="blitz",
            timestamp=datetime(
                2026, 1, 1, tzinfo=timezone.utc
            )
        )

        save_games([game], self.path)

    def test_valid_text(self):

        """Verify that valid text values are accepted."""

        games = load_games(self.path)

        self.assertEqual(games["white_player"].iloc[0], "Alice")
        self.assertEqual(games["opening"].iloc[0], "Sicilian Defense")

    def test_surrounding_whitespace(self):

        """Verify that surrounding whitespace is rejected."""

        table = pq.read_table(self.path)

        # The following defines invalid stored text values.

        cases = [
            ("white_player", " Alice"),
            ("black_player", "Bob "),
            ("opening", " Sicilian Defense ")
        ]

        for name, value in cases:
            with self.subTest(column=name, value=value):

                # The following creates an invalid processed dataset.

                index = table.schema.get_field_index(name)
                field = table.schema.field(index)

                invalid = table.set_column(
                    index, field, pa.array([value], type=field.type)
                )

                pq.write_table(invalid, self.path)

                # The following verifies that invalid text is rejected.
                
                with self.assertRaisesRegex(
                    ValueError, f"Unexpected whitespace in {name}"
                ):
                    load_games(self.path)


if __name__ == "__main__":
    unittest.main()