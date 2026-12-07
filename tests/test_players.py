"""
The following module verifies the shared player analysis
functions and immutable analytical result models.
"""

import unittest
from dataclasses import FrozenInstanceError

import pandas as pd
from pandas.testing import assert_frame_equal

from chess_analytics.models import PlayerImprovement, SimilarityResult
from chess_analytics.players import player_names, player_appearances
from chess_analytics.players import most_improved_players


# The following class verifies the player analysis functions.

class PlayerTests(unittest.TestCase):

    """Verifies player selection, appearances and result models."""

    # The following method prepares a small dataset for testing.

    def setUp(self):

        """
        Prepares chess games containing repeated players,
        unordered timestamps and duplicate DataFrame indices.
        """

        self.games = pd.DataFrame({
            "white_player": ["Alice", "Bob"],
            "black_player": ["Bob", "Charlie"],
            "white_pre_rating": [1500, 1600],
            "black_pre_rating": [1610, 1400],
            "white_post_rating": [1510, 1590],
            "black_post_rating": [1600, 1410],
            "time_control": ["blitz", "rapid"],
            "timestamp": pd.to_datetime(
                ["2026-01-02", "2026-01-01"], utc=True)
        }, index=[7, 7])

    # The following test verifies the selection of unique players.

    def test_player_names(self):

        """Verifies that both colours are included without duplicates."""

        self.assertEqual(player_names(self.games),
                         ("Alice", "Bob", "Charlie"))

    # The following test verifies the individual player appearances.

    def test_appearances(self):

        """
        Verifies that both player colours retain the correct ratings,
        timestamps and original source positions.
        """

        # The following operation creates the individual player appearances.

        result = player_appearances(self.games)

        # The following assertions verify the number and contents of appearances.

        self.assertEqual(len(result), 4)

        columns = ["player", "pre_rating", "post_rating",
                   "time_control", "source_order"]

        actual = list(result[columns].itertuples(index=False, name=None))

        expected = [
            ("Alice", 1500, 1510, "blitz", 0),
            ("Bob", 1600, 1590, "rapid", 1),
            ("Bob", 1610, 1600, "blitz", 0),
            ("Charlie", 1400, 1410, "rapid", 1)
        ]

        self.assertEqual(actual, expected)

        # The following assertion verifies that timestamps are preserved.

        self.assertEqual(result["timestamp"].tolist(),
                         self.games["timestamp"].tolist() * 2)

    # The following test verifies empty dataset behaviour.

    def test_empty(self):

        """Verifies that an empty dataset produces empty results."""

        self.assertEqual(player_names(self.games.iloc[:0]), ())
        self.assertTrue(player_appearances(self.games.iloc[:0]).empty)

    # The following test verifies missing required columns.

    def test_missing_columns(self):

        """Verifies that missing columns produce clear validation errors."""

        with self.assertRaises(ValueError):
            player_names(self.games.drop(columns="black_player"))

        with self.assertRaises(ValueError):
            player_appearances(self.games.drop(columns="timestamp"))

    # The following test verifies that the original dataset is unchanged.

    def test_no_mutation(self):

        """Verifies that player analysis does not modify its source data."""

        # The following operation retains a copy of the original dataset.

        original = self.games.copy(deep=True)

        # Run both player analysis functions.

        player_names(self.games)
        result = player_appearances(self.games)

        # Modify the returned table to verify that it is independent.

        result.loc[0, "player"] = "Changed"

        # The following assertion verifies that the source remains unchanged.

        assert_frame_equal(self.games, original)

    # The following test verifies the immutability of the result models.

    def test_immutable_results(self):

        """Verifies that analytical results cannot be modified."""

        improvement = PlayerImprovement("Alice", 1500, 1510, 1, 10)
        similarity = SimilarityResult("Bob", 5.0)

        # The following assertions verify that field reassignment is rejected.

        with self.assertRaises(FrozenInstanceError):
            improvement.improvement = 20

        with self.assertRaises(FrozenInstanceError):
            similarity.distance = 10.0

# The following class verifies the player improvement analysis.

class PlayerImprovementTests(unittest.TestCase):

    """Verifies chronological rating improvement and player ranking."""

    # The following method prepares the chess games used for testing.

    def setUp(self):

        """
        Prepares games containing both player colours, different
        time controls and unordered or identical timestamps.
        """

        self.games = pd.DataFrame({
            "white_player": ["Alice", "Cara", "Bob", "Alice"],
            "black_player": ["Bob", "Alice", "Alice", "Cara"],
            "white_pre_rating": [1510, 1400, 1590, 1900],
            "black_pre_rating": [1600, 1500, 1520, 1800],
            "white_post_rating": [1520, 1390, 1580, 1930],
            "black_post_rating": [1590, 1510, 1530, 1770],
            "time_control": ["blitz", "blitz", "blitz", "rapid"],
            "timestamp": pd.to_datetime([
                "2026-01-03",
                "2026-01-01",
                "2026-01-03",
                "2026-01-04"
            ], utc=True)
        })

    # The following test verifies chronological player improvement.

    def test_chronological_improvement(self):

        """
        Verifies both player colours, unordered timestamps,
        identical timestamps and negative rating improvements.
        """

        # The following operation calculates the blitz improvement results.

        result = most_improved_players(self.games, "blitz")

        # The following tuple contains the independently calculated results.

        expected = (
            PlayerImprovement("Alice", 1500, 1530, 3, 30),
            PlayerImprovement("Cara", 1400, 1390, 1, -10),
            PlayerImprovement("Bob", 1600, 1580, 2, -20)
        )

        # Verify the complete result and its ranking.

        self.assertEqual(result, expected)

    # The following test verifies time control filtering.

    def test_time_control_filtering(self):

        """Verifies that only games from the selected time control are used."""

        expected = (
            PlayerImprovement("Alice", 1900, 1930, 1, 30),
            PlayerImprovement("Cara", 1800, 1770, 1, -30)
        )

        self.assertEqual(
            most_improved_players(self.games, "rapid"),
            expected
        )

        self.assertEqual(
            most_improved_players(self.games, "bullet"),
            ()
        )

    # The following test verifies empty dataset behaviour.

    def test_empty_improvement(self):

        """Verifies that an empty game table produces an empty result."""

        self.assertEqual(
            most_improved_players(self.games.iloc[:0], "blitz"),
            ()
        )

    # The following test verifies unsupported time controls.

    def test_invalid_time_control(self):

        """Verifies that unsupported time controls are rejected."""

        for time_control in ("classical", "BLITZ", "", None):

            with self.subTest(time_control=time_control):

                with self.assertRaisesRegex(ValueError, "Time control"):

                    most_improved_players(self.games, time_control)

    # The following test verifies missing required columns.

    def test_missing_improvement_columns(self):

        """Verifies that malformed game tables are rejected."""

        with self.assertRaises(ValueError):

            most_improved_players(
                self.games.drop(columns="time_control"),
                "blitz"
            )

        with self.assertRaises(ValueError):

            most_improved_players(
                self.games.drop(columns="timestamp"),
                "blitz"
            )

    # The following test verifies tied improvements and the result limit.

    def test_tied_improvements_and_limit(self):

        """
        Verifies that equal improvements are ordered alphabetically
        and that no more than ten players are returned.
        """

        # The following table creates twelve players with equal improvements.

        games = pd.DataFrame({
            "white_player": [f"A{i:02d}" for i in range(6)],
            "black_player": [f"B{i:02d}" for i in range(6)],
            "white_pre_rating": [1500] * 6,
            "black_pre_rating": [1500] * 6,
            "white_post_rating": [1500] * 6,
            "black_post_rating": [1500] * 6,
            "time_control": ["blitz"] * 6,
            "timestamp": pd.to_datetime(["2026-01-01"] * 6, utc=True)
        })

        # The following operation calculates the highest-ranked players.

        result = most_improved_players(games, "blitz")

        # The following assertions verify the result limit and ordering.

        self.assertEqual(len(result), 10)

        self.assertEqual(
            tuple(player.name for player in result),
            ("A00", "A01", "A02", "A03", "A04",
             "A05", "B00", "B01", "B02", "B03")
        )

        self.assertTrue(
            all(player.improvement == 0 for player in result)
        )

    # The following test verifies preservation of the original dataset.

    def test_improvement_no_mutation(self):

        """Verifies that rating analysis does not modify the source table."""

        # Retain a copy of the original dataset.

        original = self.games.copy(deep=True)

        # Perform the player improvement analysis.

        most_improved_players(self.games, "blitz")

        # The following assertion verifies that the dataset remains unchanged.

        assert_frame_equal(self.games, original)

