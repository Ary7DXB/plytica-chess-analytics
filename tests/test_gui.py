"""Tests for desktop helpers, chart rendering and GUI session behaviour."""

import csv
import importlib.util
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg

from chess_analytics.gui_support import (describe_dataset, search_players, make_filters,
                                         with_extension, export_csv, export_png, atomic_export)
from chess_analytics.gui_theme import opening_figure, ranking_figure, overview_figure
from chess_analytics.models import GameFilters, OpeningPopularity, PreprocessingResult, RejectedGame
from chess_analytics.openings import opening_popularity
from chess_analytics.players import most_improved_players
from chess_analytics.similarity import most_similar, time_format_distances, black_opening_distances
from chess_analytics.validation import TIME_CONTROLS

SAMPLES = Path(__file__).resolve().parents[1] / 'data' / 'samples'


def sample_games() -> pd.DataFrame:
    """Load the committed expected records as an independent test fixture."""
    games = pd.read_csv(SAMPLES / 'expected_processed.csv')
    games['timestamp'] = pd.to_datetime(games['timestamp'], utc=True)
    return games


class DesktopHelperTests(unittest.TestCase):
    """Verify GUI-specific logic without requiring a graphical environment."""

    def test_metadata_and_search(self):
        """Count the real sample metadata and restrict search to legal names."""
        metadata = describe_dataset(sample_games())
        self.assertEqual(metadata.total, 3)
        self.assertEqual(metadata.openings, 3)
        self.assertEqual(metadata.counts, (1, 1, 1))
        self.assertEqual(metadata.names, ('Alice', 'Bob', 'Carol', 'Dan'))
        self.assertEqual(search_players(metadata.names, 'aL'), ('Alice',))
        self.assertEqual(search_players(metadata.names, 'unknown'), ())
        self.assertEqual(search_players(metadata.names, '', 2), ('Alice', 'Bob'))

    def test_bounded_search(self):
        """Return a fixed-size prefix instead of populating a massive dropdown."""
        names = tuple(f'Player{i:06d}' for i in range(100000))
        self.assertEqual(len(search_players(names, 'PLAYER')), 40)
        self.assertEqual(search_players(names, 'Player099999'), ('Player099999',))

    def test_empty_metadata(self):
        """Represent a valid empty dataset without calculating invalid extrema."""
        metadata = describe_dataset(sample_games().iloc[:0])
        self.assertEqual(metadata.total, 0)
        self.assertEqual(metadata.names, ())
        self.assertEqual(metadata.rating_range, 'No games')

    def test_filters(self):
        """Allow optional bounds independently and reject illegal selections."""
        self.assertEqual(make_filters(None, '', ''), GameFilters())
        self.assertEqual(make_filters('blitz', '1200', ''), GameFilters('blitz', 1200))
        self.assertEqual(make_filters(None, '', '1800'), GameFilters(max_rating=1800))
        for args in (('rapid', '1800', '1200'), ('blitz', '12.5', ''), ('invalid', '', '')):
            with self.subTest(args=args), self.assertRaises(ValueError):
                make_filters(*args)

    def test_chart_values(self):
        """Keep the official opening percentages and ranking values unchanged."""
        results = opening_popularity(sample_games())
        figure = opening_figure(results)
        FigureCanvasAgg(figure).draw()
        self.assertEqual([bar.get_height() for bar in figure.axes[0].patches],
                         [result.percentage for result in results])
        self.assertEqual(figure.axes[0].get_xlabel(), 'Opening')
        ranking = ranking_figure(['A', 'B'], [8, -3], 'Rating improvement')
        FigureCanvasAgg(ranking).draw()
        self.assertEqual([bar.get_width() for bar in ranking.axes[0].patches], [8, -3])
        similarity = ranking_figure(['A', 'B'], [0., 2.5], 'Distance', True)
        FigureCanvasAgg(similarity).draw()
        self.assertEqual([bar.get_width() for bar in similarity.axes[0].patches], [0., 2.5])

    def test_exports(self):
        """Export exact CSV values and a valid PNG to an isolated directory."""
        with TemporaryDirectory() as folder:
            root = Path(folder)
            destination = with_extension(root / 'results', '.csv')
            export_csv(destination, ('Player', 'Distance'), [('Alice', 1.23456789)])
            with destination.open(encoding='utf-8-sig', newline='') as stream:
                self.assertEqual(list(csv.reader(stream)), [['Player', 'Distance'], ['Alice', '1.23456789']])
            image = root / 'distribution.png'
            export_png(image, overview_figure(TIME_CONTROLS, (1, 1, 1)))
            self.assertEqual(image.read_bytes()[:8], b'\x89PNG\r\n\x1a\n')

    def test_failed_export_preserves_destination(self):
        """An interrupted export must not replace an existing file."""
        with TemporaryDirectory() as folder:
            destination = Path(folder) / 'results.csv'
            destination.write_text('original')
            def fail(temporary):
                """Simulate an interrupted write."""
                temporary.write_text('partial')
                raise OSError('Cannot write')
            with self.assertRaises(OSError):
                atomic_export(destination, fail)
            self.assertEqual(destination.read_text(), 'original')
            self.assertEqual(list(Path(folder).iterdir()), [destination])


# The following tests require Qt, but not the large dataset or a display server.
QT_AVAILABLE = importlib.util.find_spec('PySide6') is not None
if QT_AVAILABLE:
    from PySide6.QtWidgets import QApplication
    from chess_analytics.desktop import DesktopWindow


@unittest.skipUnless(QT_AVAILABLE, 'PySide6 and the Qt Matplotlib backend are required')
class DesktopSessionTests(unittest.TestCase):
    """Exercise actual widgets, signals, workers and shared core operations."""

    @classmethod
    def setUpClass(cls):
        """Create one QApplication for all widget tests."""
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        """Build a fresh session and a validated fixture."""
        self.window = DesktopWindow()
        self.games = sample_games()
        self.metadata = describe_dataset(self.games)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        """Complete any active request before disposing of the window."""
        self._wait()
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def _wait(self):
        """Process queued worker signals until the request finishes."""
        deadline = time.monotonic() + 15
        while self.window.thread is not None and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.01)
        self.assertIsNone(self.window.thread, 'Worker did not finish')
        self.app.processEvents()

    def _load(self):
        """Publish the sample through the real worker and GUI callback."""
        with patch('chess_analytics.desktop.load_dataset', return_value=(self.games, self.metadata)):
            self.window.load_file(Path('sample.parquet'))
            self._wait()
        self.assertIs(self.window.games, self.games)

    def test_initial_state(self):
        """Check disabled analysis controls, navigation and legal time controls."""
        # Preserve the inherited Qt paint-device method.
        self.assertTrue(callable(self.window.metric))
        self.assertFalse(self.window.openings_button.isEnabled())
        self.assertFalse(self.window.improvement_button.isEnabled())
        self.assertFalse(self.window.similarity_button.isEnabled())
        self.assertEqual(self.window.pages.count(), 5)
        self.assertEqual([self.window.improvement_time.itemData(i) for i in range(3)], list(TIME_CONTROLS))
        self.window.nav_buttons[2].click()
        self.assertEqual(self.window.pages.currentIndex(), 2)

    def test_opening_filters_and_export(self):
        """Compare GUI rows with the core for independent and combined filters."""
        self._load()
        for tc, lower, upper in ((None, '', ''), ('blitz', '', ''), (None, '1550', ''),
                                 (None, '', '1551'), ('blitz', '1550', '1551')):
            with self.subTest(tc=tc, lower=lower, upper=upper):
                self.window.opening_time.setCurrentIndex(0 if tc is None else self.window.opening_time.findData(tc))
                self.window.minimum.setText(lower)
                self.window.maximum.setText(upper)
                self.window.run_openings()
                self._wait()
                expected = opening_popularity(self.games, make_filters(tc, lower, upper))
                self.assertEqual(self.window.opening_results.rows, [(r.name, r.count, r.percentage) for r in expected])
        with TemporaryDirectory() as folder:
            target = Path(folder) / 'results.csv'
            with patch.object(self.window, '_save_path', return_value=target):
                self.window.save_csv(self.window.opening_results, 'openings')
            self.assertTrue(target.is_file())

    def test_improvement_all_formats(self):
        """Render and compare rankings for every permitted time control."""
        self._load()
        for tc in TIME_CONTROLS:
            self.window.improvement_time.setCurrentIndex(self.window.improvement_time.findData(tc))
            self.window.run_improvement()
            self._wait()
            expected = most_improved_players(self.games, tc)
            self.assertEqual(self.window.improvement_results.rows,
                             [(i, r.name, r.initial_rating, r.final_rating, r.games_played, r.improvement)
                              for i, r in enumerate(expected, 1)])

    def test_similarity_metrics_and_legal_choices(self):
        """Reject nonexistent names and compare both metrics against the core."""
        self._load()
        self.window.player_search.setText('Unknown')
        self.assertEqual(self.window.player_choice.count(), 1)
        self.assertFalse(self.window.similarity_button.isEnabled())
        self.window.player_search.setText('ali')
        self.window.player_choice.setCurrentIndex(1)
        self.assertEqual(self.window.player_choice.currentData(), 'Alice')
        for index, metric in enumerate((time_format_distances, black_opening_distances)):
            self.window.metric_selector.setCurrentIndex(index)
            self.window.run_similarity()
            self._wait()
            expected = most_similar(self.games, 'Alice', metric)
            self.assertEqual(self.window.similarity_results.rows,
                             [(i, r.name, r.distance) for i, r in enumerate(expected, 1)])

    def test_cancel_failure_and_recovery(self):
        """Preserve cancelled requests and clear failed loads before recovery."""
        self._load()
        self.window.run_openings()
        self._wait()
        old = list(self.window.opening_results.rows)
        with patch('chess_analytics.desktop.QFileDialog.getOpenFileName', return_value=('', '')):
            self.window.open_file()
        self.assertEqual(self.window.opening_results.rows, old)
        with patch('chess_analytics.desktop.load_dataset', side_effect=ValueError('Malformed dataset')):
            self.window.load_file(Path('corrupt.parquet'))
            self._wait()
        self.assertIsNone(self.window.games)
        self.assertFalse(self.window.openings_button.isEnabled())
        self.assertEqual(self.window.opening_results.rows, [])
        self.assertIn('Malformed dataset', self.window.status.text())
        self._load()
        self.assertTrue(self.window.openings_button.isEnabled())

    def test_invalid_rating_and_empty_result(self):
        """Report invalid bounds and treat an empty selection as success."""
        self._load()
        self.window.minimum.setText('1800')
        self.window.maximum.setText('1200')
        self.window.run_openings()
        self.assertIsNone(self.window.thread)
        self.assertIn('Minimum rating', self.window.status.text())
        self.window.maximum.clear()
        self.window.minimum.setText('3000')
        self.window.run_openings()
        self._wait()
        self.assertEqual(self.window.opening_results.rows, [])
        self.assertIn('No openings', self.window.opening_results.summary.text())
        self.assertFalse(self.window.opening_results.png_button.isEnabled())

    def test_preprocessing_dispatch(self):
        """Display preprocessing counts and rejection details from the shared result."""
        with TemporaryDirectory() as folder:
            target = Path(folder) / 'sample.parquet'
            result = PreprocessingResult(5, 3, 1, 1, (RejectedGame(5, 'Missing WhiteElo'),), target)
            self.window.raw_path.setText(str(SAMPLES / 'synthetic_games.pgn.zst'))
            self.window.output_path.setText(str(target))
            with patch('chess_analytics.desktop.preprocess_dataset', return_value=result) as preprocess:
                self.window.prepare_dataset()
                self._wait()
                preprocess.assert_called_once_with(SAMPLES / 'synthetic_games.pgn.zst', target)
            self.assertEqual([value.text() for value in self.window.prep_values], ['5', '3', '1', '1'])
            self.assertEqual(self.window.rejection_table.rowCount(), 1)
            self.assertTrue(self.window.open_output_button.isEnabled())

    def test_dataset_replacement(self):
        """Clear obsolete rankings and player choices when the dataset changes."""
        self._load()
        self.window.run_improvement()
        self._wait()
        replacement = self.games.iloc[[1]]
        metadata = describe_dataset(replacement)
        with patch('chess_analytics.desktop.load_dataset', return_value=(replacement, metadata)):
            self.window.load_file(Path('replacement.parquet'))
            self._wait()
        self.assertEqual(self.window.improvement_results.rows, [])
        self.window.player_search.setText('Bob')
        self.assertEqual(self.window.player_choice.count(), 1)
        self.assertEqual(self.window.overview_values[0].text(), '1')


    def test_cancel_export_and_overwrite(self):
        """Keep existing results and files when the user declines replacement."""
        self._load()
        self.window.run_openings()
        self._wait()
        rows = list(self.window.opening_results.rows)
        with TemporaryDirectory() as folder:
            target = Path(folder) / 'results.csv'
            target.write_text('original')
            with patch('chess_analytics.desktop.QFileDialog.getSaveFileName', return_value=(str(target), '')), \
                 patch.object(self.window, '_confirm_overwrite', return_value=False):
                self.window.save_csv(self.window.opening_results, 'openings')
            self.assertEqual(target.read_text(), 'original')
            self.assertEqual(self.window.opening_results.rows, rows)
            image = Path(folder) / 'chart.png'
            with patch.object(self.window, '_save_path', return_value=image):
                self.window.save_png(self.window.opening_results, 'openings')
            self.assertEqual(image.read_bytes()[:8], b'\x89PNG\r\n\x1a\n')

    def test_entry_point(self):
        """Verify that the existing CLI entry point selects the desktop interface."""
        import plytica
        with patch('chess_analytics.desktop.run_gui', return_value=0) as launch:
            self.assertEqual(plytica.main([]), 0)
            launch.assert_called_once_with()

    @unittest.skipUnless(all(importlib.util.find_spec(name) is not None
                            for name in ('chess', 'zstandard', 'pyarrow')),
                         'Requires the project file-processing dependencies')
    def test_real_preprocessing_and_load(self):
        """Preprocess the committed compressed sample, then load and analyse it."""
        with TemporaryDirectory() as folder:
            target = Path(folder) / 'sample.parquet'
            self.window.raw_path.setText(str(SAMPLES / 'synthetic_games.pgn.zst'))
            self.window.output_path.setText(str(target))
            self.window.prepare_dataset()
            self._wait()
            self.assertTrue(target.is_file())
            self.assertEqual(self.window.prepared_path, target)
            self.window.open_prepared()
            self._wait()
            self.assertEqual(self.window.games.shape, (3, 10))
            self.window.run_openings()
            self._wait()
            self.assertEqual(len(self.window.opening_results.rows), 3)
            corrupt = Path(folder) / 'broken.parquet'
            corrupt.write_bytes(b'not parquet')
            self.window.load_file(corrupt)
            self._wait()
            self.assertIsNone(self.window.games)
            self.window.load_file(target)
            self._wait()
            self.assertEqual(self.window.games.shape, (3, 10))


if __name__ == '__main__':
    unittest.main()
