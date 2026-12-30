# Plytica | Chess Analytics Studio

**A Python data engineering and statistical analytics platform for exploring large-scale chess game datasets through a shared command-line and interactive desktop application.**

Python 3.12 · Pandas · NumPy · PyArrow · PySide6 · Matplotlib · Zstandard

![Plytica dashboard displaying 545,702 validated chess games](docs/screenshots/overview.png)

[Application screenshots](docs/SCREENSHOTS.md) | [Technical design](docs/TECHNICAL_DESIGN.md) | [Data format](docs/data_format.md)

## Overview

Public chess archives contain extensive game histories, but compressed PGN records are not immediately suitable for statistical analysis. Plytica transforms raw chess metadata into validated, structured datasets and provides reusable tools for studying opening popularity, rating progression and similarities in player behaviour.

The main engineering challenge is to process large source files without loading the entire raw archive into memory, enforce a consistent analytical schema, and expose the same calculations through two independent interfaces without duplicating business logic.

The application analyses game metadata rather than individual chess moves. All results are based on the loaded dataset, not a player's entire lifetime playing history.

## Demonstrated dataset

The included real-world demonstration dataset that was derived from the [Lichess Open Database](https://database.lichess.org/).

| Metric | Observed value |
| --- | ---: |
| Validated games | 545,702 |
| Unique players across both colours | 494,661 |
| Distinct opening names | 141 |
| Bullet games | 196,772 |
| Blitz games | 254,506 |
| Rapid games | 94,424 |
| Automated regression tests | 104 |

The benchmark demonstrates processing and analysis of a substantial real dataset. It is not a measured throughput or memory benchmark.

## Key capabilities

| Capability | Implementation |
| --- | --- |
| **Streaming data ingestion** | Incrementally decompress Zstandard PGN archives and extract game headers using python-chess without constructing complete move trees. |
| **Schema validation and persistence** | Validate metadata, derive ratings and time controls, and write typed Parquet records in batches of 10,000. |
| **Opening intelligence** | Filter by game format and inclusive rating boundaries; calculate frequency and percentage for openings occurring in at least 1% of matching games. |
| **Player progression** | Combine White and Black appearances, sort chronologically and identify the ten largest rating improvements per time format. |
| **Player similarity** | Rank players using Euclidean distance over three time-format percentages or absolute percentage-point difference for matching favourite Black openings. |
| **Interactive desktop studio** | Five PySide6 workspaces, indexed player search, input validation, charts, data tables and CSV/PNG exports. |
| **Background operations** | Execute lengthy loading and analytical tasks using Qt worker threads while keeping interface updates on the GUI thread. |
| **Defensive programming** | Separate accepted, excluded and rejected records, validate files and analytical inputs, handle empty results and protect existing output files. |

## Application in use

| Opening explorer | Player progression |
| --- | --- |
| ![Opening popularity visualisation](docs/screenshots/opening-explorer.png) | ![Blitz rating improvement rankings](docs/screenshots/player-progression.png) |

| Time-format similarity | Black-opening similarity |
| --- | --- |
| ![Time-format similarity results](docs/screenshots/time-format-similarity.png) | ![Favourite Black-opening similarity results](docs/screenshots/black-opening-similarity.png) |

See the [complete screenshot gallery](docs/SCREENSHOTS.md), including preprocessing and rejected-record feedback.

## Architecture

```mermaid
flowchart TD
    ENTRY["plytica.py<br/>Application entry point"]
    CLI["Command-line interface"]
    GUI["PySide6 desktop interface"]
    WORKER["Background operation worker"]
    CORE["Shared analytical functions"]
    PREP["Validation and preprocessing"]
    STORAGE["Typed Parquet storage"]
    RAW["Compressed PGN archives"]
    MODEL["Shared data models"]
    RESULTS["Structured analytical results"]
    CHARTS["Charts, tables and CSV/PNG exports"]

    ENTRY --> CLI
    ENTRY --> GUI
    GUI --> WORKER
    CLI --> CORE
    CLI --> PREP
    WORKER --> CORE
    WORKER --> PREP
    RAW --> PREP
    PREP --> STORAGE
    STORAGE --> CORE
    PREP --> MODEL
    CORE --> MODEL
    CORE --> RESULTS
    RESULTS --> CLI
    RESULTS --> CHARTS
    CHARTS --> GUI
```

The project uses a modular, layered design:

- **Data layer:** [loading.py](chess_analytics/loading.py), [validation.py](chess_analytics/validation.py), [preprocessing.py](chess_analytics/preprocessing.py) and [storage.py](chess_analytics/storage.py) manage the ingestion, transformation and persistence pipeline.
- **Analytics layer:** [openings.py](chess_analytics/openings.py), [players.py](chess_analytics/players.py) and [similarity.py](chess_analytics/similarity.py) implement statistical operations independently of their presentation.
- **Presentation layer:** [plytica.py](plytica.py) dispatches CLI requests; [desktop.py](chess_analytics/desktop.py), [gui_view.py](chess_analytics/gui_view.py) and related support modules manage the GUI.
- **Shared contracts:** [models.py](chess_analytics/models.py) defines typed, immutable data models for records, filters and analytical results.

### Software engineering principles

| Principle | Application |
| --- | --- |
| **High cohesion** | Each module groups responsibilities around a single concern, such as schema validation, player progression or rendering. |
| **Loose coupling** | Analytical modules operate on validated tables and typed models rather than Qt controls or CLI arguments. |
| **Separation of concerns** | Data ingestion, validation, storage, analysis, rendering and operation orchestration are kept distinct. |
| **Reusability** | Both interfaces call the same analytical functions; one ranking function accepts different metric functions. |
| **Encapsulation** | Frozen dataclasses describe domain records and results; presentation-specific classes own GUI state and interactions. |
| **Defensive programming** | Strict schema checks, bounded input choices, meaningful error reporting and temporary-file replacement protect the pipeline. |
| **Testability** | Independent analytical functions and synthetic fixtures allow verification without large datasets or an interactive session. |

### Analytical methods

- **Opening popularity:** the denominator is the number of games remaining after filters; qualifying openings occur in at least 1% of those games.
- **Rating improvement:** first pre-game rating is subtracted from last post-game rating, with timestamps and original source order resolving chronology.
- **Time-format similarity:** Euclidean distance compares bullet, blitz and rapid percentages for both colours.
- **Black-opening similarity:** only players sharing the target's favourite Black opening are eligible; the distance measures the difference in their favourite-opening percentages.

The generic `most_similar(games, name, metric)` function validates distances and ranks up to ten candidates. Metric calculation and ranking are separated, so additional metrics can be added without rewriting the ranking algorithm. These are deterministic descriptive statistics, not machine-learning predictions.

For mathematical details, implementation interfaces and performance trade-offs, see the [technical design document](docs/TECHNICAL_DESIGN.md).

## Getting started

### Requirements

- Python 3.12
- A graphical desktop environment for the desktop application
- Sufficient memory and disk space for the selected dataset
- The dependencies in [requirements.txt](requirements.txt)

From the repository root, create a virtual environment.

**macOS / Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The project has been developed on macOS and Windows. The automated tests were rerun on macOS with Python 3.12.16; platform-specific graphical behaviour should be checked in the intended environment.

### Launch the desktop application

```bash
python plytica.py
```

Select **Open Parquet** and choose `data/processed/small_games.parquet` to explore the included 545,702-game dataset, or `data/samples/demo_games.parquet` for a lightweight three-game demonstration.

### Command-line interface

```bash
python plytica.py --help
```

**Preprocess a compressed PGN archive**

```bash
python plytica.py --raw-data=data/samples/synthetic_games.pgn.zst --outfile=data/processed/demo.parquet
```

The synthetic archive contains five games: three accepted, one excluded and one rejected. Choose a new output path when repeating the example.

**Explore opening popularity**

```bash
python plytica.py --datafile=data/processed/small_games.parquet --popular-openings --time-control=blitz --min-rating=1200 --max-rating=1800
```

**Find the most improved blitz players**

```bash
python plytica.py --datafile=data/processed/small_games.parquet --top10 --time-control=blitz
```

**Find similar players using either metric**

```bash
python plytica.py --datafile=data/processed/small_games.parquet --players-similar-to=maia1 --time-formats
python plytica.py --datafile=data/processed/small_games.parquet --players-similar-to=maia1 --black-openings
```

Opening analysis also opens a Matplotlib chart. Close the chart window before executing another command.

## Data and performance

Raw game archives can be obtained from the [Lichess Open Database](https://database.lichess.org/). Data is processed locally; the application does not require an account or online service after dependencies and datasets are available.

- The raw input is read incrementally and accepted records are buffered into 10,000-row Parquet batches.
- A strict ten-column schema uses typed ratings, strings and UTC timestamps; malformed input is rejected.
- Rejection details are capped at 100 entries while all rejected records are counted.
- Loading a dataset calculates its summary and sorted player index once, and the GUI uses bounded prefix searches with at most 40 results.
- Analytical operations use Pandas filtering, grouping, aggregation and sorting. They currently require the processed DataFrame in memory.

Only the small, reproducible processed benchmark and synthetic examples are included. Larger raw and generated data files are excluded from version control. See the [schema and validation rules](docs/data_format.md).

## Repository structure

```text
plytica-chess-analytics/
├── plytica.py                   # CLI and desktop entry point
├── chess_analytics/
│   ├── models.py                # Typed data models
│   ├── loading.py               # Streaming PGN decompression
│   ├── validation.py            # Game metadata validation
│   ├── preprocessing.py         # Processing pipeline
│   ├── storage.py               # Parquet schema and persistence
│   ├── openings.py              # Opening popularity
│   ├── players.py               # Player rating progression
│   ├── similarity.py           # Metric functions and ranking
│   ├── charts.py                # Shared chart creation
│   ├── desktop.py               # GUI event handling and orchestration
│   ├── gui_view.py              # Desktop workspace layout
│   ├── gui_support.py           # Search, summaries and exports
│   ├── gui_theme.py             # Styling and analytical charts
│   └── gui_worker.py            # Background operations
├── data/
│   ├── raw/                     # User-supplied raw datasets
│   ├── processed/               # Benchmark and generated datasets
│   └── samples/                 # Synthetic fixtures and demo data
├── docs/
│   ├── TECHNICAL_DESIGN.md
│   ├── SCREENSHOTS.md
│   ├── data_format.md
│   └── screenshots/
├── tests/                       # 104 unittest tests
├── requirements.txt
└── README.md
```

## Verification

Run the complete headless regression suite:

```bash
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
```

On Windows (PowerShell):

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
python -m unittest discover -s tests -v
Remove-Item Env:QT_QPA_PLATFORM
```

The automated tests cover metadata validation, preprocessing, Parquet validation, opening analytics, player progression and both similarity algorithms, together with CLI dispatch and GUI behaviour. The 104-test suite passed during portfolio preparation. The screenshot gallery captures actual operations using the synthetic and real benchmark datasets.

## Current limitations and future development

- The application operates on metadata and does not evaluate tactics, positions or individual moves.
- The supported time formats are bullet, blitz and rapid; other valid formats are excluded.
- Rating progression measures change within the selected dataset rather than a player's complete career.
- The comparison metrics reflect observed preferences, not the strength or quality of a player's decisions.
- Analytical operations load the processed dataset in memory. Partitioned or out-of-core queries and measured time/memory benchmarking would improve scalability assessment.
- Additional similarity metrics and broader platform and GUI interaction tests would extend the application.

## Contributors

Plytica is a collaborative project developed by:

| Contributor | Principal contributions |
| --- | --- |
| **Olzhas Toiganbayev** | Streaming data preprocessing, game metadata validation, derived fields, Parquet storage and opening popularity; associated tests and documentation. |
| **Aryan Satghare** | Player improvement analysis, both similarity metrics and the reusable ranking function; analytical verification, testing and shared GUI design and implementation. |
| **Ayush Chatterjee** | CLI development, application integration, assistance with similarity, shared GUI design and implementation, interface state management, error handling, charts, data exports, background processing and integration tests. |

All three contributors shared responsibility for code quality, testing and documentation. AI-assisted development support was used for planning, implementation suggestions, troubleshooting and review; the team evaluated and tested the results.
