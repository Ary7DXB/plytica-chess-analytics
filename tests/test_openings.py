"""Unit tests for filtering, percentages and chart construction."""

import unittest
import pandas as pd
from pandas.testing import assert_frame_equal
from chess_analytics.models import GameFilters
from chess_analytics.openings import filter_games, opening_popularity
from chess_analytics.charts import create_opening_chart


class OpeningTests(unittest.TestCase):

    """Verify selection boundaries, nonmutation and visual output."""

    # The following method creates a small fixture for filter tests.

    def setUp(self):

        """Prepare a dataset spanning all time controls and rating boundaries."""

        self.games = pd.DataFrame({"opening": ["A", "B", "A", "C"],
                                   "time_control": ["bullet", "blitz", "blitz", "rapid"],
                                   "game_rating": [1200., 1500., 1500.5, 1800.]})

    # The following test verifies each optional filter independently.

    def test_optional_filters(self):

        """Check omitted, single and combined inclusive filters."""

        cases = [(None, [0, 1, 2, 3]), (GameFilters("blitz"), [1, 2]),
                 (GameFilters(min_rating=1500), [1, 2, 3]),
                 (GameFilters(max_rating=1500), [0, 1]),
                 (GameFilters("blitz", 1500, 1500), [1]),
                 (GameFilters(min_rating=1200, max_rating=1800), [0, 1, 2, 3])]
        for filters, expected in cases:
            with self.subTest(filters=filters):
                self.assertEqual(filter_games(self.games, filters).index.tolist(), expected)

    # The following test checks errors for invalid filter values.

    def test_invalid_filters(self):

        """Reject unsupported time controls and invalid bounds."""

        for filters in [GameFilters("classical"), GameFilters(min_rating=1800, max_rating=1200),
                        GameFilters(min_rating=1200.5), GameFilters(max_rating=True),
                        GameFilters(max_rating="1800")]:
            with self.subTest(filters=filters), self.assertRaises(ValueError):
                filter_games(self.games, filters)

    # The following test verifies exact one-percent inclusion.

    def test_threshold(self):
        """Keep exactly 1%, omit 0.9%, and retain the original denominator."""
        games = pd.DataFrame({"opening": ["Sicilian Defense"] * 600 + ["French Defense"] * 381
                              + ["Italian Game"] * 10 + ["Rare"] * 9,
                              "time_control": "blitz", "game_rating": 1500.})
        results = opening_popularity(games)
        self.assertEqual([(r.name, r.count, r.percentage) for r in results],
                         [("Sicilian Defense", 600, 60.), ("French Defense", 381, 38.1),
                          ("Italian Game", 10, 1.)])
        self.assertAlmostEqual(sum(r.percentage for r in results), 99.1)

    # The following test verifies that filtering precedes the calculation.

    def test_filtered_denominator_and_ties(self):
        """Use only matching games and sort tied names deterministically."""
        results = opening_popularity(self.games, GameFilters("blitz"))
        self.assertEqual([(r.name, r.percentage) for r in results], [("A", 50.), ("B", 50.)])
        self.assertEqual(opening_popularity(self.games)[0].percentage, 50.)

    # The following test verifies input immutability.

    def test_no_mutation(self):
        """Keep the caller's frame independent of the filtered result."""
        original = self.games.copy(deep=True)
        filtered = filter_games(self.games, GameFilters("blitz"))
        filtered.loc[1, "opening"] = "Changed"
        opening_popularity(self.games)
        assert_frame_equal(self.games, original)

    # The following test verifies empty selections and empty input.

    def test_empty(self):

        """Return empty tuples rather than divide by zero."""

        self.assertEqual(opening_popularity(self.games.iloc[:0]), ())
        self.assertEqual(opening_popularity(self.games, GameFilters(min_rating=3000)), ())

    # The following test checks the visual data and labels.
    
    def test_chart(self):

        """Return a labelled bar chart with correct bar heights."""

        axes = create_opening_chart(opening_popularity(self.games)).axes[0]
        self.assertEqual(axes.get_xlabel(), "Opening")
        self.assertEqual(axes.get_ylabel(), "Percentage of filtered games")
        self.assertEqual([bar.get_height() for bar in axes.patches], [50., 25., 25.])
        self.assertEqual(axes.get_ylim()[0], 0)
        self.assertGreaterEqual(axes.get_ylim()[1], 50.)
        self.assertEqual([label.get_text() for label in axes.get_xticklabels()], ["A", "B", "C"])

    # The following test checks chart behaviour when no openings qualify.

    def test_empty_chart(self):

        """Provide a readable no-results figure with no bars."""
        
        axes = create_opening_chart(()).axes[0]
        self.assertEqual(len(axes.patches), 0)
        self.assertIn("No openings", axes.texts[0].get_text())
