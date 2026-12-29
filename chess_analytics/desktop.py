"""The following module coordinates GUI events, dataset state and shared analytics."""

from collections.abc import Callable
from pathlib import Path
import sys

import pandas as pd
from PySide6.QtCore import QThread, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from .gui_view import ChessView, ResultsPanel, fill_table
from .gui_support import (DatasetSummary, describe_dataset, search_players, make_filters,
                          with_extension, export_csv, export_png)
from .gui_theme import opening_figure, overview_figure, ranking_figure
from .gui_worker import OperationWorker
from .models import PreprocessingResult
from .openings import opening_popularity
from .players import most_improved_players
from .preprocessing import preprocess_dataset
from .similarity import most_similar, time_format_distances, black_opening_distances
from .storage import load_games
from .validation import TIME_CONTROLS

METRICS = {'time': time_format_distances, 'black': black_opening_distances}


def load_dataset(path: Path) -> tuple[pd.DataFrame, DatasetSummary]:
    """Load validated data and calculate metadata in the same worker request.

    :param path: Processed dataset path.
    :return: Validated table and cached overview.
    """
    games = load_games(path)
    return games, describe_dataset(games)


class DesktopWindow(ChessView):
    """Connect the presentation to the existing processing core."""

    def __init__(self):
        """Initialise a session without an active dataset or outstanding request."""
        super().__init__()
        self.games: pd.DataFrame | None = None
        self.dataset_path: Path | None = None
        self.metadata: DatasetSummary | None = None
        self.prepared_path: Path | None = None
        self.thread: QThread | None = None
        self.worker: OperationWorker | None = None
        self._completion = None
        self._failure = None
        self._result = None
        self._error = None
        self._connect_events()
        self._refresh_controls()

    def _connect_events(self) -> None:
        """Connect each widget to its focused event handler."""
        self.nav_group.idClicked.connect(self._navigate)
        self.open_button.clicked.connect(self.open_file)
        self.raw_button.clicked.connect(self.choose_raw)
        self.output_button.clicked.connect(self.choose_output)
        self.prepare_button.clicked.connect(self.prepare_dataset)
        self.open_output_button.clicked.connect(self.open_prepared)
        self.openings_button.clicked.connect(self.run_openings)
        self.improvement_button.clicked.connect(self.run_improvement)
        self.similarity_button.clicked.connect(self.run_similarity)
        self.player_search.textChanged.connect(self.update_player_choices)
        self.player_choice.currentIndexChanged.connect(self._player_changed)
        self.metric_selector.currentIndexChanged.connect(self._metric_changed)
        self.opening_time.currentIndexChanged.connect(self._opening_filter_changed)
        self.minimum.textChanged.connect(self._opening_filter_changed)
        self.maximum.textChanged.connect(self._opening_filter_changed)
        self.improvement_time.currentIndexChanged.connect(self._improvement_filter_changed)
        for result, name in ((self.opening_results, 'opening-popularity'),
                             (self.improvement_results, 'player-improvement'),
                             (self.similarity_results, 'player-similarity')):
            result.csv_button.clicked.connect(lambda checked=False, r=result, n=name: self.save_csv(r, n))
            result.png_button.clicked.connect(lambda checked=False, r=result, n=name: self.save_png(r, n))
            
    @Slot(int)
    def _navigate(self, index: int) -> None:
        """Switch workspaces and display relevant session guidance.

        :param index: Index of the selected workspace.
        """

        # The following switches to the selected workspace.
        previous = self.pages.currentIndex()
        self.show_page(index)

        # Preserve active operations, errors and same-page feedback.
        if self.thread is not None or previous == index:
            return

        if self.status.property('role') == 'error':
            return

        # The following provides guidance when no dataset is loaded.
        if self.games is None and index != 1:
            self.set_status('Ready • Open a processed dataset to begin.')
            return

        # The following displays guidance for the selected workspace.
        messages = (
            'Ready • Review the active dataset.',
            'Ready • Select a raw file and output destination.',
            'Ready • Configure opening analysis.',
            'Ready • Select a time control.',
            'Ready • Select a player and similarity metric.'
        )

        self.set_status(messages[index])

    def _refresh_controls(self) -> None:
        """Enable only actions whose required session inputs are available."""
        busy = self.thread is not None
        self.set_busy(busy)
        self.set_dataset_available(self.games is not None)
        self.prepare_button.setEnabled(bool(self.raw_path.text() and self.output_path.text()))
        self.open_output_button.setEnabled(self.prepared_path is not None)

    def _report_error(self, message: str) -> None:
        """Show a recoverable error inside the application."""
        self.set_status(f'Error • {message}', 'error')

    def _start(self, message: str, operation: Callable, complete: Callable,
               fail: Callable | None = None) -> None:
        """Start one request and disable conflicting actions until it finishes.

        :param message: Status text for the indeterminate loading state.
        :param operation: Callable that uses only data, not Qt widgets.
        :param complete: GUI-thread callback on success.
        :param fail: Optional GUI-thread callback to recover from a failure.
        """
        if self.thread is not None:
            return
        self._completion = complete
        self._failure = fail
        self._result = self._error = None
        self.thread = QThread(self)
        self.worker = OperationWorker(operation)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.succeeded.connect(self._capture_result)
        self.worker.failed.connect(self._capture_error)
        self.worker.finished.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self._finish)
        self.thread.finished.connect(self.thread.deleteLater)
        self.set_status(message, 'busy')
        self._refresh_controls()
        self.thread.start()

    @Slot(object)
    def _capture_result(self, result: object) -> None:
        """Store the worker result on the GUI thread."""
        self._result = result

    @Slot(str)
    def _capture_error(self, message: str) -> None:
        """Store the worker failure on the GUI thread."""
        self._error = message

    @Slot()
    def _finish(self) -> None:
        """Publish results on the GUI thread and restore the session controls."""
        result, error = self._result, self._error
        complete, fail = self._completion, self._failure
        self.thread = self.worker = None
        self._completion = self._failure = self._result = self._error = None
        try:
            if error is not None:
                if fail is not None:
                    fail()
                self._report_error(error)
            elif complete is not None:
                complete(result)
        except Exception as exc:
            # The following boundary also handles presentation failures safely.
            if fail is not None:
                fail()
            self._report_error(str(exc))
        finally:
            self._refresh_controls()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Prevent destruction of the window while a worker is still active."""
        if self.thread is not None:
            self.set_status('An operation is still running. Close the window after it finishes.', 'busy')
            event.ignore()
        else:
            event.accept()

    def open_file(self) -> None:
        """Choose a processed file; cancellation leaves the current session intact."""
        filename, _ = QFileDialog.getOpenFileName(self, 'Open processed dataset',
                                                  'data/processed', 'Parquet files (*.parquet);;All files (*)')
        if filename:
            self.load_file(Path(filename))

    def load_file(self, path: Path) -> None:
        """Validate and publish a replacement dataset asynchronously."""
        self._start(f'Loading {path.name} and indexing player names…',
                    lambda: load_dataset(path),
                    lambda result: self._publish_dataset(path, result), self._clear_dataset)

    def _clear_dataset(self) -> None:
        """Clear invalid data, choices and stale results after a failed load."""
        self.games = self.metadata = self.dataset_path = None
        self.dataset_label.setText('No dataset loaded')
        self.dataset_label.setToolTip('')
        self.context.setText('SESSION  /  No dataset loaded')
        for value in self.overview_values:
            value.setText('—')
        self.overview_chart.clear('Open a validated Parquet dataset to see its distribution.')
        self.scope.setText('No active dataset. Open another processed file to continue.')
        self.player_search.clear()
        self.update_player_choices()
        self.clear_analyses()
        self._refresh_controls()

    def _publish_dataset(self, path: Path, result: tuple) -> None:
        """Replace active data only after validation and metadata calculation succeed."""
        self.games, self.metadata = result
        self.dataset_path = path
        self.clear_analyses()
        self.opening_time.setCurrentIndex(0)
        self.minimum.clear()
        self.maximum.clear()
        self.improvement_time.setCurrentIndex(0)
        self.player_search.clear()
        self.update_player_choices()
        self.metric_selector.setCurrentIndex(0)
        meta = self.metadata
        self.dataset_label.setText(path.name)
        self.dataset_label.setToolTip(str(path))
        self.context.setText(f'SESSION  /  {meta.total:,} validated games')
        for widget, value in zip(self.overview_values, (meta.total, len(meta.names), meta.openings)):
            widget.setText(f'{value:,}')
        self.scope.setText(f'{path}\nGame rating range: {meta.rating_range}\nUTC date range: {meta.date_range}\nRequired fields validated by the storage module.')
        if meta.total:
            self.overview_chart.show_figure(overview_figure(TIME_CONTROLS, meta.counts), 450)
        else:
            self.overview_chart.clear('The validated dataset contains no accepted games.')
        self.set_status(f'Loaded {path.name} • {meta.total:,} games • Ready', 'success')

    def choose_raw(self) -> None:
        """Choose the compressed PGN file for preprocessing."""
        filename, _ = QFileDialog.getOpenFileName(self, 'Choose raw dataset', 'data/raw',
                                                  'Compressed PGN (*.pgn.zst *.zst);;All files (*)')
        if filename:
            self.raw_path.setText(filename)
            self._clear_preparation()
            self._refresh_controls()

    def choose_output(self) -> None:
        """Choose a Parquet destination, preserving inputs when cancelled."""
        path = self._save_path('Save processed dataset', 'data/processed/games.parquet',
                               'Parquet files (*.parquet)', '.parquet', confirm=False)
        if path is not None:
            self.output_path.setText(str(path))
            self._clear_preparation()
            self._refresh_controls()

    def _save_path(self, title: str, default: str, file_filter: str,
                   suffix: str, confirm: bool = True) -> Path | None:
        """Choose an output path and check overwrite after normalising its suffix."""
        filename, _ = QFileDialog.getSaveFileName(self, title, default, file_filter,
                                                  options=QFileDialog.Option.DontConfirmOverwrite)
        if not filename:
            return None
        path = with_extension(Path(filename), suffix)
        return path if not confirm or self._confirm_overwrite(path) else None

    def _confirm_overwrite(self, path: Path) -> bool:
        """Require explicit confirmation before replacing an existing destination."""
        if not path.exists() and not path.is_symlink():
            return True
        answer = QMessageBox.question(self, 'Replace existing file?',
                                      f'{path.name} already exists. Replace it?',
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def _clear_preparation(self) -> None:
        """Invalidate the previous preprocessing output when its inputs change."""
        self.prepared_path = None
        for value in self.prep_values:
            value.setText('—')
        self.rejection_table.setRowCount(0)
        self.prep_message.setText('No preprocessing run for these inputs.')
        self.open_output_button.setEnabled(False)

    def prepare_dataset(self) -> None:
        """Preprocess the selected raw dataset without loading it in the GUI."""
        if not self.raw_path.text() or not self.output_path.text():
            self._report_error('Select both a raw file and a processed destination.')
            return
        source = Path(self.raw_path.text())
        target = Path(self.output_path.text())
        if source.resolve() == target.resolve():
            self._report_error('Raw input and processed output must be different files.')
            return
        if not self._confirm_overwrite(target):
            return
        self._clear_preparation()
        self.prep_message.setText('Processing compressed game records…')
        self._start('Preprocessing raw dataset…', lambda: preprocess_dataset(source, target),
                    self._publish_preparation, self._clear_preparation)

    def _publish_preparation(self, result: PreprocessingResult) -> None:
        """Display actual preprocessing counts and bounded rejection details."""
        self.prepared_path = result.output_path
        for widget, value in zip(self.prep_values, (result.total, result.accepted,
                                                  result.excluded, result.rejected)):
            widget.setText(f'{value:,}')
        fill_table(self.rejection_table, [(r.game_number, r.reason) for r in result.rejections])
        self.prep_message.setText(f'Saved to {result.output_path}\nShowing {len(result.rejections):,} of {result.rejected:,} rejection details.')
        # The following prevents an overwritten active file from retaining old results.
        if self.dataset_path is not None and self.dataset_path.resolve() == result.output_path.resolve():
            self._clear_dataset()
        self.set_status('Preprocessing complete • Open the processed dataset to analyse it.', 'success')

    def open_prepared(self) -> None:
        """Load the successful preprocessing output into the session."""
        if self.prepared_path is not None:
            self.load_file(self.prepared_path)

    def _opening_filter_changed(self, *_args) -> None:
        """Clear results that no longer correspond to the selected filters."""
        self.opening_results.clear('Filters changed. Run the analysis to update results.')

    def _improvement_filter_changed(self, *_args) -> None:
        """Clear rankings that belong to a different time control."""
        self.improvement_results.clear('Time control changed. Run the analysis again.')

    def _player_changed(self, *_args) -> None:
        """Invalidate similarity results and require a selected legal player."""
        self.similarity_results.clear('Select a player and run the analysis.')
        self._refresh_controls()

    def _metric_changed(self, *_args) -> None:
        """Explain the chosen metric and invalidate any previous rankings."""
        if self.metric_selector.currentData() == 'time':
            message = 'Euclidean distance between bullet, blitz and rapid percentages. Smaller is closer.'
        else:
            message = 'Absolute percentage-point difference among players with the same favourite Black opening.'
        self.metric_description.setText(message)
        self._player_changed()

    def update_player_choices(self, *_args) -> None:
        """Populate a bounded dropdown from the currently loaded player index."""
        query = self.player_search.text()
        matches = search_players(self.metadata.names, query) if self.metadata is not None else ()
        self.player_choice.blockSignals(True)
        try:
            self.player_choice.clear()
            self.player_choice.addItem('Select a player', None)
            for name in matches:
                self.player_choice.addItem(name, name)
        finally:
            self.player_choice.blockSignals(False)
        self.search_message.setText(f'{len(matches)} matching choices shown (maximum 40). Refine the prefix to narrow the list.'
                                    if matches else 'No matching players.' if self.metadata is not None else 'Load a dataset to search players.')
        self._player_changed()

    def run_openings(self) -> None:
        """Validate independent filters and call the shared opening analysis."""
        if self.games is None:
            return
        try:
            filters = make_filters(self.opening_time.currentData(), self.minimum.text(), self.maximum.text())
        except ValueError as exc:
            self._report_error(str(exc))
            return
        games = self.games
        self.opening_results.clear('Analysing openings…')
        context = f'{filters.time_control or "All formats"} • Ratings {filters.min_rating if filters.min_rating is not None else "any"} to {filters.max_rating if filters.max_rating is not None else "any"}'
        self._start('Calculating opening popularity…', lambda: opening_popularity(games, filters),
                    lambda results: self._publish_openings(results, context), self.opening_results.clear)

    def _publish_openings(self, results: tuple, context: str) -> None:
        """Display the exact popularity records and the shared opening popularity chart."""
        rows = [(r.name, r.count, r.percentage) for r in results]
        display = [(r.name, f'{r.count:,}', f'{r.percentage:.2f}%') for r in results]
        summary = f'{len(rows)} qualifying openings • {context}' if rows else f'No openings meet the 1% threshold • {context}'
        self.opening_results.present(rows, display, opening_figure(results), summary,
                                     max(620, min(2400, len(rows) * 55)))
        self.set_status(f'Opening analysis complete • {len(rows)} results', 'success')

    def run_improvement(self) -> None:
        """Run the existing top-ten improvement function for a legal time control."""
        if self.games is None:
            return
        games, time_control = self.games, self.improvement_time.currentData()
        if time_control not in TIME_CONTROLS:
            self._report_error('Select a supported time control.')
            return
        self.improvement_results.clear('Calculating ratings…')
        self._start('Calculating player improvement…', lambda: most_improved_players(games, time_control),
                    lambda results: self._publish_improvement(results, time_control), self.improvement_results.clear)

    def _publish_improvement(self, results: tuple, time_control: str) -> None:
        """Display all required ranking fields and the actual rating changes."""
        rows = [(i, r.name, r.initial_rating, r.final_rating, r.games_played, r.improvement)
                for i, r in enumerate(results, 1)]
        display = [(i, name, f'{initial:,}', f'{final:,}', f'{games:,}', f'{change:+,d}')
                   for i, name, initial, final, games, change in rows]
        figure = ranking_figure([r.name for r in results], [r.improvement for r in results], 'Rating improvement')
        summary = f'{len(rows)} ranked players • {time_control.title()}' if rows else f'No players match {time_control}.'
        self.improvement_results.present(rows, display, figure, summary)
        self.set_status(f'Player improvement complete • {len(rows)} results', 'success')

    def run_similarity(self) -> None:
        """Pass the selected metric function to the shared similarity ranking."""
        if self.games is None:
            return
        name = self.player_choice.currentData()
        if name is None:
            self._report_error('Select a player from the matching choices.')
            return
        key = self.metric_selector.currentData()
        if key not in METRICS:
            self._report_error('Select a supported similarity metric.')
            return
        games, metric = self.games, METRICS[key]
        metric_name = self.metric_selector.currentText()
        self.similarity_results.clear('Comparing players…')
        self._start(f'Comparing players with {name}…', lambda: most_similar(games, name, metric),
                    lambda results: self._publish_similarity(results, name, metric_name), self.similarity_results.clear)

    def _publish_similarity(self, results: tuple, name: str, metric: str) -> None:
        """Display official distances without converting them to similarity percentages."""
        rows = [(i, r.name, r.distance) for i, r in enumerate(results, 1)]
        display = [(i, player, f'{distance:.4f}') for i, player, distance in rows]
        figure = ranking_figure([r.name for r in results], [r.distance for r in results],
                                'Distance (smaller is more similar)', similarity=True)
        summary = f'{len(rows)} matches for {name} • {metric}' if rows else f'No eligible similar players for {name} • {metric}'
        self.similarity_results.present(rows, display, figure, summary)
        self.set_status(f'Similarity analysis complete • {len(rows)} results', 'success')

    def save_csv(self, result: ResultsPanel, name: str) -> None:
        """Export the current result table without rounding its numeric data."""
        if not result.rows:
            return
        path = self._save_path('Export results', f'{name}.csv', 'CSV files (*.csv)', '.csv')
        if path is not None:
            try:
                export_csv(path, result.headers, result.rows)
                self.set_status(f'CSV exported • {path}', 'success')
            except (OSError, ValueError, RuntimeError) as exc:
                self._report_error(f'Cannot export CSV: {exc}')

    def save_png(self, result: ResultsPanel, name: str) -> None:
        """Export the displayed chart at high resolution on the GUI thread."""
        if result.chart.figure is None:
            return
        path = self._save_path('Export chart', f'{name}.png', 'PNG images (*.png)', '.png')
        if path is not None:
            try:
                export_png(path, result.chart.figure)
                self.set_status(f'Chart exported • {path}', 'success')
            except (OSError, ValueError, RuntimeError) as exc:
                self._report_error(f'Cannot export chart: {exc}')


def run_gui() -> int:
    """Launch the desktop window and return its application exit status."""
    application = QApplication(sys.argv[:1])
    application.setApplicationName('Plytica')
    window = DesktopWindow()
    window.show()
    return application.exec()
