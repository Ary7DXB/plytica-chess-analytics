# Plytica | Technical Design

This document describes the engineering rationale, component interfaces, analytical methods and implementation trade-offs for the [Plytica Chess Analytics Studio](../README.md).

## 1. Design objective

Plytica transforms compressed chess game archives into a consistent and reusable analytical representation. It provides metadata-based opening, rating and player-preference analysis through both a desktop application and a command-line interface.

The system is intentionally modular. The data and analytical modules do not depend on Qt widgets or terminal input. The outer presentation components translate user intent into shared function calls and convert structured results into charts, tables or text.

This separation promotes high cohesion, loose coupling, single responsibility, independent testing and reuse. It also allowed the three developers to work on separate components while agreeing on interfaces and integrating their work.

## 2. Data preparation pipeline

```mermaid
flowchart TD
    A["Zstandard compressed PGN"] --> B["Incremental decompression"]
    B --> C["Read game headers"]
    C --> D{"Required metadata valid?"}
    D -->|No| E["Rejected record + reason"]
    D -->|Yes| F{"Supported time format?"}
    F -->|No| G["Excluded record"]
    F -->|Yes| H["Derive ratings, opening and UTC timestamp"]
    H --> I["Valid Game record"]
    I --> J["10,000-record Arrow batches"]
    J --> K["Temporary Parquet file"]
    K --> L["Replace destination after successful write"]
    E --> M["Processing statistics"]
    G --> M
    I --> M
```

The [loading module](../chess_analytics/loading.py) uses a frame reader and python-chess to iterate over compressed PGN headers in source order. Only required metadata is retained; move trees are not needed for the implemented statistics.

The [validation module](../chess_analytics/validation.py) converts headers into typed game records. Valid games in unsupported time formats are excluded rather than rejected. Malformed or missing required metadata is recorded as a rejection. The [preprocessing coordinator](../chess_analytics/preprocessing.py) tracks every outcome, while retaining at most 100 rejection details to bound diagnostic memory.

The [storage module](../chess_analytics/storage.py) uses PyArrow for schema definition and Parquet persistence. Records are written in batches of 10,000 with Snappy compression. The destination is replaced only after the temporary output has been successfully written. A failed write is not intended to leave a partially written destination.

### Derived fields

- Post-game rating = pre-game rating + rating difference.
- Game rating = arithmetic mean of both pre-game ratings, preserving fractional values.
- Opening = the main opening label preceding the first colon.
- Estimated duration (seconds) = initial time + 40 × increment.
- Supported durations: bullet 30-179 seconds; blitz 180-479 seconds; rapid 480-1499 seconds. Valid games outside these intervals are excluded.
- `UTCDate` and `UTCTime` combine into a timezone-aware timestamp. Original source order is preserved and resolves equal timestamps.

The [data format specification](data_format.md) contains all ten non-nullable fields and their validation rules.

## 3. Data structures and design rationale

| Structure | Design reason |
| --- | --- |
| Frozen dataclasses | `Game`, `GameFilters`, `OpeningPopularity`, `PlayerImprovement` and `SimilarityResult` express typed immutable domain records and contracts. |
| Dictionaries | PGN headers are accessed using named metadata keys rather than positional offsets. |
| Iterators and generators | Source records flow incrementally through decompression, validation and persistence. |
| Lists and tuples | Lists collect bounded batches and temporary results; returned tuples provide fixed result collections. |
| Pandas DataFrames | Hold validated tabular records and enable efficient filtering, grouping, joining, sorting and aggregation. |
| Pandas Series | Store similarity distances indexed by unique player names, giving metric functions a uniform output contract. |
| Arrow schema and Parquet | Preserve declared column types, UTC timestamps, nullability and compressed columnar storage. |

## 4. Analytical algorithms

### Opening popularity

After applying the optional time format and rating filters, let N be the number of matching games and c(o) be the frequency of opening o.

```text
p(o) = 100 * c(o) / N
qualifying opening: 100 * c(o) >= N
```

The integer threshold comparison avoids floating-point rounding at exactly 1%. The result is a tuple of structured opening records, ranked by frequency. Empty matching datasets return an empty result rather than dividing by zero.

### Player rating progression

White and Black appearances are projected into a common table. The selected time format is filtered before the appearance table is constructed. Appearances are sorted chronologically, with original source order used for equal timestamps.

```text
improvement = final post-game rating - initial pre-game rating
```

The highest ten observed improvements are returned, together with initial rating, final rating and game count. This reflects the interval available in the dataset and does not measure improvement over the player's entire history.

### Time-format similarity

For each player, the three-component preference vector comprises the percentage of their bullet, blitz and rapid games across both colours. Missing formats receive zero.

```text
d(a, b) = sqrt(
    (bullet_a - bullet_b)^2 +
    (blitz_a - blitz_b)^2 +
    (rapid_a - rapid_b)^2
)
```

Lower distances indicate more similar observed time-format distributions. A player with a preference entirely in one format is maximally distant from a player with a preference entirely in a different format.

### Favourite Black-opening similarity

The most frequent opening played as Black is selected per player; tied opening counts are resolved alphabetically. Its percentage is calculated relative to all the player's Black games.

```text
eligible(a, b) = favourite_black_opening(a) == favourite_black_opening(b)
d(a, b) = abs(favourite_percentage(a) - favourite_percentage(b))
```

Only eligible players are ranked. The distance is expressed in percentage points.

### Shared higher-order ranking

The ranking function accepts an interchangeable metric callable, verifies its returned player-indexed distances, excludes the target and selects up to ten candidates in ascending distance order. Alphabetical tie-breaking makes equal-distance rankings deterministic.

```python
from chess_analytics.similarity import (
    most_similar,
    time_format_distances,
    black_opening_distances,
)

time_matches = most_similar(games, "maia1", time_format_distances)
opening_matches = most_similar(games, "maia1", black_opening_distances)
```

Additional metrics can implement the same contract: accept a validated DataFrame and target name; return a Series indexed by unique player names with finite, non-negative distances. The presentation layer can expose a new option without modifying the generic ranking algorithm.

## 5. Main interfaces

| Function | Return value / responsibility |
| --- | --- |
| `read_headers(path)` | Iterator of game-header dictionaries. |
| `parse_game(headers)` | Validated `Game`, or `None` for unsupported time controls. |
| `preprocess_dataset(raw_path, output_path)` | `PreprocessingResult` with record counts and output path. |
| `save_games(games, path)` | Writes validated game records to Parquet. |
| `load_games(path)` | Schema-validated Pandas DataFrame. |
| `filter_games(games, filters)` | DataFrame matching optional filters. |
| `opening_popularity(games, filters)` | Tuple of `OpeningPopularity` records. |
| `player_names(games)` | Tuple of unique player names across colours. |
| `player_appearances(games)` | DataFrame representing individual player appearances. |
| `most_improved_players(games, time_control)` | Tuple of `PlayerImprovement` records. |
| `time_format_percentages(games)` | DataFrame of player preference percentages. |
| `time_format_distances(games, name)` | Series of time-format distances. |
| `black_opening_preferences(games)` | DataFrame with each Black player's favourite opening and percentage. |
| `black_opening_distances(games, name)` | Series of eligible opening similarity distances. |
| `most_similar(games, name, metric)` | Tuple of ranked `SimilarityResult` records. |

All interfaces are defined in the source with type annotations and docstrings. See [chess_analytics](../chess_analytics/) for implementation.

## 6. Desktop architecture

The five workspaces cover an overview, data preparation, opening exploration, player progression and player similarity.

- `ChessView` defines interface layout and reusable visual components. `DesktopWindow` extends it to coordinate input, state, dataset loading and analysis.
- `gui_theme.py` owns shared visual styling. The plum surface, lavender and coral chart series and green primary actions provide a consistent presentation.
- `gui_support.py` contains input conversion, dataset summaries, bounded name search and exports. Sorted player names are reused with binary search for prefix matching.
- `OperationWorker` executes potentially lengthy tasks on a separate Qt thread. Signals return results and errors to the main GUI thread. The interface disables conflicting operations while a worker is active.
- Results can be presented as charts or tables and exported to CSV or PNG. Temporary-file replacement reduces the chance of leaving incomplete output. Existing files require overwrite confirmation.

The architecture does not duplicate the statistical calculations inside event handlers, allowing the CLI and GUI to produce consistent results from shared inputs.

## 7. Verification strategy and empirical demonstration

The eight test modules cover:

| Module | Purpose |
| --- | --- |
| [test_validation.py](../tests/test_validation.py) | Metadata validation and time-control boundaries. |
| [test_preprocessing.py](../tests/test_preprocessing.py) | Raw data handling and processed output. |
| [test_storage_validation.py](../tests/test_storage_validation.py) | Parquet schema and value validation. |
| [test_openings.py](../tests/test_openings.py) | Filtering, counts and percentage thresholds. |
| [test_players.py](../tests/test_players.py) | Player appearances, chronological ordering and improvement. |
| [test_similarity.py](../tests/test_similarity.py) | Both similarity metrics and generic ranking. |
| [test_cli.py](../tests/test_cli.py) | Dispatch, argument validation, errors and integration. |
| [test_gui.py](../tests/test_gui.py) | Interface state, worker operations, helper functions and integration. |

The 104-test suite passed on the macOS development environment during portfolio preparation. A five-game synthetic fixture demonstrates correct separation into three accepted, one excluded and one rejected game. The included processed benchmark has 545,702 games, 494,661 unique players and 141 openings.

These checks demonstrate functional behaviour rather than performance guarantees. The preprocessing path streams source files and batches output, but analytical functions load the selected Parquet dataset into memory. Larger workloads would benefit from out-of-core or partitioned analysis, along with measured throughput and peak memory testing.

## 8. Maintenance considerations

New features should preserve the independent analytical interfaces and typed data contracts. Introduce changes in the relevant module, cover normal and invalid behaviour using unit tests, and then extend the CLI and GUI dispatch surfaces. Possible improvements include new metrics, partitioned processing and more automated cross-platform UI testing.

## Further reading

- [Lichess Open Database](https://database.lichess.org/)
- [PyArrow Parquet documentation](https://arrow.apache.org/docs/python/parquet/index.html)
- [Pandas user guide](https://pandas.pydata.org/docs/user_guide/)
- [python-chess PGN documentation](https://python-chess.readthedocs.io/en/latest/pgn.html)
- [Qt for Python documentation](https://doc.qt.io/qtforpython-6/)
