"""
The following module verifies the similarity metrics used
to compare chess players.
"""

import math
import unittest

import pandas as pd
from pandas.testing import assert_frame_equal

from chess_analytics.similarity import (
    time_format_percentages,
    time_format_distances
)

from chess_analytics.similarity import (
    black_opening_preferences,
    black_opening_distances
)

# The following class verifies time-format similarity.

class TimeFormatSimilarityTests(unittest.TestCase):

    """Verifies time-format percentages and Euclidean distances."""

    # The following method prepares a small dataset for testing.

    def setUp(self):

        """
        Prepares games containing both player colours, repeated
        players and different time controls.
        """

        self.games = pd.DataFrame({
            "white_player": ["Alice", "Cara", "Bob", "Alice", "Dan"],
            "black_player": ["Bob", "Alice", "Cara", "Dan", "Alice"],
            "time_control": ["bullet", "blitz", "rapid", "bullet", "blitz"]
        }, index=[7, 7, 1, 3, 3])

    # The following test verifies the time-format percentages.

    def test_percentages(self):

        """Verifies the percentages calculated from both player colours."""

        # The following operation calculates the time-format preferences.

        result = time_format_percentages(self.games)

        # The following assertions verify the players and time controls.

        self.assertEqual(
            list(result.index),
            ["Alice", "Bob", "Cara", "Dan"]
        )

        self.assertEqual(
            list(result.columns),
            ["bullet", "blitz", "rapid"]
        )

        # Verify the independently calculated percentages.

        self.assertEqual(
            tuple(result.loc["Alice"]), (50.0, 50.0, 0.0)
        )

        self.assertEqual(
            tuple(result.loc["Bob"]), (50.0, 0.0, 50.0)
        )

        self.assertEqual(
            tuple(result.loc["Cara"]), (0.0, 50.0, 50.0)
        )

        self.assertEqual(
            tuple(result.loc["Dan"]), (50.0, 50.0, 0.0)
        )

        # Verify that every player's percentages sum to 100.

        for total in result.sum(axis=1):
            self.assertAlmostEqual(total, 100.0)

    # The following test verifies the Euclidean distance formula.

    def test_distances(self):

        """Verifies identical and different time-format preferences."""

        result = time_format_distances(self.games, "Alice")

        # The following assertions verify the expected distances.

        self.assertAlmostEqual(result.loc["Alice"], 0.0)
        self.assertAlmostEqual(result.loc["Dan"], 0.0)
        self.assertAlmostEqual(result.loc["Bob"], math.sqrt(5000))
        self.assertAlmostEqual(result.loc["Cara"], math.sqrt(5000))

    # The following test verifies missing time formats.

    def test_missing_format(self):

        """Verifies that an absent time control is represented by zero."""

        games = self.games.iloc[:2]

        result = time_format_percentages(games)

        # Verify that all supported time controls remain present.

        self.assertEqual(
            list(result.columns),
            ["bullet", "blitz", "rapid"]
        )

        self.assertTrue(result["rapid"].eq(0.0).all())

    # The following test verifies the maximum possible distance.

    def test_maximum_distance(self):

        """Verifies the distance between completely different preferences."""

        games = pd.DataFrame({
            "white_player": ["Alice", "Cara"],
            "black_player": ["Bob", "Dan"],
            "time_control": ["bullet", "rapid"]
        })

        result = time_format_distances(games, "Alice")

        # The maximum distance is the square root of 20,000.

        self.assertAlmostEqual(
            result.loc["Cara"], math.sqrt(20000)
        )

        self.assertAlmostEqual(result.loc["Bob"], 0.0)

    # The following test verifies empty dataset behaviour.

    def test_empty(self):

        """Verifies the behaviour of both functions with no games."""

        games = self.games.iloc[:0]

        result = time_format_percentages(games)

        self.assertTrue(result.empty)

        self.assertEqual(
            list(result.columns),
            ["bullet", "blitz", "rapid"]
        )

        with self.assertRaisesRegex(ValueError, "Unknown player"):

            time_format_distances(games, "Alice")

    # The following test verifies unknown selected players.

    def test_unknown_player(self):

        """Verifies that invalid player selections are rejected."""

        for name in ("Unknown", "", None, "alice"):

            with self.subTest(name=name):

                with self.assertRaisesRegex(ValueError, "Unknown player"):

                    time_format_distances(self.games, name)

    # The following test verifies missing required columns.

    def test_missing_columns(self):

        """Verifies that malformed tables are rejected."""

        for column in ("white_player", "black_player", "time_control"):

            with self.subTest(column=column):

                with self.assertRaises(ValueError):

                    time_format_percentages(
                        self.games.drop(columns=column)
                    )

    # The following test verifies unsupported time controls.

    def test_invalid_time_control(self):

        """Verifies that unsupported time controls are rejected."""

        for value in ("classical", "BLITZ", "", None):

            with self.subTest(value=value):

                games = self.games.copy()
                games.iloc[0, 2] = value

                with self.assertRaisesRegex(
                    ValueError, "unsupported time control"
                ):

                    time_format_percentages(games)

    # The following test verifies that the original dataset is unchanged.

    def test_no_mutation(self):

        """Verifies that similarity analysis does not modify its input."""

        # Retain a copy of the original dataset.

        original = self.games.copy(deep=True)

        # Perform both time-format analysis operations.

        percentages = time_format_percentages(self.games)
        distances = time_format_distances(self.games, "Alice")

        # Modify the returned results to verify their independence.

        percentages.loc["Alice", "bullet"] = 0.0
        distances.loc["Alice"] = 100.0

        # The following assertion verifies that the source remains unchanged.

        assert_frame_equal(self.games, original)

# The following class verifies Black-opening similarity.

class BlackOpeningSimilarityTests(unittest.TestCase):

    """Verifies favourite openings and eligible similarity distances."""

    # The following method prepares a small dataset for testing.

    def setUp(self):

        """
        Prepares games containing repeated Black players,
        different favourite openings and tied opening counts.
        """

        self.games = pd.DataFrame({
            "white_player": ["Eve"] * 11 + ["Alice"],
            "black_player": [
                "Alice", "Alice", "Alice", "Alice",
                "Bob", "Bob", "Bob",
                "Cara", "Cara",
                "Dan", "Dan",
                "Eli"
            ],
            "opening": [
                "Sicilian Defense",
                "Sicilian Defense",
                "Sicilian Defense",
                "French Defense",
                "Sicilian Defense",
                "Sicilian Defense",
                "French Defense",
                "French Defense",
                "French Defense",
                "Sicilian Defense",
                "French Defense",
                "Sicilian Defense"
            ]
        })

    # The following test verifies the favourite opening percentages.

    def test_preferences(self):

        """
        Verifies that percentages are calculated using only
        games played as Black.
        """

        result = black_opening_preferences(self.games)

        # The following assertions verify the available Black players.

        self.assertEqual(
            list(result.index),
            ["Alice", "Bob", "Cara", "Dan", "Eli"]
        )

        # Verify the favourite openings and percentages.

        self.assertEqual(
            result.loc["Alice", "favourite_opening"],
            "Sicilian Defense"
        )

        self.assertAlmostEqual(
            result.loc["Alice", "percentage"], 75.0
        )

        self.assertAlmostEqual(
            result.loc["Bob", "percentage"], 200 / 3
        )

        self.assertAlmostEqual(
            result.loc["Cara", "percentage"], 100.0
        )

        self.assertAlmostEqual(
            result.loc["Eli", "percentage"], 100.0
        )

        # Verify that a player appearing only as White is excluded.

        self.assertNotIn("Eve", result.index)

    # The following test verifies eligible similarity distances.

    def test_distances(self):

        """
        Verifies that only players sharing the same favourite
        opening are compared using absolute percentage differences.
        """

        result = black_opening_distances(self.games, "Alice")

        # The following assertions verify the eligible player names.

        self.assertEqual(
            set(result.index),
            {"Alice", "Bob", "Eli"}
        )

        # Verify the independently calculated distances.

        self.assertAlmostEqual(result.loc["Alice"], 0.0)
        self.assertAlmostEqual(result.loc["Bob"], 75 - 200 / 3)
        self.assertAlmostEqual(result.loc["Eli"], 25.0)

        self.assertNotIn("Cara", result.index)
        self.assertNotIn("Dan", result.index)

    # The following test verifies tied favourite openings.

    def test_tied_openings(self):

        """
        Verifies that openings with equal counts are selected
        alphabetically, independently of source order.
        """

        result = black_opening_preferences(self.games)

        reversed_result = black_opening_preferences(
            self.games.iloc[::-1]
        )

        # Verify that French Defense wins the alphabetical tie.

        self.assertEqual(
            result.loc["Dan", "favourite_opening"],
            "French Defense"
        )

        self.assertAlmostEqual(
            result.loc["Dan", "percentage"], 50.0
        )

        # The following assertion verifies deterministic preferences.

        assert_frame_equal(result, reversed_result)

    # The following test verifies a player with no Black games.

    def test_no_black_games(self):

        """Verifies that a known White-only player has no distances."""

        result = black_opening_distances(self.games, "Eve")

        self.assertTrue(result.empty)
        self.assertEqual(result.name, "distance")

    # The following test verifies unknown player selections.

    def test_unknown_player(self):

        """Verifies that unknown or invalid player names are rejected."""

        for name in ("Unknown", "", None, "alice"):

            with self.subTest(name=name):

                with self.assertRaisesRegex(ValueError, "Unknown player"):

                    black_opening_distances(self.games, name)

    # The following test verifies empty dataset behaviour.

    def test_empty(self):

        """Verifies that empty datasets are handled correctly."""

        games = self.games.iloc[:0]

        result = black_opening_preferences(games)

        self.assertTrue(result.empty)

        self.assertEqual(
            list(result.columns),
            ["favourite_opening", "percentage"]
        )

        with self.assertRaisesRegex(ValueError, "Unknown player"):

            black_opening_distances(games, "Alice")

    # The following test verifies missing required columns.

    def test_missing_columns(self):

        """Verifies that missing analysis columns are rejected."""

        for column in ("white_player", "black_player", "opening"):

            with self.subTest(column=column):

                with self.assertRaises(ValueError):

                    black_opening_distances(
                        self.games.drop(columns=column),
                        "Alice"
                    )

        with self.assertRaises(ValueError):

            black_opening_preferences(
                self.games.drop(columns="opening")
            )

    # The following test verifies a single eligible player.

    def test_single_eligible_player(self):

        """
        Verifies that no unrelated player is included when
        the selected player has a unique favourite opening.
        """

        games = pd.DataFrame({
            "white_player": ["Eve", "Eve"],
            "black_player": ["Alice", "Bob"],
            "opening": ["French Defense", "Sicilian Defense"]
        })

        result = black_opening_distances(games, "Alice")

        self.assertEqual(list(result.index), ["Alice"])
        self.assertAlmostEqual(result.loc["Alice"], 0.0)

    # The following test verifies preservation of the original dataset.

    def test_no_mutation(self):

        """Verifies that Black-opening analysis leaves its input unchanged."""

        # Retain a copy of the original game table.

        original = self.games.copy(deep=True)

        # Perform both Black-opening analysis operations.

        preferences = black_opening_preferences(self.games)
        distances = black_opening_distances(self.games, "Alice")

        # Modify the returned results to verify their independence.

        preferences.loc["Alice", "percentage"] = 0.0
        distances.loc["Alice"] = 100.0

        # The following assertion verifies that the source remains unchanged.

        assert_frame_equal(self.games, original)

