"""
The following module is responsible for filtering chess games and
calculating opening popularity independently of the user interface.
"""

from numbers import Integral
import pandas as pd

from .models import GameFilters, OpeningPopularity
from .validation import TIME_CONTROLS


# The following function rejects invalid filter combinations.

def _validate_filters(filters: GameFilters) -> None:

    """Check supported time control and integer rating interval.

    :param filters: Optional selection criteria.
    :raises ValueError: If the selection criteria are invalid.
    """

    # Check whether the specified time control is supported.

    if filters.time_control is not None and filters.time_control not in TIME_CONTROLS:
        raise ValueError("Time control must be bullet, blitz or rapid.")

    # Ensure that the specified rating boundaries are integers and not Boolean values.

    for name, value in (("Minimum", filters.min_rating), ("Maximum", filters.max_rating)):
        if value is not None and (isinstance(value, bool) or not isinstance(value, Integral)):
            raise ValueError(f"{name} rating must be an integer.")

    # Ensure that the minimum rating does not exceed the maximum rating.

    if (filters.min_rating is not None and filters.max_rating is not None
            and filters.min_rating > filters.max_rating):
        raise ValueError("Minimum rating cannot exceed maximum rating.")


# The following function applies all supplied filters without changing the source.

def filter_games(games: pd.DataFrame, filters: GameFilters | None = None) -> pd.DataFrame:

    """Select games satisfying the optional inclusive filter bounds.

    :param games: Validated processed game table.
    :param filters: Filter values, or None for all games.
    :return: Independent filtered DataFrame in source order.
    :raises ValueError: If filters or required columns are invalid.
    """

    # Use the default filter values if no filters have been specified.

    filters = filters if filters is not None else GameFilters()

    # Validate the supplied filtering criteria.

    _validate_filters(filters)

    # Check whether the dataset contains all the required columns.

    if not {"time_control", "game_rating", "opening"}.issubset(games.columns):
        raise ValueError("Game table must contain time_control, game_rating and opening.")

    # Initialise a Boolean mask that initially includes all games.

    mask = pd.Series(True, index=games.index, dtype=bool)

    # Filter games according to the specified time control.

    if filters.time_control is not None:
        mask &= games["time_control"].eq(filters.time_control)

    # Apply the inclusive minimum rating boundary if specified.

    if filters.min_rating is not None:
        mask &= games["game_rating"].ge(filters.min_rating)

    # Apply the inclusive maximum rating boundary if specified.

    if filters.max_rating is not None:
        mask &= games["game_rating"].le(filters.max_rating)

    # Return an independent copy of the filtered games in their original order.

    return games.loc[mask].copy()


# The following function counts openings within the filtered population.

def opening_popularity(games: pd.DataFrame, filters: GameFilters | None = None) -> tuple[OpeningPopularity, ...]:

    """Return openings used in at least one percent of matching games.

    :param games: Validated processed game table.
    :param filters: Optional filtering criteria.
    :return: Immutable results ordered by count descending, then name ascending.
    :raises ValueError: If filters or required data are invalid.
    """

    # Apply the supplied filters and determine the total number of matching games.

    selected = filter_games(games, filters)
    total = len(selected)

    # Return an empty tuple if no games match the supplied filters.

    if not total:
        return ()

    # Ensure that all selected games contain an opening name.

    if selected["opening"].isna().any():
        raise ValueError("Selected games contain missing opening names.")

    # Count the number of games featuring each opening.

    counts = selected["opening"].value_counts()

    # Calculate the popularity percentage of openings used in at least 1% of matching games.
    # Integer comparison avoids a rounding error at the exact one-percent boundary.

    results = [OpeningPopularity(str(name), int(count), int(count) * 100 / total)
               for name, count in counts.items() if int(count) * 100 >= total]

    # Sort results by count in descending order and alphabetically when counts are equal.
    # Return the sorted results as an immutable tuple.
    
    return tuple(sorted(results, key=lambda result: (-result.count, result.name)))