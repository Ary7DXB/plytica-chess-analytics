"""The following module defines the visual design and chart presentation."""

from matplotlib import axes
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, StrMethodFormatter
from .charts import create_opening_chart

BG = '#1C1926'
SURFACE = '#24202F'
ELEVATED = '#2C2738'
BORDER = '#494255'
ACCENT = '#D9F0AE'
CORAL = '#F1AA96'
LAVENDER = '#A8A0C8'
TEXT = '#F5EFE7'
MUTED = '#C0B8D0'
ERROR = '#FFB3AD'

# Qt uses the platform font; no external font or icon dependency is required.
STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 13px; }}
QMainWindow, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {BG}; }}
QFrame#rail {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
QFrame#rail QLabel {{ background: transparent; }}
QLabel {{ background: transparent; }}
QLabel[role="brand"] {{ font-size: 25px; font-weight: 700; color: {ACCENT}; }}
QLabel[role="eyebrow"] {{ font-size: 11px; font-weight: 600; color: {LAVENDER}; }}
QLabel[role="title"] {{ font-size: 32px; font-weight: 700; }}
QLabel[role="section"] {{ font-size: 17px; font-weight: 600; }}
QLabel[role="muted"] {{ color: {MUTED}; }}
QLabel[role="number"] {{ font-size: 27px; font-weight: 700; color: {ACCENT}; }}
QLabel[role="status"] {{ color: {MUTED}; }}
QLabel[role="error"] {{ color: {ERROR}; }}
QLabel[role="success"] {{ color: {ACCENT}; }}
QLabel[role="busy"] {{ color: {CORAL}; }}
QFrame#panel {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#rule {{ background: {BORDER}; max-height: 1px; }}
QPushButton {{ background: {ELEVATED}; border: 1px solid {BORDER}; border-radius: 6px; padding: 9px 14px; min-height: 18px; font-weight: 500; }}
QPushButton:hover {{ background: #3B344A; border-color: {LAVENDER}; }}
QPushButton:pressed {{ background: #514660; }}
QPushButton:focus, QLineEdit:focus, QComboBox:focus, QTabBar::tab:focus {{ border: 2px solid {ACCENT}; }}
QPushButton[role="primary"] {{ background: {ACCENT}; color: {BG}; border-color: {ACCENT}; font-weight: 700; }}
QPushButton[role="primary"]:hover {{ background: #E7F8C9; }}
QPushButton[role="primary"]:pressed {{ background: #BFD68F; }}
QPushButton[role="nav"] {{ background: transparent; border: 1px solid transparent; text-align: left; padding: 10px; color: {MUTED}; }}
QPushButton[role="nav"]:hover {{ background: {ELEVATED}; }}
QPushButton[role="nav"]:checked {{ background: #393D35; border-left: 3px solid {ACCENT}; color: {ACCENT}; font-weight: 700; }}
QPushButton:disabled, QLineEdit:disabled, QComboBox:disabled {{ background: #25212F; color: #898294; border-color: #3B3445; }}
QLineEdit, QComboBox {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 6px; padding: 8px 10px; min-height: 18px; selection-background-color: #555041; }}
QComboBox::drop-down {{ width: 24px; border: 0; }}
QComboBox QAbstractItemView {{ background: {ELEVATED}; color: {TEXT}; selection-background-color: #48483D; selection-color: {ACCENT}; border: 1px solid {BORDER}; }}
QTableWidget {{ background: {SURFACE}; alternate-background-color: {ELEVATED}; border: 1px solid {BORDER}; border-radius: 6px; gridline-color: {BORDER}; selection-background-color: #414438; selection-color: {TEXT}; }}
QHeaderView::section {{ background: {ELEVATED}; color: {MUTED}; padding: 9px; border: 0; border-bottom: 1px solid {BORDER}; font-weight: 600; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 6px; }}
QTabBar::tab {{ background: {SURFACE}; padding: 8px 18px; border-bottom: 2px solid transparent; color: {MUTED}; }}
QTabBar::tab:selected {{ color: {ACCENT}; border-bottom-color: {ACCENT}; }}
QProgressBar {{ background: {ELEVATED}; border: 0; border-radius: 3px; max-height: 5px; }}
QProgressBar::chunk {{ background: {ACCENT}; }}
QScrollBar:vertical {{ background: {BG}; width: 10px; }}
QScrollBar:horizontal {{ background: {BG}; height: 10px; }}
QScrollBar::handle {{ background: {BORDER}; border-radius: 4px; min-height: 22px; min-width: 22px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
"""


def style_figure(figure: Figure, grid_axis: str = 'y') -> Figure:
    """Apply shared chart colours, labels and contrast without altering data.

    :param figure: Figure to style.
    :param grid_axis: Axis that should have grid lines.
    :return: Styled figure.
    """
    figure.set_facecolor(SURFACE)
    for axes in figure.axes:
        axes.set_facecolor(SURFACE)
        axes.title.set_color(TEXT)
        axes.title.set_fontsize(12)
        axes.xaxis.label.set_color(MUTED)
        axes.yaxis.label.set_color(MUTED)
        axes.tick_params(colors=MUTED, labelsize=9, length=0)
        for spine in axes.spines.values():
            spine.set_color(BORDER)
        axes.spines['top'].set_visible(False)
        axes.spines['right'].set_visible(False)
        axes.set_axisbelow(True)
        axes.grid(False)
        axes.grid(axis=grid_axis, color=BORDER, alpha=0.65, linewidth=0.6)
        for text in axes.texts:
            text.set_color(TEXT)
        for bar in axes.patches:
            bar.set_facecolor(ACCENT if bar.get_width() >= 0 and bar.get_height() >= 0 else CORAL)
    return figure


def opening_figure(results: tuple) -> Figure:
    """Reuse the shared opening popularity chart with Plytica styling and original axes.

    :param results: Opening popularity records.
    :return: Styled chart retaining the required x/y orientation.
    """
    figure = create_opening_chart(results)
    style_figure(figure)
    axes = figure.axes[0]
    for index, bar in enumerate(axes.patches):
        bar.set_facecolor(ACCENT if index == 0 else LAVENDER)
    return figure


def overview_figure(formats: tuple[str, ...], counts: tuple[int, ...]) -> Figure:
    """Show the actual number of games per time control.

    :param formats: Supported time-control names.
    :param counts: Matching counts from the cached dataset summary.
    :return: Time-control distribution figure.
    """
    figure = Figure(figsize=(6, 3.2), layout='constrained')
    axes = figure.add_subplot(111)
    bars = axes.bar([name.title() for name in formats], counts, width=.55)
    axes.set_ylabel('Games')
    axes.set_ylim(0, max(max(counts, default=0) * 1.2, 1))
    # The following ensures that game counts use whole-number axis ticks.
    axes.yaxis.set_major_locator(MaxNLocator(integer=True))
    axes.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    axes.bar_label(bars, labels=[f'{count:,}' for count in counts], padding=5, fontsize=9)
    style_figure(figure)
    for bar, colour in zip(bars, (LAVENDER, ACCENT, CORAL)):
        bar.set_facecolor(colour)
    return figure


def ranking_figure(names: list[str], values: list[float], label: str,
                   similarity: bool = False) -> Figure:
    """Display ordered improvement or distance without inventing new metrics.

    :param names: Ranked player names.
    :param values: Official improvement or distance values.
    :param label: Axis label describing the metric.
    :param similarity: True for non-negative distance rankings.
    :return: Styled horizontal bar chart.
    """
    figure = Figure(figsize=(8, 4.2), layout='constrained')
    axes = figure.add_subplot(111)
    positions = list(range(len(names)))
    bars = axes.barh(positions, values, height=.58)
    axes.set_yticks(positions, names)
    axes.invert_yaxis()
    axes.set_xlabel(label)
    axes.axvline(0, color=BORDER, linewidth=1)
    axes.margins(x=.22)
    if similarity:
        axes.set_xlim(left=0, right=max(max(values, default=0) * 1.22, .01))
    labels = [f'{value:.4f}' if similarity else f'{value:+,d}' for value in values]
    axes.bar_label(bars, labels=labels, padding=4, fontsize=9)
    style_figure(figure, 'x')
    for index, (bar, value) in enumerate(zip(bars, values)):
        bar.set_facecolor(CORAL if value < 0 else ACCENT if index == 0 else LAVENDER)
    return figure
