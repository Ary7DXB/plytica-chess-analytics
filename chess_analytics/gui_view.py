"""The following module provides the desktop presentation layer."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QComboBox, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QProgressBar,
    QPushButton, QScrollArea, QScrollBar, QSizePolicy, QStackedWidget,
    QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from .gui_theme import STYLE
from .validation import TIME_CONTROLS

PAGES = ('Overview', 'Data preparation', 'Opening explorer', 'Player progression', 'Player similarity')
DESCRIPTIONS = (
    'Your dataset, at a glance.',
    'Turn compressed PGN records into a validated analytical dataset.',
    'Discover the openings played in at least 1% of matching games.',
    'Compare the ten largest rating improvements within one time control.',
    'Find the closest players using an official similarity metric.'
)


def label(text: str, role: str = '', wrap: bool = False) -> QLabel:
    """Create a consistently styled, plain-text label."""
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setProperty('role', role)
    widget.setWordWrap(wrap)
    return widget


def button(text: str, primary: bool = False) -> QPushButton:
    """Create a standard action button with optional primary emphasis."""
    widget = QPushButton(text)
    if primary:
        widget.setProperty('role', 'primary')
    return widget


def panel(title: str = '') -> tuple[QFrame, QVBoxLayout]:
    """Create a structural panel and its layout."""
    frame = QFrame()
    frame.setObjectName('panel')
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(10)
    if title:
        layout.addWidget(label(title, 'section'))
    return frame, layout


def field(title: str, control: QWidget) -> QWidget:
    """Group a labelled input with its accessible name."""
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(5)
    caption = label(title, 'muted')
    caption.setBuddy(control)
    control.setAccessibleName(title)
    layout.addWidget(caption)
    layout.addWidget(control)
    return widget


def time_control_box(all_formats: bool = False) -> QComboBox:
    """Offer only the shared legal time-control values."""
    control = QComboBox()
    if all_formats:
        control.addItem('All formats', None)
    for name in TIME_CONTROLS:
        control.addItem(name.title(), name)
    return control


def make_table(headers: tuple[str, ...]) -> QTableWidget:
    """Create a read-only, scrollable analytical table."""
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(32)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    table.setMinimumHeight(210)
    return table


def fill_table(table: QTableWidget, rows: list[tuple]) -> None:
    """Display rows in the supplied analytical order.

    :param table: Read-only results table.
    :param rows: Formatted values for display.
    """
    table.setRowCount(len(rows))
    for row_index, row in enumerate(rows):
        for column, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            if isinstance(value, (int, float)) or column > 1:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row_index, column, item)

class ScrollableChartCanvas(FigureCanvasQTAgg):
    """Support trackpad scrolling within embedded analytical charts."""

    def __init__(self, figure: Figure, scroll_area: QScrollArea):
        """Initialise the canvas with its surrounding scroll area."""
        super().__init__(figure)
        self.scroll_area = scroll_area

    @staticmethod
    def _move_scrollbar(scrollbar: QScrollBar, distance: int) -> bool:
        """Move a scrollbar and report whether its position changed."""
        previous = scrollbar.value()
        scrollbar.setValue(previous - distance)
        return scrollbar.value() != previous

    def _workspace_scroll(self) -> QScrollArea | None:
        """Locate the outer workspace scroll area."""
        parent = self.scroll_area.parentWidget()

        while parent is not None:
            if isinstance(parent, QScrollArea):
                return parent
            parent = parent.parentWidget()

        return None

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Direct horizontal and vertical gestures to their scrollbars."""

        # The following obtains the trackpad or mouse wheel movement.
        delta = event.pixelDelta()

        if delta.isNull():
            angle = event.angleDelta()
            horizontal = round(angle.x() / 120 * 40)
            vertical = round(angle.y() / 120 * 40)
        else:
            horizontal = delta.x()
            vertical = delta.y()

        moved = False

        # The following scrolls horizontally within the chart.
        if horizontal:
            moved = self._move_scrollbar(
                self.scroll_area.horizontalScrollBar(), horizontal
            )

        # The following scrolls vertically within the workspace.
        if vertical:
            workspace = self._workspace_scroll()
            vertical_moved = False

            if workspace is not None:
                vertical_moved = self._move_scrollbar(
                    workspace.verticalScrollBar(), vertical
                )

            if not vertical_moved:
                vertical_moved = self._move_scrollbar(
                    self.scroll_area.verticalScrollBar(), vertical
                )

            moved = moved or vertical_moved

        if moved:
            event.accept()
        else:
            event.ignore()

class ChartArea(QWidget):
    """Own a single replaceable Matplotlib canvas and its empty state."""

    def __init__(self, message: str = 'Run an analysis to display its chart.'):
        """Initialise the chart placeholder and scrollable canvas."""
        super().__init__()
        self.figure = None
        self.message = label(message, 'muted', True)
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setMinimumHeight(300)
        self.scroll.hide()
        self.layout_box = QVBoxLayout(self)
        self.layout_box.setContentsMargins(0, 0, 0, 0)
        self.layout_box.addWidget(self.message, 1)
        self.layout_box.addWidget(self.scroll, 1)
        self.setMinimumHeight(300)

    def clear(self, message: str) -> None:
        """Release the previous canvas and show an explanatory message."""
        previous = self.scroll.takeWidget()
        if previous is not None:
            previous.deleteLater()
        self.figure = None
        self.scroll.hide()
        self.message.setText(message)
        self.message.show()

    def show_figure(self, figure: Figure, width: int = 620) -> None:
        """Embed a figure; allow wide opening charts to scroll horizontally."""
        self.clear('')
        self.figure = figure
        canvas = ScrollableChartCanvas(figure, self.scroll)
        canvas.setMinimumSize(width, 380 if width > 900 else 300)
        canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.scroll.setWidget(canvas)
        self.message.hide()
        self.scroll.show()
        canvas.draw_idle()


class ResultsPanel(QWidget):
    """Present a single analysis as a chart, table and export controls."""

    def __init__(self, headers: tuple[str, ...]):
        """Initialise empty results and disabled export actions."""
        super().__init__()
        self.headers = headers
        self.rows = []
        self.summary = label('No analysis run yet.', 'muted', True)
        self.table = make_table(headers)
        self.chart = ChartArea()
        self.csv_button = button('Export CSV')
        self.png_button = button('Export PNG')
        self.tabs = QTabWidget()
        self.tabs.addTab(self.chart, 'Visualisation')
        self.tabs.addTab(self.table, 'Data table')
        self.tabs.setMinimumHeight(340)
        frame, content = panel('Analysis results')
        actions = QHBoxLayout()
        actions.addWidget(self.summary, 1)
        actions.addWidget(self.csv_button)
        actions.addWidget(self.png_button)
        content.addLayout(actions)
        content.addWidget(self.tabs, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(frame)
        self.clear()

    def clear(self, message: str = 'Run an analysis to see results.') -> None:
        """Invalidate results and disable exports until the next successful run."""
        self.rows = []
        self.table.setRowCount(0)
        self.summary.setText(message)
        self.chart.clear(message)
        self.csv_button.setEnabled(False)
        self.png_button.setEnabled(False)

    def present(self, rows: list[tuple], display_rows: list[tuple], figure: Figure,
                summary: str, width: int = 620) -> None:
        """Publish completed results, retaining original values for CSV export."""
        self.clear()
        self.rows = rows
        self.summary.setText(summary)
        fill_table(self.table, display_rows)
        if rows:
            self.chart.show_figure(figure, width)
            self.csv_button.setEnabled(True)
            self.png_button.setEnabled(True)
        else:
            self.chart.clear(summary)


class ChessView(QMainWindow):
    """Define the window and reusable visual components without analytical logic."""

    def __init__(self):
        """Build the five workspaces and persistent dataset/status rail."""
        super().__init__()
        self.setWindowTitle('Plytica - Chess Analytics Studio')
        self.setStyleSheet(STYLE)
        self.resize(1240, 800)
        self.setMinimumSize(900, 620)
        root = QWidget()
        self.setCentralWidget(root)
        main = QHBoxLayout(root)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        main.addWidget(self._build_sidebar())
        workspace = QWidget()
        content = QVBoxLayout(workspace)
        content.setContentsMargins(22, 16, 22, 12)
        content.setSpacing(10)
        self.context = label('SESSION  /  No dataset loaded', 'eyebrow', True)
        content.addWidget(self.context)
        self.pages = QStackedWidget()
        for index, builder in enumerate((self._overview, self._preparation, self._openings,
                                         self._progression, self._similarity)):
            page, layout = self._page(index)
            builder(layout)
            layout.addStretch()
            self.pages.addWidget(page)
        content.addWidget(self.pages, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        content.addWidget(self.progress)
        self.status = label('Ready • Open a processed dataset or prepare a raw file.', 'status', True)
        self.status.setMinimumHeight(26)
        content.addWidget(self.status)
        main.addWidget(workspace, 1)
        self.nav_buttons[0].setChecked(True)

    def _build_sidebar(self) -> QFrame:
        """Build navigation, active-file display and dataset selection."""
        rail = QFrame()
        rail.setObjectName('rail')
        rail.setFixedWidth(226)
        layout = QVBoxLayout(rail)
        layout.setContentsMargins(16, 22, 16, 16)
        layout.setSpacing(8)
        layout.addWidget(label('♞  Plytica', 'brand'))
        layout.addWidget(label('CHESS ANALYTICS STUDIO', 'eyebrow'))
        layout.addSpacing(18)
        layout.addWidget(label('WORKSPACES', 'eyebrow'))
        self.nav_group = QButtonGroup(self)
        self.nav_buttons = []
        for index, name in enumerate(PAGES):
            action = button(f'{index + 1:02d}   {name}')
            action.setProperty('role', 'nav')
            action.setCheckable(True)
            self.nav_group.addButton(action, index)
            self.nav_buttons.append(action)
            layout.addWidget(action)
        layout.addStretch(1)
        frame, dataset = panel()
        dataset.addWidget(label('ACTIVE DATASET', 'eyebrow'))
        self.dataset_label = label('No dataset loaded', 'muted', True)
        dataset.addWidget(self.dataset_label)
        self.open_button = button('Open Parquet…', True)
        dataset.addWidget(self.open_button)
        layout.addWidget(frame)
        layout.addSpacing(10)
        layout.addWidget(label('Industrial Programming', 'muted'))
        return rail

    def _page(self, index: int) -> tuple[QScrollArea, QVBoxLayout]:
        """Create a scrollable workspace with a consistent editorial header."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(2, 8, 10, 10)
        layout.setSpacing(14)
        layout.addWidget(label(f'WORKSPACE  /  {index + 1:02d}', 'eyebrow'))
        layout.addWidget(label(PAGES[index], 'title'))
        layout.addWidget(label(DESCRIPTIONS[index], 'muted', True))
        scroll.setWidget(body)
        return scroll, layout

    def _overview(self, layout: QVBoxLayout) -> None:
        """Create summary statistics and a dataset distribution chart."""
        grid = QGridLayout()
        grid.setSpacing(10)
        self.overview_values = []
        for index, name in enumerate(('Games', 'Unique players', 'Openings')):
            frame, content = panel()
            content.addWidget(label(name, 'muted'))
            value = label('—', 'number')
            content.addWidget(value)
            self.overview_values.append(value)
            grid.addWidget(frame, 0, index)
        layout.addLayout(grid)
        frame, content = panel('Time-control distribution')
        self.overview_chart = ChartArea('Open a validated Parquet dataset to see its distribution.')
        content.addWidget(self.overview_chart)
        layout.addWidget(frame)
        frame, content = panel('Dataset scope')
        self.scope = label('No active dataset. Choose Open Parquet to begin, or prepare a raw dataset.', 'muted', True)
        self.scope.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        content.addWidget(self.scope)
        layout.addWidget(frame)

    def _preparation(self, layout: QVBoxLayout) -> None:
        """Create source/destination selection and processing output."""
        frame, content = panel('01  /  Source and destination')
        self.raw_path = QLineEdit()
        self.raw_path.setReadOnly(True)
        self.raw_path.setPlaceholderText('Select a compressed .pgn.zst file')
        self.raw_button = button('Browse…')
        self.output_path = QLineEdit()
        self.output_path.setReadOnly(True)
        self.output_path.setPlaceholderText('Choose a .parquet destination')
        self.output_button = button('Save as…')
        for title, control, action in (('Raw dataset', self.raw_path, self.raw_button),
                                       ('Processed dataset', self.output_path, self.output_button)):
            row = QHBoxLayout()
            row.addWidget(field(title, control), 1)
            row.addWidget(action, 0, Qt.AlignmentFlag.AlignBottom)
            content.addLayout(row)
        self.prepare_button = button('Preprocess dataset', True)
        content.addWidget(self.prepare_button)
        layout.addWidget(frame)
        frame, content = panel('02  /  Processing outcome')
        grid = QGridLayout()
        self.prep_values = []
        for index, name in enumerate(('Total', 'Accepted', 'Excluded', 'Rejected')):
            value = label('—', 'number')
            self.prep_values.append(value)
            grid.addWidget(label(name, 'muted'), 0, index)
            grid.addWidget(value, 1, index)
        content.addLayout(grid)
        content.addWidget(label('Excluded: unsupported time controls. Rejected: invalid metadata.', 'muted', True))
        self.prep_message = label('No preprocessing run yet.', 'muted', True)
        content.addWidget(self.prep_message)
        self.rejection_table = make_table(('Game number', 'Rejection reason'))
        content.addWidget(self.rejection_table)
        self.open_output_button = button('Open processed dataset', True)
        self.open_output_button.setEnabled(False)
        content.addWidget(self.open_output_button)
        layout.addWidget(frame)

    def _openings(self, layout: QVBoxLayout) -> None:
        """Create optional independent rating and time-control filters."""
        frame, content = panel('Configure analysis')
        row = QHBoxLayout()
        self.opening_time = time_control_box(True)
        self.minimum = QLineEdit()
        self.maximum = QLineEdit()
        for control in (self.minimum, self.maximum):
            control.setPlaceholderText('Any')
        for title, control in (('Time control', self.opening_time), ('Minimum game rating', self.minimum),
                               ('Maximum game rating', self.maximum)):
            row.addWidget(field(title, control), 1)
        content.addLayout(row)
        content.addWidget(label('Rating bounds are inclusive. Leave either bound blank for an unbounded interval.', 'muted', True))
        self.openings_button = button('Analyse openings', True)
        content.addWidget(self.openings_button)
        layout.addWidget(frame)
        self.opening_results = ResultsPanel(('Opening', 'Games', 'Percentage'))
        layout.addWidget(self.opening_results)

    def _progression(self, layout: QVBoxLayout) -> None:
        """Create the time-control selector and ranking display."""
        frame, content = panel('Configure analysis')
        self.improvement_time = time_control_box()
        self.improvement_button = button('Find top 10 players', True)
        row = QHBoxLayout()
        row.addWidget(field('Time control', self.improvement_time), 1)
        row.addWidget(self.improvement_button, 1, Qt.AlignmentFlag.AlignBottom)
        content.addLayout(row)
        content.addWidget(label('Improvement = final post-game rating minus initial pre-game rating.', 'muted', True))
        layout.addWidget(frame)
        self.improvement_results = ResultsPanel(('Rank', 'Player', 'Initial rating', 'Final rating', 'Games', 'Improvement'))
        layout.addWidget(self.improvement_results)

    def _similarity(self, layout: QVBoxLayout) -> None:
        """Create bounded player search and a legal similarity metric selector."""
        frame, content = panel('Configure analysis')
        self.player_search = QLineEdit()
        self.player_search.setPlaceholderText('Type the beginning of a player name')
        self.player_choice = QComboBox()
        self.player_choice.addItem('Select a player', None)
        self.player_choice.setMaxVisibleItems(12)
        row = QHBoxLayout()
        row.addWidget(field('Search players', self.player_search), 1)
        row.addWidget(field('Matching players', self.player_choice), 1)
        content.addLayout(row)
        self.search_message = label('Load a dataset to search players.', 'muted', True)
        content.addWidget(self.search_message)
        self.metric_selector = QComboBox()
        self.metric_selector.addItem('Time-format preferences', 'time')
        self.metric_selector.addItem('Favourite black opening', 'black')
        content.addWidget(field('Similarity metric', self.metric_selector))
        self.metric_description = label('Euclidean distance between bullet, blitz and rapid percentages. Smaller is closer.', 'muted', True)
        content.addWidget(self.metric_description)
        self.similarity_button = button('Find similar players', True)
        content.addWidget(self.similarity_button)
        layout.addWidget(frame)
        self.similarity_results = ResultsPanel(('Rank', 'Player', 'Distance'))
        layout.addWidget(self.similarity_results)

    def show_page(self, index: int) -> None:
        """Switch the selected workspace."""
        self.pages.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)

    def set_status(self, message: str, role: str = 'status') -> None:
        """Display text with the relevant semantic status styling."""
        self.status.setText(message)
        self.status.setProperty('role', role)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def set_busy(self, busy: bool) -> None:
        """Prevent conflicting actions while showing indeterminate progress."""
        self.pages.setEnabled(not busy)
        self.open_button.setEnabled(not busy)
        self.progress.setVisible(busy)

    def set_dataset_available(self, available: bool) -> None:
        """Enable only controls that can operate on a valid dataset."""
        for control in (self.openings_button, self.opening_time, self.minimum, self.maximum,
                        self.improvement_button, self.improvement_time, self.player_search,
                        self.player_choice, self.metric_selector, self.similarity_button):
            control.setEnabled(available)
        self.similarity_button.setEnabled(available and self.player_choice.currentData() is not None)

    def clear_analyses(self) -> None:
        """Invalidate all analysis results belonging to an earlier dataset."""
        for result in (self.opening_results, self.improvement_results, self.similarity_results):
            result.clear()
