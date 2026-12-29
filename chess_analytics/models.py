"""
The following module contains the shared immutable data models
used for preprocessing and analysing chess games.
"""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


# The following class represents an accepted chess game.

@dataclass(frozen=True)
class Game:

    """
    Stores the required information of a validated chess game.
    The field names correspond to the columns in the Parquet dataset.

    :param white_player: Name of the player playing as White.
    :param black_player: Name of the player playing as Black.
    :param white_pre_rating: White player's rating before the game.
    :param black_pre_rating: Black player's rating before the game.
    :param white_post_rating: White player's rating after the game.
    :param black_post_rating: Black player's rating after the game.
    :param game_rating: Average pre-game rating of both players.
    :param opening: Main opening name without its variation.
    :param time_control: Time control classification of the game.
    :param timestamp: UTC date and time at which the game was played.
    """

    # Store the names of both players.

    white_player: str
    black_player: str

    # Store the ratings of both players before the game.

    white_pre_rating: int
    black_pre_rating: int

    # Store the ratings of both players after the game.

    white_post_rating: int
    black_post_rating: int

    # Store the average pre-game rating of both players.

    game_rating: float

    # Store the opening name and time control of the game.

    opening: str
    time_control: str

    # Store the combined UTC date and time of the game.

    timestamp: datetime


# The following class represents a rejected chess game.

@dataclass(frozen=True)
class RejectedGame:

    """
    Stores the source game number and the reason why a chess
    game was rejected during preprocessing.

    :param game_number: One-based position of the game in the source.
    :param reason: Reason why the game was rejected.
    """

    # Store the source game number and its rejection reason.

    game_number: int
    reason: str


# The following class represents the result of preprocessing.

@dataclass(frozen=True)
class PreprocessingResult:

    """
    Stores the outcome of a successful preprocessing operation,
    including the game counts, a bounded sample of rejection
    details and the output path.

    :param total: Total number of games processed.
    :param accepted: Number of games accepted.
    :param excluded: Number of games with unsupported time controls.
    :param rejected: Total number of games rejected due to invalid metadata.
    :param rejections: Tuple containing a bounded sample of rejected game records.
    :param output_path: Path of the generated Parquet file.
    """

    # Store the total number of games and their respective outcomes.

    total: int
    accepted: int
    excluded: int
    rejected: int

    # Store a bounded sample of rejection details.

    rejections: tuple[RejectedGame, ...]

    # Store the location of the preprocessed dataset.

    output_path: Path


# The following class represents the optional game filters.

@dataclass(frozen=True)
class GameFilters:

    """
    Stores the optional time control and inclusive game rating
    boundaries used when filtering chess games.

    :param time_control: Selected time control, if specified.
    :param min_rating: Minimum inclusive game rating, if specified.
    :param max_rating: Maximum inclusive game rating, if specified.
    """

    # Store the optional time control filter.

    time_control: str | None = None

    # Store the optional lower and upper game rating boundaries.

    min_rating: int | None = None
    max_rating: int | None = None


# The following class represents an opening popularity result.

@dataclass(frozen=True)
class OpeningPopularity:

    """
    Stores the name of an opening, the number of matching games
    and its percentage within the filtered dataset.

    :param name: Name of the chess opening.
    :param count: Number of matching games featuring the opening.
    :param percentage: Percentage of filtered games featuring the opening.
    """

    # Store the name of the opening.

    name: str

    # Store the number and percentage of matching games.
    
    count: int
    percentage: float


# The following class represents a player improvement result.

@dataclass(frozen=True)
class PlayerImprovement:

    """
    Stores the rating improvement and number of games played
    by a player within a selected time control.

    :param name: Name of the chess player.
    :param initial_rating: Rating before the player's first game.
    :param final_rating: Rating after the player's last game.
    :param games_played: Number of games played.
    :param improvement: Difference between the final and initial ratings.
    """

    # The following attribute stores the name of the player.

    name: str

    # The following attributes store the initial and final ratings.

    initial_rating: int
    final_rating: int

    # The following attributes store the game count and rating improvement.

    games_played: int
    improvement: int


# The following class represents a player similarity result.

@dataclass(frozen=True)
class SimilarityResult:

    """
    Stores the name of a player and their calculated distance
    from the selected player.

    :param name: Name of the compared player.
    :param distance: Calculated similarity distance.
    """

    # The following attributes store the player name and similarity distance.

    name: str
    distance: float
