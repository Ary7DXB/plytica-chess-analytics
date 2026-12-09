# F20SC---Group-11---Data-Analytics-of-Chess-Games
F20SC Industrial Programming CW2 - Chess Data Analytics application developed in Python.

# F20SC Industrial Programming — Group 11

## Coursework 2 — Data Analytics of Chess Games

**Programming Language:** Python 3.12  
**Development Status:** In development

## Overview

This coursework aims to develop a Python application for analysing chess games using datasets provided by Lichess. The application will preprocess compressed PGN files and analyse game metadata through a command-line interface and a graphical user interface.

The project will follow a modular structure, with data loading, validation, preprocessing, analysis and presentation handled separately. Both interfaces will use the same processing functions.

## Planned Functionality

- Preprocessing compressed chess game datasets.
- Analysing opening popularity using time control and rating filters.
- Identifying the ten most improved players.
- Comparing players based on time-format preferences.
- Comparing players based on their favourite openings as Black.
- Providing command-line and graphical user interfaces.
- Validating user input and handling errors.
- Testing individual components and application behaviour.

## Project Structure

| File or Directory | Responsibility |
|---|---|
| `cw2.py` | Application entry point and command-line interface |
| `chess_analytics/models.py` | Shared data models and result types |
| `chess_analytics/validation.py` | Data validation and conversion |
| `chess_analytics/loading.py` | Reading compressed PGN datasets |
| `chess_analytics/storage.py` | Reading and writing processed datasets |
| `chess_analytics/preprocessing.py` | Data preprocessing pipeline |
| `chess_analytics/openings.py` | Opening popularity analysis |
| `chess_analytics/players.py` | Player improvement analysis |
| `chess_analytics/similarity.py` | Player similarity calculations |
| `chess_analytics/charts.py` | Chart generation |
| `chess_analytics/gui_view.py` | Graphical interface layout |
| `chess_analytics/desktop.py` | GUI event handling and application state |
| `tests/` | Automated tests |
| `data/` | Raw, processed and sample datasets |
| `docs/` | Project documentation |

## Development Environment

- Python 3.12
- Visual Studio Code
- Git and GitHub
- Python virtual environment

## Installation

Clone the repository and open the project directory.

Create a Python virtual environment:

```bash
python3.12 -m venv .venv
```

Activate the environment on macOS:

```bash
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the required dependencies:

```bash
python -m pip install -r requirements.txt
```

Verify the installed dependencies:

```bash
python -m pip check
```

## Libraries

| Library | Purpose |
|---|---|
| python-chess | Reading PGN game headers |
| zstandard | Decompressing raw datasets |
| pandas | Data processing and analysis |
| pyarrow | Parquet file storage |
| matplotlib | Data visualisation |
| PySide6 | Desktop graphical interface |

## Planned Application Usage

The following commands describe the required interface and will become available as the corresponding functionality is implemented.

### Data Preprocessing

```bash
python cw2.py --raw-data=games.pgn.zst --outfile=games.parquet
```

### Opening Popularity

```bash
python cw2.py --datafile=games.parquet --popular-openings --time-control=blitz --min-rating=1200 --max-rating=1800
```

### Most Improved Players

```bash
python cw2.py --datafile=games.parquet --top10 --time-control=blitz
```

### Player Similarity — Time Formats

```bash
python cw2.py --datafile=games.parquet --players-similar-to=PlayerName --time-formats
```

### Player Similarity — Black Openings

```bash
python cw2.py --datafile=games.parquet --players-similar-to=PlayerName --black-openings
```

### Graphical User Interface

```bash
python cw2.py
```

## Testing

Automated tests will be developed using Python's unittest module.

Run the test suite using:

```bash
python -m unittest discover -s tests -v
```

## Group Responsibilities

| Member | Responsibilities |
|---|---|
| Olzhas Toiganbayev | Data preprocessing, dataset storage and opening popularity |
| Aryan Satghare | Player improvement and player similarity |
| Ayush Chatterjee | Command-line interface, graphical user interface and integration |

Testing, documentation and final verification are shared responsibilities.

## Dataset

The application uses chess game datasets provided by Lichess.

https://database.lichess.org/

Large raw and processed datasets are excluded from the GitHub repository.

## Development Progress

- [x] Complete shared project foundation
- [x] Implement core data preprocessing
- [x] Implement core opening popularity analysis
- [x] Implement most improved players analysis
- [x] Implement both player similarity metrics
- [ ] Complete the command-line interface
- [ ] Complete the graphical user interface
- [ ] Complete testing and error handling
- [ ] Complete coursework report
- [ ] Complete video demonstration
