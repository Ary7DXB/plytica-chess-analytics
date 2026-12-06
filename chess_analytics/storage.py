"""
The following module is responsible for storing and loading validated
chess game records using Parquet without publishing partial output.
"""

from collections.abc import Iterable
from dataclasses import asdict, fields
from pathlib import Path
from tempfile import NamedTemporaryFile
import os
import pandas as pd

from .models import Game
from .validation import TIME_CONTROLS


# The following constants define the columns and batch size used for storage.

COLUMNS = tuple(field.name for field in fields(Game))
TEXT_COLUMNS = ("white_player", "black_player", "opening", "time_control")
RATING_COLUMNS = ("white_pre_rating", "black_pre_rating", "white_post_rating", "black_post_rating")
BATCH_SIZE = 10_000


# The following function defines the exact physical storage schema.

def _schema():

    """Return the agreed Arrow schema.

    :return: Arrow schema with ten non-nullable columns.
    """

    import pyarrow as pa

    # Define the data types of the text and rating columns.

    types = {name: pa.string() for name in TEXT_COLUMNS}
    types.update({name: pa.int64() for name in RATING_COLUMNS})

    # Define the data types of the game rating and UTC timestamp.

    types.update(game_rating=pa.float64(), timestamp=pa.timestamp("us", tz="UTC"))

    # Construct the schema using the agreed column order and disallow missing values.

    return pa.schema([pa.field(name, types[name], nullable=False) for name in COLUMNS])


# The following function saves accepted records in bounded batches.

def save_games(games: Iterable[Game], path: str | Path) -> None:

    """Write a Parquet file atomically, retaining source order.

    :param games: Iterable of validated Game records.
    :param path: Destination filename; parent directory must exist.
    :raises OSError: If the destination cannot be written.
    :raises ValueError: If records cannot be represented in the agreed schema.
    """

    import pyarrow as pa
    import pyarrow.parquet as pq

    # Initialise the destination path, storage schema and temporary file reference.

    destination = Path(path)
    schema = _schema()
    temporary = None

    try:

        # A sibling temporary file permits atomic replacement on the same filesystem.

        with NamedTemporaryFile(dir=destination.parent, prefix=f".{destination.name}.",
                                suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)

        # Initialise the Parquet writer using Snappy compression.

        with pq.ParquetWriter(temporary, schema, compression="snappy") as writer:

            # Initialise an empty batch for storing accepted game records.

            batch = []

            # Convert each game object into a dictionary and add it to the batch.

            for game in games:
                batch.append(asdict(game))

                # Write the batch once the specified batch size has been reached.

                if len(batch) == BATCH_SIZE:
                    writer.write_table(pa.Table.from_pylist(batch, schema=schema))
                    batch.clear()

            # Write any remaining records that do not form a complete batch.

            if batch:
                writer.write_table(pa.Table.from_pylist(batch, schema=schema))

        # Replace the destination file only after writing has completed successfully.

        os.replace(temporary, destination)

    # Handle records that cannot be represented using the agreed schema.

    except pa.ArrowException as exc:
        raise ValueError(f"Cannot encode dataset {destination}: {exc}") from exc

    # Handle errors encountered while writing the processed dataset.

    except OSError as exc:
        raise OSError(f"Preprocessing I/O failure for {destination}: {exc}") from exc

    # Remove the temporary file if it still exists after the operation.

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


# The following function validates the loaded table's content and types.

def _validate_table(table) -> None:

    """Check schema, missing values, accepted clocks and calculated ratings.

    :param table: Arrow table loaded from the processed file.
    :raises ValueError: If the stored table violates the data contract.
    """

    import pyarrow as pa
    import pyarrow.compute as pc

    # Retrieve the expected schema of the processed dataset.

    expected = _schema()

    # Check whether the stored columns match the agreed names and order.

    if table.column_names != list(COLUMNS):
        raise ValueError("Invalid Parquet columns or column order.")

    # Validate the data type and absence of missing values in each column.

    for field in expected:
        actual = table.schema.field(field.name).type

        # Ensure the timestamp uses the UTC timezone.

        if field.name == "timestamp":
            valid = pa.types.is_timestamp(actual) and actual.tz == "UTC"
        else:
            valid = actual == field.type

        # Reject columns that contain an incorrect data type.

        if not valid:
            raise ValueError(f"Invalid Parquet type for {field.name}: {actual}.")

        # Reject columns that contain missing values.

        if table[field.name].null_count:
            raise ValueError(f"Missing values in {field.name}.")

    # Skip record-level validation if the table contains no games.

    if not len(table):
        return

    # Check whether any text columns contain empty or unknown values.

    for name in TEXT_COLUMNS:
        values = pc.utf8_trim_whitespace(table[name])

        # The following validation checks for missing or unknown text values.

        if pc.any(pc.is_in(values, value_set=pa.array(["", "?", "-"]))).as_py():
            raise ValueError(f"Invalid text in {name}.")

        # The following validation checks for surrounding whitespace.
        
        if pc.any(pc.not_equal(table[name], values)).as_py():
            raise ValueError(f"Unexpected whitespace in {name}.")

    # Check whether all games belong to the supported time controls.

    if not pc.all(pc.is_in(table["time_control"], value_set=pa.array(TIME_CONTROLS))).as_py():
        raise ValueError("Invalid stored time control.")

    # Ensure that only the main opening names have been stored.

    if pc.any(pc.match_substring(table["opening"], ":")).as_py():
        raise ValueError("Stored opening contains a variation.")

    # Check whether any of the pre-game or post-game ratings are negative.

    for name in RATING_COLUMNS:
        if pc.any(pc.less(table[name], 0)).as_py():
            raise ValueError(f"Negative rating in {name}.")

    # Recalculate the average pre-game rating of both players.

    average = pc.divide(pc.add(pc.cast(table["white_pre_rating"], pa.float64()),
                               pc.cast(table["black_pre_rating"], pa.float64())), 2.0)

    # Verify that the stored game ratings match the calculated averages.

    if not pc.all(pc.equal(table["game_rating"], average)).as_py():
        raise ValueError("Invalid calculated game rating.")


# The following function loads a validated table for the analysis modules.

def load_games(path: str | Path) -> pd.DataFrame:

    """Read the agreed processed Parquet format as a pandas DataFrame.

    :param path: Processed dataset filename.
    :return: DataFrame with string, int64, float64 and UTC datetime columns.
    :raises OSError: If the file cannot be accessed.
    :raises ValueError: If the file is corrupt or violates the schema.
    """

    import pyarrow as pa
    import pyarrow.parquet as pq

    try:

        # ParquetFile reads a single file rather than an implicit directory dataset.

        with pq.ParquetFile(path) as source:
            table = source.read()

        # Validate the stored table before making it available for analysis.

        _validate_table(table)

        # Convert the validated Arrow table into a pandas DataFrame.

        frame = table.to_pandas()

        # Ensure that all text columns use the pandas string data type.

        return frame.astype({name: "string" for name in TEXT_COLUMNS})

    # Handle errors relating to accessing the processed dataset.

    except (FileNotFoundError, PermissionError, IsADirectoryError) as exc:
        raise OSError(f"Cannot access processed dataset {path}: {exc}") from exc

    # Handle corrupt datasets or datasets that violate the agreed data contract.

    except (pa.ArrowException, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid processed dataset {path}: {exc}") from exc

    # Handle other errors encountered while reading the processed dataset.
    
    except OSError as exc:
        raise OSError(f"Cannot read processed dataset {path}: {exc}") from exc