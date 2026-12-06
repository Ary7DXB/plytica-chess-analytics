"""
The following module is responsible for coordinating data ingestion,
metadata validation and persistent storage of accepted chess games.
"""

from collections.abc import Iterator
from pathlib import Path

from .loading import read_headers
from .models import Game, PreprocessingResult, RejectedGame
from .storage import save_games
from .validation import parse_game

# The following constant limits the retained rejection details.

MAX_REJECTION_DETAILS = 100


# The following function coordinates a complete preprocessing run.

def preprocess_dataset(raw_path: str | Path, output_path: str | Path) -> PreprocessingResult:

    """Stream, validate and save games, retaining counts and a bounded sample of rejection reasons.

    :param raw_path: Compressed PGN input file.
    :param output_path: Destination Parquet file.
    :return: Structured preprocessing result on success.
    :raises ValueError: If paths coincide or the input is fatally malformed.
    :raises OSError: If an input/output file cannot be accessed.
    """

    # Ensure the output file does not overwrite the raw input dataset.

    if Path(raw_path).resolve() == Path(output_path).resolve():
        raise ValueError("Raw input and processed output must be different files.")

    # Initialise the counters used to record the preprocessing statistics.

    accepted = excluded = rejected = total = 0

    # Initialise a list to store a bounded sample of rejected games and their rejection reasons.

    rejections = []


    # The following generator keeps accepted games out of an unbounded list.

    def accepted_games() -> Iterator[Game]:

        """Yield accepted games and update the run statistics.

        :return: Iterator of accepted Game records.
        """

        # Allow the generator to update the counters in the enclosing function.

        nonlocal accepted, excluded, rejected, total

        # Read each game's metadata in source order, starting from game number one.

        for number, headers in enumerate(read_headers(raw_path), start=1):

            # Increment the total number of games processed.

            total += 1

            # Validate and transform the raw metadata into a game object.

            try:
                game = parse_game(headers)

            # Record invalid games and continue processing the remaining dataset.

            except ValueError as exc:

                # Increment the total number of rejected games.

                rejected += 1

                # Retain rejection details only while the specified limit has not been reached.

                if len(rejections) < MAX_REJECTION_DETAILS:
                    rejections.append(RejectedGame(number, str(exc)))

                continue

            # Count valid games that belong to unsupported time controls.

            if game is None:
                excluded += 1

            # Count and yield accepted games individually to the storage module.
            
            else:
                accepted += 1
                yield game


    # Storage only replaces the output when the generator finishes successfully.

    save_games(accepted_games(), output_path)

    # Return the preprocessing statistics, retained rejection details and output path.

    return PreprocessingResult(total, accepted, excluded, rejected,
                               tuple(rejections), Path(output_path))