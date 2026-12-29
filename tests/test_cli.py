"""Unit and integration tests for the chess analytics command-line interface."""

from contextlib import redirect_stdout, redirect_stderr
import importlib.util
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd
import plytica
from chess_analytics.models import GameFilters, PreprocessingResult, RejectedGame
from chess_analytics.storage import load_games


# The following constants identify the committed sample fixtures.

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"
RAW = SAMPLES / "synthetic_games.pgn.zst"
EXPECTED = SAMPLES / "expected_processed.csv"
DEPS = all(importlib.util.find_spec(name) is not None
           for name in ("chess", "zstandard", "pyarrow"))


# The following class verifies the CLI independently of external files and windows.

class CLITests(unittest.TestCase):

    """Verify invocation rules, operation dispatch and error reporting."""

    def setUp(self):

        """Prepare the three accepted sample games for the analysis tests."""

        self.games = pd.read_csv(EXPECTED)
        self.games["timestamp"] = pd.to_datetime(self.games["timestamp"], utc=True)
        self.datafile = Path("games.parquet")
        self.input_args = [f"--datafile={self.datafile}"]

    # The following helper captures both output channels and the exit status.

    def _run(self, arguments: list[str]) -> tuple[int, str, str]:

        """Run the CLI entry point and capture its observable behaviour.

        :param arguments: Command-line arguments to execute.
        :return: Exit status, standard output and standard error.
        """

        output = StringIO()
        errors = StringIO()

        with redirect_stdout(output), redirect_stderr(errors):
            try:
                status = plytica.main(arguments)
            except SystemExit as exc:
                status = exc.code

        return status, output.getvalue(), errors.getvalue()

    # The following test verifies that help does not access the dataset.

    def test_help(self):

        """Display the supported arguments and exit successfully."""

        with patch("plytica.load_games") as load:
            status, output, errors = self._run(["--help"])

        self.assertEqual(status, 0)
        self.assertEqual(errors, "")
        for option in ("--raw-data", "--outfile", "--datafile", "--popular-openings",
                       "--time-control", "--min-rating", "--max-rating", "--top10",
                       "--players-similar-to", "--time-formats", "--black-openings"):
            self.assertIn(option, output)
        load.assert_not_called()

    # The following test verifies invalid argument combinations before file access.

    def test_invalid_invocations(self):

        """Reject unsupported, missing and conflicting options with status two."""

        cases = [
            (self.input_args + ["--top10", "--time-control=blitz", "--unknown"], "unrecognized arguments"),
            (self.input_args + ["--top10", "--time-control=classical"], "invalid choice"),
            (self.input_args + ["--popular-openings", "--min-rating=abc"], "invalid int value"),
            (self.input_args + ["--popular-openings", "--min-rating=1501", "--max-rating=1500"], "Minimum rating"),
            (self.input_args + ["--top10"], "requires --time-control"),
            (self.input_args + ["--popular-openings", "--top10"], "not allowed"),
            (self.input_args, "required"),
            (["--popular-openings"], "require --datafile"),
            (["--raw-data=raw.zst"], "requires --outfile"),
            (["--raw-data=raw.zst", "--outfile=out.parquet", "--datafile=games.parquet"], "cannot be used"),
            (self.input_args + ["--popular-openings", "--outfile=out.parquet"], "requires --raw-data"),
            (self.input_args + ["--top10", "--time-control=blitz", "--max-rating=1800"], "Rating bounds"),
            (self.input_args + ["--players-similar-to=Alice"], "Select --time-formats"),
            (self.input_args + ["--players-similar-to=Alice", "--time-formats", "--black-openings"], "not allowed"),
            (self.input_args + ["--popular-openings", "--time-formats"], "Similarity metrics"),
            (self.input_args + ["--players-similar-to= ", "--time-formats"], "must not be empty"),
            (self.input_args + ["--players-similar-to=Alice", "--time-formats", "--time-control=blitz"], "--time-control requires")
        ]

        for arguments, message in cases:
            with self.subTest(arguments=arguments), \
                 patch("plytica.load_games") as load, \
                 patch("plytica.preprocess_dataset") as preprocess:

                status, output, errors = self._run(arguments)

                self.assertEqual(status, 2)
                self.assertEqual(output, "")
                self.assertIn(message, errors)
                load.assert_not_called()
                preprocess.assert_not_called()

    # The following test verifies preprocessing dispatch and retained rejection details.

    def test_preprocessing(self):

        """Pass the correct paths and report all game counts."""

        result = PreprocessingResult(5, 3, 1, 1,
                                     (RejectedGame(5, "Missing WhiteElo"),),
                                     self.datafile)

        with patch("plytica.preprocess_dataset", return_value=result) as preprocess, \
             patch("plytica.load_games") as load:
            status, output, errors = self._run(["--raw-data=raw.zst", "--outfile=games.parquet"])

        preprocess.assert_called_once_with(Path("raw.zst"), self.datafile)
        load.assert_not_called()
        self.assertEqual((status, errors), (0, ""))
        for message in ("Total games: 5", "Accepted games: 3", "Excluded games: 1",
                        "Rejected games: 1", "Output file: games.parquet", "Game 5: Missing WhiteElo"):
            self.assertIn(message, output)

    # The following test verifies all combinations of the optional opening filters.

    def test_opening_filters(self):

        """Forward optional filters independently and in combination."""

        games = self.games.copy()
        games["game_rating"] = [1500., 1200., 1800.]

        cases = [
            ([], GameFilters(), 3),
            (["--time-control=blitz"], GameFilters("blitz"), 1),
            (["--min-rating=1500"], GameFilters(min_rating=1500), 2),
            (["--max-rating=1500"], GameFilters(max_rating=1500), 2),
            (["--min-rating=1500", "--max-rating=1500"], GameFilters(min_rating=1500, max_rating=1500), 1),
            (["--time-control=blitz", "--min-rating=1500"], GameFilters("blitz", 1500), 1),
            (["--time-control=blitz", "--max-rating=1500"], GameFilters("blitz", max_rating=1500), 1),
            (["--time-control=blitz", "--min-rating=1500", "--max-rating=1500"], GameFilters("blitz", 1500, 1500), 1)
        ]

        # The following replaces only file loading and window display.

        for options, filters, expected_count in cases:
            with self.subTest(options=options), \
                 patch("plytica.load_games", return_value=games) as load, \
                 patch("plytica.opening_popularity", wraps=plytica.opening_popularity) as analyse, \
                 patch("plytica._display_chart") as display:

                status, output, errors = self._run(self.input_args + ["--popular-openings"] + options)

                self.assertEqual((status, errors), (0, ""))
                self.assertIn("Englund Gambit", output)
                load.assert_called_once_with(self.datafile)
                analyse.assert_called_once_with(games, filters)
                display.assert_called_once()
                axes = display.call_args.args[0].axes[0]
                self.assertEqual(len(axes.patches), expected_count)
                self.assertAlmostEqual(axes.patches[0].get_height(), 100 / expected_count)

    # The following test verifies a valid opening selection without matches.

    def test_empty_openings(self):

        """Report no matching openings and produce an empty chart successfully."""

        with patch("plytica.load_games", return_value=self.games), \
             patch("plytica._display_chart") as display:
            status, output, errors = self._run(self.input_args + ["--popular-openings", "--min-rating=3000"])

        self.assertEqual((status, errors), (0, ""))
        self.assertIn("No openings", output)
        display.assert_called_once()
        self.assertEqual(len(display.call_args.args[0].axes[0].patches), 0)

    # The following test verifies player improvement dispatch for every time control.

    def test_player_improvement(self):

        """Display the correct first-ranked player for each supported time control."""

        for time_control, name in (("blitz", "Alice"), ("bullet", "Carol"), ("rapid", "Alice")):
            with self.subTest(time_control=time_control), \
                 patch("plytica.load_games", return_value=self.games) as load:
                status, output, errors = self._run(self.input_args + ["--top10", f"--time-control={time_control}"])

                self.assertEqual((status, errors), (0, ""))
                self.assertIn(f"Most improved players ({time_control})", output)
                self.assertEqual(output.splitlines()[2].split(), ["1", name, "1500", "1508", "1", "+8"])
                load.assert_called_once_with(self.datafile)

    # The following test verifies an empty player improvement selection.

    def test_empty_improvement(self):

        """Treat a valid time control with no games as a successful request."""

        with patch("plytica.load_games", return_value=self.games.iloc[:0]):
            status, output, errors = self._run(self.input_args + ["--top10", "--time-control=blitz"])

        self.assertEqual((status, errors), (0, ""))
        self.assertIn("No players match", output)

    # The following test verifies the time-format similarity metric.

    def test_time_format_similarity(self):

        """Pass the time-format function and display the eligible rankings."""

        with patch("plytica.load_games", return_value=self.games), \
             patch("plytica.most_similar", wraps=plytica.most_similar) as rank:
            status, output, errors = self._run(self.input_args + ["--players-similar-to=Alice", "--time-formats"])

        self.assertEqual((status, errors), (0, ""))
        rank.assert_called_once_with(self.games, "Alice", plytica.time_format_distances)
        self.assertIn("Similarity metric: Time formats", output)
        rows = [line.split() for line in output.splitlines()[3:]]
        self.assertEqual({row[1] for row in rows}, {"Bob", "Carol", "Dan"})
        self.assertEqual([row[2] for row in rows], ["81.6497"] * 3)

    # The following test verifies the black-opening metric using a shared favourite.

    def test_black_opening_similarity(self):

        """Pass the black-opening function and display the matching player."""

        games = self.games.copy()
        games.loc[1, "opening"] = "Englund Gambit"

        with patch("plytica.load_games", return_value=games), \
             patch("plytica.most_similar", wraps=plytica.most_similar) as rank:
            status, output, errors = self._run(self.input_args + ["--players-similar-to=Alice", "--black-openings"])

        self.assertEqual((status, errors), (0, ""))
        rank.assert_called_once_with(games, "Alice", plytica.black_opening_distances)
        self.assertIn("Similarity metric: Black openings", output)
        self.assertEqual(output.splitlines()[3].split(), ["1", "Bob", "0.0000"])
        self.assertEqual(len(output.splitlines()[3:]), 1)

    # The following test verifies similarity requests with no eligible players.

    def test_empty_similarity(self):

        """Report no similar players without treating the selection as an error."""

        with patch("plytica.load_games", return_value=self.games):
            status, output, errors = self._run(self.input_args + ["--players-similar-to=Alice", "--black-openings"])

        self.assertEqual((status, errors), (0, ""))
        self.assertIn("No similar players found.", output)

    # The following test verifies unknown players for both similarity metrics.

    def test_unknown_player(self):

        """Report invalid player selections on standard error with status one."""

        for metric in ("--time-formats", "--black-openings"):
            with self.subTest(metric=metric), patch("plytica.load_games", return_value=self.games):
                status, output, errors = self._run(self.input_args + ["--players-similar-to=Unknown", metric])

                self.assertEqual(status, 1)
                self.assertEqual(output, "")
                self.assertIn("Unknown player", errors)
                self.assertNotIn("Traceback", errors)

    # The following test simulates file and dataset failures at the CLI boundary.

    def test_file_errors(self):

        """Report missing, inaccessible and malformed datasets without tracebacks."""

        for error in (FileNotFoundError("Missing file"), PermissionError("Access denied"),
                      ValueError("Malformed data")):
            with self.subTest(error=error), patch("plytica.load_games", side_effect=error):
                status, output, errors = self._run(self.input_args + ["--top10", "--time-control=blitz"])

                self.assertEqual(status, 1)
                self.assertEqual(output, "")
                self.assertIn(str(error), errors)
                self.assertNotIn("Traceback", errors)

    # The following test verifies a failed preprocessing request.

    def test_preprocessing_error(self):

        """Report preprocessing errors without printing a successful report."""

        with patch("plytica.preprocess_dataset", side_effect=ValueError("Invalid raw data")):
            status, output, errors = self._run(["--raw-data=raw.zst", "--outfile=games.parquet"])

        self.assertEqual(status, 1)
        self.assertEqual(output, "")
        self.assertIn("Invalid raw data", errors)
        self.assertNotIn("Traceback", errors)

    # The following test verifies that chart failures are reported as operation errors.

    def test_chart_error(self):

        """Report a failed chart display with a nonzero exit status."""

        with patch("plytica.load_games", return_value=self.games), \
             patch("plytica._display_chart", side_effect=RuntimeError("Cannot display opening chart")):
            status, _, errors = self._run(self.input_args + ["--popular-openings"])

        self.assertEqual(status, 1)
        self.assertIn("Cannot display opening chart", errors)
        self.assertNotIn("Traceback", errors)


# The following class exercises the real file operations in an isolated directory.

@unittest.skipUnless(DEPS, "Requires python-chess, zstandard and pyarrow")
class CLIIntegrationTests(unittest.TestCase):

    """Verify the entry point against real compressed and processed files."""

    def setUp(self):

        """Create temporary output paths without modifying supplied datasets."""

        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.output = self.root / "sample.parquet"

    # The following test checks a complete preprocessing and analysis sequence.

    def test_sample_round_trip(self):

        """Create a real Parquet dataset and analyse it through the CLI."""

        output = StringIO()
        errors = StringIO()

        with redirect_stdout(output), redirect_stderr(errors):
            status = plytica.main([f"--raw-data={RAW}", f"--outfile={self.output}"])
            self.assertEqual(status, 0)
            self.assertTrue(self.output.is_file())
            self.assertEqual(load_games(self.output).shape, (3, 10))
            status = plytica.main([f"--datafile={self.output}", "--top10", "--time-control=blitz"])

        self.assertEqual(status, 0)
        self.assertEqual(errors.getvalue(), "")
        self.assertIn("Accepted games: 3", output.getvalue())
        self.assertIn("Alice", output.getvalue())
        self.assertIn("+8", output.getvalue())

    # The following test checks real missing and malformed processed files.

    def test_invalid_files(self):

        """Reject a missing file and an invalid Parquet file without a traceback."""

        corrupt = self.root / "corrupt.parquet"
        corrupt.write_bytes(b"Not a Parquet dataset.")

        for path in (self.output, corrupt):
            with self.subTest(path=path):
                output = StringIO()
                errors = StringIO()
                with redirect_stdout(output), redirect_stderr(errors):
                    status = plytica.main([f"--datafile={path}", "--top10", "--time-control=blitz"])

                self.assertEqual(status, 1)
                self.assertEqual(output.getvalue(), "")
                self.assertIn("Error:", errors.getvalue())
                self.assertNotIn("Traceback", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
