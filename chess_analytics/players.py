"""
The following module is responsible for analysing individual
chess players independently of the user interface.
"""

import pandas as pd


# The following function identifies all unique players in the dataset.

def player_names(games: pd.DataFrame) -> tuple[str, ...]:

    """
    Returns the unique names of players appearing as either White
    or Black in the processed dataset.

    :param games: Validated processed game table.
    :return: Tuple of unique player names in alphabetical order.
    :raises ValueError: If the required player columns are missing.
    """

    # The following condition checks whether the required columns exist.

    if not {"white_player", "black_player"}.issubset(games.columns):
        raise ValueError("Game table must contain white_player and black_player.")

    # The following operation combines the unique names of both players.

    names = set(games["white_player"]) | set(games["black_player"])

    # Return the player names in alphabetical order.

    return tuple(sorted(names))


# The following function converts chess games into individual player appearances.

def player_appearances(games: pd.DataFrame) -> pd.DataFrame:

    """
    Creates a table containing an individual appearance for each
    player participating in a chess game.

    The original source position is retained to allow consistent
    ordering when multiple games have identical timestamps.

    :param games: Validated processed game table.
    :return: Independent DataFrame containing both player appearances.
    :raises ValueError: If required player analysis columns are missing.
    """

    # The following set defines the columns required for player analysis.

    required = {"white_player", "black_player",
                "white_pre_rating", "black_pre_rating",
                "white_post_rating", "black_post_rating",
                "time_control", "timestamp"}

    # Check whether the required columns exist in the dataset.

    if not required.issubset(games.columns):
        raise ValueError("Game table is missing required player analysis columns.")

    # The following list stores the appearances of both player colours.

    frames = []

    # The following loop creates an independent table for each player colour.

    for colour in ("white", "black"):

        # Select the columns containing the player's information.

        columns = [f"{colour}_player",
                   f"{colour}_pre_rating",
                   f"{colour}_post_rating",
                   "time_control", "timestamp"]

        appearances = games.loc[:, columns].copy()

        # Rename the selected columns to use common player attributes.

        appearances.columns = ["player", "pre_rating", "post_rating",
                               "time_control", "timestamp"]

        # The following column retains the original position of each game.

        appearances["source_order"] = range(len(games))

        # Store the appearances for the current player colour.

        frames.append(appearances)

    # Combine both player colours into a single table.

    return pd.concat(frames, ignore_index=True)
