"""
The following module is responsible for calculating the
similarity between chess players using different metrics.
"""

import pandas as pd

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

    # Calculate the Euclidean distance using the coursework formula.

    return differences.pow(2).sum(axis=1).pow(0.5).rename("distance")
