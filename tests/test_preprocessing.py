"""Integration tests for compressed input, preprocessing and Parquet output."""

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import pandas as pd
from chess_analytics.preprocessing import preprocess_dataset
from chess_analytics.storage import COLUMNS, load_games, save_games
from chess_analytics.validation import parse_game
from test_validation import valid_headers

DEPS = all(importlib.util.find_spec(name) is not None for name in ("chess", "zstandard", "pyarrow"))
SAMPLE = Path(__file__).resolve().parents[1] / "data" / "samples" / "synthetic_games.pgn"


class PipelineUnitTests(unittest.TestCase):

    """Test pipeline coordination independently of unavailable I/O backends."""

    # The following test checks classification and source-order accounting.

    def test_pipeline_counts(self):

        """Verify one accepted, one excluded and one rejected record."""

        headers = valid_headers()
        records = [headers, {**headers, "TimeControl": "1500+0"}, {**headers, "WhiteElo": "?"}]
        accepted = []
        with patch("chess_analytics.preprocessing.read_headers", return_value=iter(records)), \
             patch("chess_analytics.preprocessing.save_games", side_effect=lambda games, path: accepted.extend(games)):
            result = preprocess_dataset("raw.zst", "out.parquet")
        self.assertEqual((result.total, result.accepted, result.excluded, result.rejected), (3, 1, 1, 1))
        self.assertEqual(result.rejections[0].game_number, 3)
        self.assertIn("WhiteElo", result.rejections[0].reason)
        self.assertEqual(accepted, [parse_game(headers)])

    # The following test verifies bounded rejection storage.

    def test_rejection_detail_limit(self):

        """Verify accurate rejection counts with limited details."""

        headers = valid_headers()
        invalid = {**headers, "WhiteElo": "?"}

        records = [
            invalid,
            headers,
            invalid,
            {**headers, "TimeControl": "1500+0"},
            invalid
        ]

        accepted = []

        # The following simulates a rejection detail limit of two.

        with patch("chess_analytics.preprocessing.MAX_REJECTION_DETAILS", 2), \
             patch("chess_analytics.preprocessing.read_headers", return_value=iter(records)), \
             patch("chess_analytics.preprocessing.save_games",
                   side_effect=lambda games, path: accepted.extend(games)):

            result = preprocess_dataset("raw.zst", "out.parquet")

        # The following verifies the complete preprocessing counts.

        self.assertEqual(
            (result.total, result.accepted, result.excluded, result.rejected),
            (5, 1, 1, 3)
        )

        # The following verifies the retained rejection details.

        self.assertEqual(len(result.rejections), 2)

        self.assertEqual(
            [r.game_number for r in result.rejections],
            [1, 3]
        )

        self.assertEqual(accepted, [parse_game(headers)])

    # The following test prevents accidental destruction of source data.

    def test_same_path(self):

        """Reject identical input and output paths."""

        with self.assertRaises(ValueError):
            preprocess_dataset("same.pgn.zst", "same.pgn.zst")


@unittest.skipUnless(DEPS, "Requires python-chess, zstandard and pyarrow")
class PreprocessingTests(unittest.TestCase):
    """Exercise real compressed PGN files and Parquet round trips."""

    # The following method initialises an isolated temporary directory.

    def setUp(self):

        """Prepare temporary raw and processed paths."""

        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.raw = self.root / "games.pgn.zst"
        self.output = self.root / "games.parquet"

    # The following helper writes a real compressed fixture.

    def _compress(self, data: bytes):

        """Write compressed test bytes.

        :param data: Uncompressed PGN data.
        """

        import zstandard as zstd
        self.raw.write_bytes(zstd.ZstdCompressor().compress(data))

    # The following test checks actual decompression and storage.

    def test_round_trip(self):

        """Verify counts, source order, schema, dtypes and UTC."""

        self._compress(SAMPLE.read_bytes())
        result = preprocess_dataset(self.raw, self.output)
        self.assertEqual((result.total, result.accepted, result.excluded, result.rejected), (5, 3, 1, 1))
        self.assertEqual(result.rejections[0].game_number, 5)
        games = load_games(self.output)
        self.assertEqual(tuple(games.columns), COLUMNS)
        self.assertEqual(games.white_player.tolist(), ["Alice", "Carol", "Alice"])
        self.assertEqual(games.time_control.tolist(), ["blitz", "bullet", "rapid"])
        self.assertEqual(games.game_rating.iloc[0], 1550.5)
        self.assertEqual(str(games.white_pre_rating.dtype), "int64")
        self.assertEqual(str(games.game_rating.dtype), "float64")
        self.assertEqual(str(games.timestamp.dt.tz), "UTC")
        self.assertTrue(pd.api.types.is_string_dtype(games.opening.dtype))

    # The following test checks the valid empty compressed dataset case.

    def test_empty(self):

        """Produce a valid empty Parquet table with all required columns."""

        self._compress(b"")
        result = preprocess_dataset(self.raw, self.output)
        self.assertEqual(result.total, 0)
        self.assertEqual(tuple(load_games(self.output).columns), COLUMNS)
        self.assertTrue(load_games(self.output).empty)

    # The following test verifies missing-file error propagation.

    def test_bad_path(self):

        """Raise a readable error for missing raw or processed data."""

        with self.assertRaises(OSError):
            preprocess_dataset(self.raw, self.output)
        self.assertFalse(self.output.exists())
        with self.assertRaises(OSError):
            load_games(self.output)

    # The following test verifies that corrupt input never publishes output.

    def test_corrupt_file(self):

        """Reject invalid Zstandard data and leave no partial output."""

        self.raw.write_bytes(b"not a zstandard file")
        with self.assertRaises(ValueError):
            preprocess_dataset(self.raw, self.output)
        self.assertFalse(self.output.exists())

    # The following test verifies frame truncation and atomic replacement.

    def test_truncated_preserves_old_output(self):

        """Preserve previous output when a compressed frame ends prematurely."""

        self._compress(SAMPLE.read_bytes())
        self.raw.write_bytes(self.raw.read_bytes()[:-1])
        self.output.write_bytes(b"old output")
        with self.assertRaises(ValueError):
            preprocess_dataset(self.raw, self.output)
        self.assertEqual(self.output.read_bytes(), b"old output")
        self.assertEqual(set(self.root.iterdir()), {self.raw, self.output})

    # The following test checks compressed input with invalid text encoding.

    def test_invalid_utf8(self):

        """Reject compressed data containing invalid UTF-8 text."""

        self._compress(b"\xff\xfe\x80")

        with self.assertRaisesRegex(ValueError, "Invalid compressed PGN"):
            preprocess_dataset(self.raw, self.output)

        self.assertFalse(self.output.exists())

    # The following test checks compressed input without PGN headers.

    def test_non_pgn_text(self):

        """Reject unrelated text and preserve an existing output file."""

        self._compress(b"This is not a chess dataset.\n")
        self.output.write_bytes(b"old output")

        with self.assertRaisesRegex(ValueError, "No PGN headers"):
            preprocess_dataset(self.raw, self.output)

        self.assertEqual(self.output.read_bytes(), b"old output")

    # The following test verifies multiple compressed frames.

    def test_concatenated_frames(self):

        """Process consecutive Zstandard frames in order."""

        import zstandard as zstd
        compressed = zstd.ZstdCompressor().compress(SAMPLE.read_bytes())
        self.raw.write_bytes(compressed + compressed)
        self.assertEqual(preprocess_dataset(self.raw, self.output).accepted, 6)

    # The following test checks an incompatible processed schema.

    def test_invalid_schema(self):

        """Reject missing columns, corrupt Parquet and missing values."""

        import pyarrow as pa
        import pyarrow.parquet as pq
        pq.write_table(pa.table({"wrong": [1]}), self.output)
        with self.assertRaises(ValueError):
            load_games(self.output)
        self.output.write_bytes(b"corrupt parquet")
        with self.assertRaises(ValueError):
            load_games(self.output)
        save_games([parse_game(valid_headers())], self.output)
        table = pq.read_table(self.output)
        index = table.schema.get_field_index("opening")
        table = table.set_column(index, "opening", pa.array([None], type=pa.string()))
        pq.write_table(table, self.output)
        with self.assertRaises(ValueError):
            load_games(self.output)

    # The following test verifies multiple storage batches.
    
    def test_multiple_batches(self):
        """Write more than one batch and preserve source row order."""
        with patch("chess_analytics.storage.BATCH_SIZE", 2):
            games = [parse_game({**valid_headers(), "White": str(i)}) for i in range(5)]
            save_games(iter(games), self.output)
        self.assertEqual(load_games(self.output).white_player.tolist(), list(map(str, range(5))))
