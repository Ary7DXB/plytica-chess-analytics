"""
The following module is responsible for validating and transforming
raw PGN metadata without analysing the individual chess moves.
"""

from collections.abc import Mapping
from datetime import datetime, timezone
import re

from .models import Game


# The following tuple contains the supported time controls.

TIME_CONTROLS = ("bullet", "blitz", "rapid")


# The following function checks that a required header is present.

def _required_text(headers: Mapping[str, str], key: str) -> str:

    """Return a nonempty header value.

    :param headers: PGN header mapping.
    :param key: Required header name.
    :return: Stripped text.
    :raises ValueError: If the value is missing or unknown.
    """

    # Retrieve the value of the required header.

    value = headers.get(key)

    # Check whether the header contains a missing, empty or unknown value.

    if not isinstance(value, str) or not value.strip() or value.strip() in {"?", "-"}:
        raise ValueError(f"Missing or unknown {key} header.")

    # Return the header value without surrounding whitespace.

    return value.strip()


# The following function validates a non-negative integer rating.

def _parse_rating(headers: Mapping[str, str], key: str) -> int:

    """Convert a rating to an integer.

    :param headers: PGN header mapping.
    :param key: Rating header name.
    :return: Non-negative rating representable as int64.
    :raises ValueError: If the rating is invalid.
    """

    # Retrieve and validate the required rating header.

    value = _required_text(headers, key)

    # Check whether the rating contains only numerical digits.

    if not re.fullmatch(r"[0-9]+", value):
        raise ValueError(f"{key} must be a non-negative integer.")

    # Convert the rating into an integer.

    rating = int(value)

    # Check whether the rating exceeds the supported int64 range.

    if rating > 2**63 - 1:
        raise ValueError(f"{key} exceeds the int64 range.")

    return rating


# The following function validates the signed rating change.

def _parse_rating_diff(headers: Mapping[str, str], key: str) -> int:

    """Convert a rating difference to an integer.

    :param headers: PGN header mapping.
    :param key: Rating-difference header name.
    :return: Signed rating difference.
    :raises ValueError: If the difference is invalid.
    """

    # Retrieve and validate the required rating difference header.

    value = _required_text(headers, key)

    # Check whether the rating difference is a valid signed integer.

    if not re.fullmatch(r"[+-]?[0-9]+", value):
        raise ValueError(f"{key} must be an integer rating difference.")

    return int(value)


# The following function combines both UTC headers.

def _parse_timestamp(headers: Mapping[str, str]) -> datetime:

    """Convert UTCDate and UTCTime into a UTC timestamp.

    :param headers: PGN header mapping.
    :return: Timezone-aware datetime.
    :raises ValueError: If either date or time is invalid.
    """

    # Retrieve the UTC date and time from their respective headers.

    date = _required_text(headers, "UTCDate")
    time = _required_text(headers, "UTCTime")

    # Check whether both values follow the required date and time formats.

    if not re.fullmatch(r"[0-9]{4}\.[0-9]{2}\.[0-9]{2}", date) or not re.fullmatch(
        r"[0-9]{2}:[0-9]{2}:[0-9]{2}", time
    ):
        raise ValueError("UTCDate/UTCTime must use YYYY.MM.DD and HH:MM:SS.")

    # Combine the date and time into a single UTC timestamp.

    try:
        return datetime.strptime(f"{date} {time}", "%Y.%m.%d %H:%M:%S").replace(
            tzinfo=timezone.utc
        )

    # Handle invalid calendar dates or time values.

    except ValueError as exc:
        raise ValueError(f"Invalid UTCDate/UTCTime: {date} {time}.") from exc


# The following function strips opening variations.

def _parse_opening(headers: Mapping[str, str]) -> str:

    """Extract the main opening name before the first colon.

    :param headers: PGN header mapping.
    :return: Main opening name.
    :raises ValueError: If no usable opening name is present.
    """

    # Retrieve the opening name and remove its variation.

    opening = _required_text(headers, "Opening").split(":", 1)[0].strip()

    # Check whether a valid main opening name remains.

    if not opening or opening in {"?", "-"}:
        raise ValueError("Opening has no main name.")

    return opening


# The following function applies the supported time-control boundaries.

def _classify_time_control(value: str) -> str | None:

    """Classify a clock using initial seconds plus 40 times increment.

    :param value: PGN TimeControl string.
    :return: bullet, blitz, rapid or None for a valid unsupported clock.
    :raises ValueError: If the clock is malformed or unknown.
    """

    # Exclude games that explicitly have no time control.

    if value == "-":
        return None

    # Check whether the time control follows the initial+increment format.

    if not re.fullmatch(r"[0-9]+\+[0-9]+", value):
        raise ValueError("TimeControl must be initial+increment in seconds.")

    # Extract the initial time and increment as integers.

    initial, increment = map(int, value.split("+"))

    # Calculate the estimated game duration in seconds.

    duration = initial + 40 * increment

    # Classify the game as bullet if it falls within the required boundaries.

    if 30 <= duration < 180:
        return "bullet"

    # Classify the game as blitz if it falls within the required boundaries.

    if 180 <= duration < 480:
        return "blitz"

    # Classify the game as rapid if it falls within the required boundaries.

    if 480 <= duration < 1500:
        return "rapid"

    # Exclude games that do not belong to the supported time controls.

    return None


# The following function transforms a complete set of game headers.

def parse_game(headers: Mapping[str, str]) -> Game | None:

    """Validate a raw record and compute its derived values.

    :param headers: PGN header mapping.
    :return: Game if accepted; None if valid but outside the required formats.
    :raises ValueError: If any required metadata is invalid.
    """

    # Retrieve the names of both players.

    white = _required_text(headers, "White")
    black = _required_text(headers, "Black")

    # Retrieve and validate the pre-game ratings of both players.

    white_pre = _parse_rating(headers, "WhiteElo")
    black_pre = _parse_rating(headers, "BlackElo")

    # Calculate the post-game ratings using the respective rating differences.

    white_post = white_pre + _parse_rating_diff(headers, "WhiteRatingDiff")
    black_post = black_pre + _parse_rating_diff(headers, "BlackRatingDiff")

    # Check whether both post-game ratings are within the supported range.

    if not all(0 <= rating <= 2**63 - 1 for rating in (white_post, black_post)):
        raise ValueError("Post-game rating is outside the non-negative int64 range.")

    # Retrieve the main opening name and combined UTC timestamp.

    opening = _parse_opening(headers)
    timestamp = _parse_timestamp(headers)

    # Validate all metadata before deciding whether to exclude the game.

    clock = headers.get("TimeControl")

    # Check whether the time control header is present.

    if not isinstance(clock, str):
        raise ValueError("Missing TimeControl header.")

    # Determine the time control classification of the game.

    category = _classify_time_control(clock.strip())

    # Exclude the game if its time control is unsupported.

    if category is None:
        return None

    # Create and return the validated game with its calculated average rating.
    
    return Game(white, black, white_pre, black_pre, white_post, black_post,
                (white_pre + black_pre) / 2, opening, category, timestamp)