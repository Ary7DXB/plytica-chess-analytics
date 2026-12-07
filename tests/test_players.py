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
