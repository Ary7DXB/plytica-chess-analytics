"""
The following module is responsible for calculating the
similarity between chess players using different metrics.
"""

from collections.abc import Callable

import pandas as pd

from .models import SimilarityResult
from .validation import TIME_CONTROLS

# The following function calculates each player's time-format preferences.

def time_format_percentages(games: pd.DataFrame) -> pd.DataFrame:

    """
    Calculates the percentages of bullet, blitz and rapid games
    played by each player as either White or Black.

    :param games: Validated processed game table.
    :return: DataFrame containing player names and time-format percentages.
    :raises ValueError: If required columns or time controls are invalid.
    """

    # The following set defines the columns required for time-format analysis.

    required = {"white_player", "black_player", "time_control"}

    # Check whether the required columns exist in the dataset.

    if not required.issubset(games.columns):
        raise ValueError(
            "Game table is missing required time-format analysis columns."
        )

    # Check whether the dataset contains unsupported time controls.

    if not games["time_control"].isin(TIME_CONTROLS).all():
        raise ValueError("Game table contains an unsupported time control.")

    # Return an empty table if no games are available.

    if games.empty:

        return pd.DataFrame(
            columns=list(TIME_CONTROLS),
            index=pd.Index([], name="player"),
            dtype=float
        )

    # The following operations select the appearances of both player colours.

    white = games.loc[:, ["white_player", "time_control"]].rename(
        columns={"white_player": "player"}
    )

    black = games.loc[:, ["black_player", "time_control"]].rename(
        columns={"black_player": "player"}
    )

    # Combine both player colours into a single table.

    appearances = pd.concat([white, black], ignore_index=True)

    # The following operation counts each player's games by time control.

    counts = appearances.groupby(
        ["player", "time_control"], sort=True
    ).size().unstack(fill_value=0)

    # Ensure that all supported time controls are represented.

    counts = counts.reindex(
        columns=list(TIME_CONTROLS), fill_value=0
    ).astype(float)

    # Calculate the percentage of games played within each time control.

    return counts.div(counts.sum(axis=1), axis=0) * 100


# The following function calculates time-format similarity distances.

def time_format_distances(games: pd.DataFrame,
                          name: str) -> pd.Series:

    """
    Calculates the Euclidean distance between the selected player's
    time-format preferences and those of every player in the dataset.

    :param games: Validated processed game table.
    :param name: Name of the selected player.
    :return: Series containing player names and similarity distances.
    :raises ValueError: If the player or required game data is invalid.
    """

    # The following operation calculates the time-format preferences.

    percentages = time_format_percentages(games)

    # Check whether the selected player exists in the dataset.

    if not isinstance(name, str) or name not in percentages.index:
        raise ValueError(f"Unknown player: {name!r}.")

    # The following operation calculates the differences
    # between the selected player and every other player.

    differences = percentages.sub(
        percentages.loc[name], axis="columns"
    )

    # Calculate the Euclidean distance using the Euclidean distance formula.

    return differences.pow(2).sum(axis=1).pow(0.5).rename("distance")

# The following function identifies each player's favourite opening as Black.

def black_opening_preferences(games: pd.DataFrame) -> pd.DataFrame:

    """
    Identifies each player's most frequently played opening as Black
    and calculates its percentage of their total games played as Black.

    Tied opening counts are resolved alphabetically.

    :param games: Validated processed game table.
    :return: DataFrame containing favourite openings and percentages,
             indexed by player name.
    :raises ValueError: If required columns are missing.
    """

    # The following condition checks whether the required columns exist.

    if not {"black_player", "opening"}.issubset(games.columns):
        raise ValueError(
            "Game table is missing required Black-opening analysis columns."
        )

    # Return an empty preference table if no games are available.

    if games.empty:

        return pd.DataFrame(
            {
                "favourite_opening": pd.Series(dtype=str),
                "percentage": pd.Series(dtype=float)
            },
            index=pd.Index([], name="player")
        )

    # The following operation counts each opening played by each Black player.

    counts = games.groupby(
        ["black_player", "opening"],
        as_index=False,
        sort=False
    ).size()

    counts = counts.rename(columns={"size": "count"})

    # The following operation calculates each player's total Black games.

    counts["total"] = counts.groupby(
        "black_player"
    )["count"].transform("sum")

    # Sort openings by frequency and alphabetically when counts are equal.

    ordered = counts.sort_values(
        by=["count", "opening"],
        ascending=[False, True]
    )

    # Retain only the most frequently played opening for each player.

    favourites = ordered.drop_duplicates(
        subset="black_player",
        keep="first"
    ).copy()

    # Calculate the favourite opening percentage using all Black games.

    favourites["percentage"] = (
        favourites["count"].astype(float) * 100
        / favourites["total"]
    )

    # The following operation gives the result meaningful column names.

    favourites = favourites.rename(
        columns={
            "black_player": "player",
            "opening": "favourite_opening"
        }
    )

    # Return the favourite openings and percentages indexed by player name.

    return favourites.set_index("player")[
        ["favourite_opening", "percentage"]
    ].sort_index()


# The following function calculates Black-opening similarity distances.

def black_opening_distances(games: pd.DataFrame,
                            name: str) -> pd.Series:

    """
    Calculates similarity distances between the selected player and
    players sharing the same favourite opening when playing as Black.

    :param games: Validated processed game table.
    :param name: Name of the selected player.
    :return: Series containing eligible player names and distances.
             Empty if the selected player has never played as Black.
    :raises ValueError: If the selected player is unknown or required
                        columns are missing.
    """

    # The following condition checks whether player columns exist.

    if not {"white_player", "black_player"}.issubset(games.columns):
        raise ValueError(
            "Game table must contain white_player and black_player."
        )

    # Check whether the selected player exists in either colour.

    if not isinstance(name, str) or not (
        games["white_player"].eq(name).any()
        or games["black_player"].eq(name).any()
    ):
        raise ValueError(f"Unknown player: {name!r}.")

    # The following operation identifies the Black-opening preferences.

    preferences = black_opening_preferences(games)

    # Return empty distances if the selected player has never played as Black.

    if name not in preferences.index:

        return pd.Series(
            index=preferences.index[:0],
            dtype=float,
            name="distance"
        )

    # The following attributes store the selected player's opening preferences.

    target_opening = preferences.loc[name, "favourite_opening"]
    target_percentage = preferences.loc[name, "percentage"]

    # Select only players sharing the same favourite opening.

    eligible = preferences.loc[
        preferences["favourite_opening"].eq(target_opening)
    ]

    # Calculate the absolute difference between the opening percentages.

    return (
        eligible["percentage"] - target_percentage
    ).abs().rename("distance")


# The following function identifies the ten most similar players.

def most_similar(
        games: pd.DataFrame,
        name: str,
        metric: Callable[[pd.DataFrame, str], pd.Series]
) -> tuple[SimilarityResult, ...]:

    """
    Identifies the ten most similar players using the supplied
    similarity metric.

    The metric must return a Series indexed by unique player names,
    containing finite non-negative distances for eligible players.

    :param games: Validated processed game table.
    :param name: Name of the selected player.
    :param metric: Function used to calculate similarity distances.
    :return: Tuple of up to ten similarity results ordered by distance.
    :raises ValueError: If the selected metric or its results are invalid,
                        or the metric rejects the selected player.
    """

    # The following condition checks whether a metric function was supplied.

    if not callable(metric):
        raise ValueError("Similarity metric must be a callable function.")

    # The following operation calculates distances using the supplied metric.

    distances = metric(games, name)

    # Check whether the metric returned a valid Series.

    if not isinstance(distances, pd.Series):
        raise ValueError("Similarity metric must return a pandas Series.")

    if not distances.index.is_unique or distances.index.hasnans:
        raise ValueError("Similarity metric must return unique player names.")

    # Return an empty result if no eligible distances are available.

    if distances.empty:
        return ()

    # The following condition validates the calculated distances.

    if (
        not pd.api.types.is_numeric_dtype(distances.dtype)
        or pd.api.types.is_bool_dtype(distances.dtype)
        or pd.api.types.is_complex_dtype(distances.dtype)
        or distances.isna().any()
        or distances.lt(0).any()
        or distances.eq(float("inf")).any()
    ):
        raise ValueError(
            "Similarity distances must be finite non-negative numbers."
        )

    # Remove the selected player from their own similarity results.

    candidates = distances.drop(index=name, errors="ignore")

    # The following operations rank players by distance,
    # using alphabetical order to resolve equal distances.

    ranked = candidates.sort_index().sort_values(
        kind="stable"
    ).head(10)

    # Convert the ranked players into immutable similarity results.

    return tuple(
        SimilarityResult(
            name=str(player),
            distance=float(distance)
        )
        for player, distance in ranked.items()
    )


