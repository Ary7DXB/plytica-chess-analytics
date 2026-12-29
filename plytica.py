"""
The following module provides the command-line interface
and application entry point.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
from matplotlib.figure import Figure

from chess_analytics.validation import TIME_CONTROLS
from chess_analytics.models import GameFilters
from chess_analytics.preprocessing import preprocess_dataset
from chess_analytics.storage import load_games
from chess_analytics.openings import opening_popularity
from chess_analytics.charts import create_opening_chart
from chess_analytics.players import most_improved_players
from chess_analytics.similarity import (
    most_similar,
    time_format_distances,
    black_opening_distances
)


# The following function defines the supported command-line arguments.

def build_parser() -> argparse.ArgumentParser:

    """Create the parser for the supported analytical operations.

    :return: Configured argument parser.
    """

    parser = argparse.ArgumentParser(
        description="Chess Data Analytics",
        allow_abbrev=False
    )

    # Allow exactly one main operation.

    operation = parser.add_mutually_exclusive_group(required=True)

    operation.add_argument(
        "--raw-data", type=Path,
        help="Raw PGN dataset"
    )

    operation.add_argument(
        "--popular-openings", action="store_true",
        help="Analyse opening popularity"
    )

    operation.add_argument(
        "--top10", action="store_true",
        help="Find the ten most improved players"
    )

    operation.add_argument(
        "--players-similar-to",
        help="Find players similar to the selected player"
    )

    # Define file paths and optional selection criteria.

    parser.add_argument("--outfile", type=Path, help="Processed output file")
    parser.add_argument("--datafile", type=Path, help="Processed input file")
    parser.add_argument("--time-control", choices=TIME_CONTROLS)
    parser.add_argument("--min-rating", type=int)
    parser.add_argument("--max-rating", type=int)

    # Allow at most one similarity metric.

    metric = parser.add_mutually_exclusive_group()

    metric.add_argument("--time-formats", action="store_true")
    metric.add_argument("--black-openings", action="store_true")

    return parser


# The following function validates combinations of command-line arguments.

def validate_arguments(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser
) -> None:

    """Check that the supplied options belong to the selected operation.

    :param args: Parsed command-line arguments.
    :param parser: Parser used to report invocation errors.
    :raises SystemExit: If the argument combination is invalid.
    """

    # Validate the required input and output file arguments.

    if args.raw_data is not None:

        if args.outfile is None:
            parser.error("--raw-data requires --outfile.")

        if args.datafile is not None:
            parser.error("--datafile cannot be used with --raw-data.")

    else:

        if args.datafile is None:
            parser.error("Analysis operations require --datafile.")

        if args.outfile is not None:
            parser.error("--outfile requires --raw-data.")

    # Restrict selection criteria to the relevant analysis operations.

    if args.top10 and args.time_control is None:
        parser.error("--top10 requires --time-control.")

    if args.time_control is not None and not (
        args.popular_openings or args.top10
    ):
        parser.error(
            "--time-control requires --popular-openings or --top10."
        )

    if (
        args.min_rating is not None or args.max_rating is not None
    ) and not args.popular_openings:
        parser.error("Rating bounds require --popular-openings.")

    # Ensure that the rating interval is valid.

    if (
        args.min_rating is not None
        and args.max_rating is not None
        and args.min_rating > args.max_rating
    ):
        parser.error("Minimum rating cannot exceed maximum rating.")

    # Require a player and exactly one metric for similarity analysis.

    if args.players_similar_to is not None:

        if not args.players_similar_to.strip():
            parser.error("Player name must not be empty.")

        if not (args.time_formats or args.black_openings):
            parser.error("Select --time-formats or --black-openings.")

    elif args.time_formats or args.black_openings:
        parser.error("Similarity metrics require --players-similar-to.")


# The following function parses and validates a command-line request.

def parse_arguments(arguments: list[str]) -> argparse.Namespace:

    """Return a validated command-line request.

    :param arguments: Command-line argument values.
    :return: Parsed and validated arguments.
    :raises SystemExit: If the invocation is invalid or help is requested.
    """

    parser = build_parser()
    args = parser.parse_args(arguments)

    validate_arguments(args, parser)

    return args


# The following function preprocesses a raw chess dataset.

def _run_preprocessing(args: argparse.Namespace) -> None:

    """Preprocess the raw dataset and report the resulting statistics.

    :param args: Validated command-line arguments.
    :raises OSError: If a dataset cannot be accessed or written.
    :raises ValueError: If the preprocessing request is invalid.
    """

    result = preprocess_dataset(args.raw_data, args.outfile)

    # Display the preprocessing statistics.

    print("Preprocessing completed.")
    print(f"Total games: {result.total}")
    print(f"Accepted games: {result.accepted}")
    print(f"Excluded games: {result.excluded}")
    print(f"Rejected games: {result.rejected}")
    print(f"Output file: {result.output_path}")

    # Display the retained rejection details, if available.

    if result.rejections:
        print("\nRejection details:")

        for rejection in result.rejections:
            print(f"Game {rejection.game_number}: {rejection.reason}")

        if result.rejected > len(result.rejections):
            print("Only a sample of rejection details is displayed.")


# The following function displays a completed Matplotlib figure.

def _display_chart(figure: Figure) -> None:

    """Display a reusable opening popularity figure in a window.

    :param figure: Completed Matplotlib figure.
    :raises RuntimeError: If the chart window cannot be displayed.
    """

    # Import the graphical components only when displaying a chart.

    try:
        from PySide6.QtWidgets import QApplication
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

        application = QApplication([])
        canvas = FigureCanvasQTAgg(figure)

        # Configure and display the chart window.

        canvas.setWindowTitle("Opening Popularity")
        canvas.resize(1000, 600)
        canvas.show()

        # Keep the window open until the user closes it.

        if application.exec() != 0:
            raise RuntimeError("The chart window closed unsuccessfully.")

    except (ImportError, RuntimeError) as exc:
        raise RuntimeError(f"Cannot display opening chart: {exc}") from exc


# The following function analyses and displays opening popularity.

def _run_opening_popularity(
    games: pd.DataFrame,
    args: argparse.Namespace
) -> None:

    """Display opening popularity for the selected games.

    :param games: Validated processed game table.
    :param args: Validated command-line arguments.
    :raises ValueError: If the selection criteria are invalid.
    """

    # Construct the selection criteria using the shared data model.

    filters = GameFilters(
        time_control=args.time_control,
        min_rating=args.min_rating,
        max_rating=args.max_rating
    )

    results = opening_popularity(games, filters)

    # Display the popularity results in the terminal.

    if not results:
        print("No openings meet the 1% popularity threshold.")

    else:
        print("Opening popularity")
        print(f"{'Opening':<40} {'Games':>10} {'Popularity':>12}")

        for result in results:
            print(
                f"{result.name:<40} "
                f"{result.count:>10} "
                f"{result.percentage:>11.2f}%"
            )

    # Display the chart created by the shared chart function.

    figure = create_opening_chart(results)
    _display_chart(figure)


# The following function displays the most improved players.

def _run_player_improvement(
    games: pd.DataFrame,
    time_control: str
) -> None:

    """Display the ten most improved players for a time control.

    :param games: Validated processed game table.
    :param time_control: Selected time control.
    :raises ValueError: If the time control or dataset is invalid.
    """

    results = most_improved_players(games, time_control)

    # Handle a valid selection containing no matching players.

    if not results:
        print("No players match the selected time control.")
        return

    # Display the player rankings and their rating statistics.

    print(f"Most improved players ({time_control})")

    print(
        f"{'Rank':<6} {'Player':<25} {'Initial':>8} "
        f"{'Final':>8} {'Games':>8} {'Improvement':>12}"
    )

    for rank, result in enumerate(results, start=1):
        print(
            f"{rank:<6} {result.name:<25} "
            f"{result.initial_rating:>8} "
            f"{result.final_rating:>8} "
            f"{result.games_played:>8} "
            f"{result.improvement:>+12}"
        )


# The following function displays players using the selected similarity metric.

def _run_player_similarity(
    games: pd.DataFrame,
    args: argparse.Namespace
) -> None:

    """Display the ten most similar players to the selected player.

    :param games: Validated processed game table.
    :param args: Validated command-line arguments.
    :raises ValueError: If the player or similarity metric is invalid.
    """

    # Select the required similarity function.

    if args.time_formats:
        metric = time_format_distances
        metric_name = "Time formats"

    else:
        metric = black_opening_distances
        metric_name = "Black openings"

    # Pass the selected metric into the reusable ranking function.

    results = most_similar(
        games,
        args.players_similar_to,
        metric
    )

    # Handle a valid request with no eligible similar players.

    if not results:
        print("No similar players found.")
        return

    # Display the similarity rankings and distances.

    print(f"Most similar players to {args.players_similar_to}")
    print(f"Similarity metric: {metric_name}")

    print(f"{'Rank':<6} {'Player':<25} {'Distance':>12}")

    for rank, result in enumerate(results, start=1):
        print(
            f"{rank:<6} {result.name:<25} "
            f"{result.distance:>12.4f}"
        )


# The following function dispatches the requested operation.

def dispatch_operation(args: argparse.Namespace) -> None:

    """Execute the operation selected by the user.

    :param args: Validated command-line arguments.
    :raises OSError: If a required file cannot be accessed.
    :raises ValueError: If the dataset or selection is invalid.
    """

    # Preprocessing reads raw data rather than a processed dataset.

    if args.raw_data is not None:
        _run_preprocessing(args)
        return

    # Load the processed dataset once for the selected analysis.

    games = load_games(args.datafile)

    # Dispatch the requested analytical operation.

    if args.popular_openings:
        _run_opening_popularity(games, args)

    elif args.top10:
        _run_player_improvement(games, args.time_control)

    elif args.players_similar_to is not None:
        _run_player_similarity(games, args)


# The following function coordinates command-line execution.

def run_cli(arguments: list[str]) -> int:

    """Validate and execute a command-line request.

    :param arguments: Command-line argument values.
    :return: Zero on success or one on an operation failure.
    """

    # Validate the arguments before attempting to access any dataset.

    args = parse_arguments(arguments)

    # Execute the selected operation and report expected errors.

    try:
        dispatch_operation(args)

    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


# The following function selects the application interface.

def main(argv: list[str] | None = None) -> int:

    """Launch the selected application interface.

    :param argv: Optional command-line arguments.
    :return: Application exit status.
    """

    arguments = sys.argv[1:] if argv is None else argv

    # Execute the CLI when command-line arguments are supplied.

    if arguments:
        return run_cli(arguments)

    # Import the desktop interface only for a no-argument invocation.

    try:
        from chess_analytics.desktop import run_gui
        return run_gui()

    except (ImportError, RuntimeError) as exc:
        print(f"Cannot start the desktop interface: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
