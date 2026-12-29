"""The following module provides dataset metadata, bounded search and export helpers."""

from bisect import bisect_left
import csv
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from collections.abc import Callable, Sequence

import pandas as pd
from matplotlib.figure import Figure

from .models import GameFilters
from .players import player_names
from .validation import TIME_CONTROLS


@dataclass(frozen=True)
class DatasetSummary:
    """Store metadata calculated once for a validated dataset."""

    total: int
    names: tuple[str, ...]
    openings: int
    counts: tuple[int, ...]
    rating_range: str
    date_range: str


def describe_dataset(games: pd.DataFrame) -> DatasetSummary:
    """Calculate the overview and sorted search index once.

    :param games: Validated processed game table.
    :return: Cached dataset summary.
    """
    names = tuple(sorted(player_names(games), key=str.casefold))
    counts = games['time_control'].value_counts()
    if games.empty:
        rating_range = date_range = 'No games'
    else:
        rating_range = f"{games['game_rating'].min():g} – {games['game_rating'].max():g}"
        date_range = f"{games['timestamp'].min():%d %b %Y} – {games['timestamp'].max():%d %b %Y}"
    return DatasetSummary(len(games), names, int(games['opening'].nunique()),
                          tuple(int(counts.get(tc, 0)) for tc in TIME_CONTROLS),
                          rating_range, date_range)


def search_players(names: tuple[str, ...], query: str, limit: int = 40) -> tuple[str, ...]:
    """Find a bounded case-insensitive prefix of the cached sorted names.

    :param names: Names sorted by casefolded value.
    :param query: Player name prefix.
    :param limit: Maximum number of matches to display.
    :return: Matching original names without altering their case.
    """
    prefix = query.strip().casefold()
    start = bisect_left(names, prefix, key=str.casefold)
    matches = []
    # Inspect only the requested range, not the whole dataset.
    for index in range(start, min(start + limit, len(names))):
        name = names[index]
        if not name.casefold().startswith(prefix):
            break
        matches.append(name)
    return tuple(matches)


def optional_integer(value: str, label: str) -> int | None:
    """Convert an optional rating bound, reporting an invalid value clearly.

    :param value: Text entered by the user.
    :param label: Name of the input for error reporting.
    :return: Integer bound or None for an unbounded interval.
    :raises ValueError: If the supplied value is not an integer.
    """
    if not value.strip():
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f'{label} must be an integer or blank.') from exc


def make_filters(time_control: str | None, minimum: str, maximum: str) -> GameFilters:
    """Create the shared opening filter after checking GUI input.

    :param time_control: Supported format or None.
    :param minimum: Optional lower rating text.
    :param maximum: Optional upper rating text.
    :return: Validated selection criteria.
    :raises ValueError: If a selection or bound is invalid.
    """
    if time_control is not None and time_control not in TIME_CONTROLS:
        raise ValueError('Select bullet, blitz or rapid.')
    lower = optional_integer(minimum, 'Minimum rating')
    upper = optional_integer(maximum, 'Maximum rating')
    if lower is not None and upper is not None and lower > upper:
        raise ValueError('Minimum rating cannot exceed maximum rating.')
    return GameFilters(time_control, lower, upper)


def with_extension(path: Path, extension: str) -> Path:
    """Append the required extension if it is absent.

    :param path: User-selected destination.
    :param extension: Required suffix, including the dot.
    :return: Destination with the correct suffix.
    """
    return path if path.suffix.lower() == extension else Path(str(path) + extension)


def atomic_export(path: Path, writer: Callable[[Path], None]) -> None:
    """Write beside the destination and replace it only after success.

    :param path: Confirmed output destination.
    :param writer: Function that writes a temporary file.
    :raises OSError: If the destination cannot be written.
    """
    with NamedTemporaryFile(dir=path.parent, suffix=path.suffix, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        writer(temporary)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def export_csv(path: Path, headers: Sequence[str], rows: Sequence[Sequence]) -> None:
    """Save the displayed analysis as UTF-8 CSV with unrounded numeric values.

    :param path: Confirmed CSV destination.
    :param headers: Column names.
    :param rows: Original result values.
    """
    def write(temporary: Path) -> None:
        """Write the CSV to the temporary file."""
        with temporary.open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(headers)
            writer.writerows(rows)
    atomic_export(path, write)


def export_png(path: Path, figure: Figure) -> None:
    """Save the displayed chart at 240 DPI without changing its design.

    :param path: Confirmed PNG destination.
    :param figure: Displayed figure.
    """
    atomic_export(path, lambda temporary: figure.savefig(temporary, format='png', dpi=240))
