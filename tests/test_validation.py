"""
The following module contains the unit tests for validating
and transforming raw PGN metadata.
"""

from datetime import timezone
import unittest

from chess_analytics.validation import parse_game, _classify_time_control


# The following function provides independent valid metadata for each test.

def valid_headers() -> dict[str, str]:

    """Return a synthetic valid game.

    :return: Complete required PGN headers.
    """

    # Return a complete set of valid PGN headers.

    return {"White": "Alice", "Black": "Bob", "WhiteElo": "1500", "BlackElo": "1601",
            "WhiteRatingDiff": "+8", "BlackRatingDiff": "-8",
            "Opening": "Englund Gambit: Stockholm Variation", "TimeControl": "180+2",
            "UTCDate": "2026.01.01", "UTCTime": "14:30:00"}


# The following class contains the unit tests for raw metadata validation.

class ValidationTests(unittest.TestCase):

    """Verify the transformation and invalid metadata behaviour."""

    # The following test verifies the complete transformation.

    def test_valid_game(self):

        """Verify all processed fields and fractional average."""

        # Transform the valid PGN headers into a game object.

        game = parse_game(valid_headers())

        # Verify the names of both players.

        self.assertEqual((game.white_player, game.black_player), ("Alice", "Bob"))

        # Verify the pre-game and post-game ratings of both players.

        self.assertEqual((game.white_pre_rating, game.black_pre_rating), (1500, 1601))
        self.assertEqual((game.white_post_rating, game.black_post_rating), (1508, 1593))

        # Verify that the fractional average game rating is preserved.

        self.assertEqual(game.game_rating, 1550.5)

        # Verify the main opening name and time control classification.

        self.assertEqual(game.opening, "Englund Gambit")
        self.assertEqual(game.time_control, "blitz")

        # Verify the combined timestamp and its UTC timezone.

        self.assertEqual(game.timestamp.isoformat(), "2026-01-01T14:30:00+00:00")
        self.assertEqual(game.timestamp.tzinfo, timezone.utc)


    # The following test checks all required header names.

    def test_missing_headers(self):

        """Reject every individually missing header."""

        # Test each required header independently.

        for key in valid_headers():
            with self.subTest(key=key):

                # Create a valid set of headers and remove the current header.

                headers = valid_headers()
                del headers[key]

                # Verify that the missing header raises a validation error.

                with self.assertRaises(ValueError):
                    parse_game(headers)


    # The following test checks malformed header values.

    def test_invalid_values(self):

        """Reject unknown strings, bad integers, bad dates and bad clocks."""

        # Define the invalid values to be tested for each header.

        cases = {"White": ["", "?"], "Black": ["  "], "WhiteElo": ["12.5", "-2", "x"],
                 "BlackElo": ["?"], "WhiteRatingDiff": ["+x", "1.5", "-9999"],
                 "BlackRatingDiff": ["?"], "Opening": [": variation", "?"],
                 "UTCDate": ["2026.02.30", "2026.1.1"], "UTCTime": ["24:00:00", "12:60:00"],
                 "TimeControl": ["-1+2", "180+-1", "300", "?", "1.5+0"]}

        # Test each invalid value independently using otherwise valid headers.

        for key, values in cases.items():
            for value in values:

                # Verify that each invalid value raises a validation error.

                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    parse_game({**valid_headers(), key: value})


    # The following test checks opening names with and without variations.

    def test_openings(self):

        """Keep the main name and preserve an opening without a colon."""

        # Test opening names with and without variations.

        for original, expected in [("Sicilian Defense", "Sicilian Defense"),
                                   ("  Caro-Kann Defense: A: B ", "Caro-Kann Defense")]:

            # Verify that only the main opening name is retained.

            with self.subTest(original=original):
                self.assertEqual(parse_game({**valid_headers(), "Opening": original}).opening, expected)


    # The following test checks the exact eight boundaries.

    def test_time_boundaries(self):

        """Verify both sides of each time-control boundary."""

        # Test the duration boundaries used by the time-control classifier.

        for duration, expected in [(29, None), (30, "bullet"), (179, "bullet"),
                                   (180, "blitz"), (479, "blitz"), (480, "rapid"),
                                   (1499, "rapid"), (1500, None)]:

            # Verify the classification of each duration independently.

            with self.subTest(duration=duration):
                self.assertEqual(_classify_time_control(f"{duration}+0"), expected)


    # The following test ensures increments contribute forty times their value.

    def test_increment(self):

        """Classify a clock using the full estimated duration."""

        # Verify that the increment contributes towards the estimated duration.

        self.assertEqual(_classify_time_control("60+3"), "blitz")
        self.assertEqual(_classify_time_control("0+12"), "rapid")

        # Verify that games without a time control are excluded.

        self.assertIsNone(_classify_time_control("-"))


    # The following test checks that exclusion does not hide invalid metadata.

    def test_exclusion(self):

        """Return None only for otherwise valid unsupported games."""

        # Create a valid game with an unsupported time control.

        headers = {**valid_headers(), "TimeControl": "1500+0"}

        # Verify that the game is excluded.

        self.assertIsNone(parse_game(headers))

        # Verify that invalid metadata raises an error even in excluded formats.
        
        with self.assertRaises(ValueError):
            parse_game({**headers, "BlackElo": "?"})