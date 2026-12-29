# Preprocessed Data Format

## Overview

The application uses Parquet to store preprocessed chess game data. Each row represents one accepted chess game.

Only the information required for opening popularity, player improvement and player similarity analyses is retained.

## Dataset Columns

| Column | Data Type | Description |
|---|---|---|
| `white_player` | String | Name of the player using white pieces |
| `black_player` | String | Name of the player using black pieces |
| `white_pre_rating` | Integer | White player's rating before the game |
| `black_pre_rating` | Integer | Black player's rating before the game |
| `white_post_rating` | Integer | White player's rating after the game |
| `black_post_rating` | Integer | Black player's rating after the game |
| `game_rating` | Float | Average pre-game rating of both players |
| `opening` | String | Main opening name without its variation |
| `time_control` | String | Bullet, blitz or rapid |
| `timestamp` | UTC datetime | Date and time at which the game was played |

## Data Types

The processed dataset will use string columns for player names, openings and time controls, 64-bit integers for player ratings, a 64-bit floating-point value for game rating and a timezone-aware UTC timestamp.

Required columns must not contain missing values.

## Derived Values

### Post-game Ratings

The post-game rating is calculated by adding the corresponding rating difference to the pre-game rating.

### Game Rating

The game rating is calculated by averaging the pre-game ratings of the white and black players.

Decimal game ratings are preserved.

### Opening Name

The main opening name is extracted from the Opening header by removing everything from the first colon onwards.

### Time Control

The estimated game duration is calculated as:

`initial + 40 * increment`

| Estimated Duration (seconds) | Classification |
|---|---|
| Below 30 | Excluded |
| 30–179 | bullet |
| 180–479 | blitz |
| 480–1499 | rapid |
| 1500 or above | Excluded |

Only bullet, blitz and rapid games are retained.

### Timestamp

The UTCDate and UTCTime headers are combined into a single timezone-aware UTC timestamp.

## Validation Rules

- Required headers must be present.
- Player names and opening names must not be empty.
- Ratings and rating differences must be valid integers.
- The game rating must preserve decimal values.
- Initial time and increment must be valid non-negative integers.
- Only the specified time controls are retained.
- Dates and times must form a valid UTC timestamp.
- Processed datasets must contain all required columns with compatible data types.

## Rejected and Excluded Games

Games containing malformed required metadata are rejected with an explanation.

Valid games belonging to unsupported time controls are excluded from the processed dataset.

Unrecoverable file-reading or decompression errors are reported to the user.

## Ordering

Accepted games are written in their original source order.

Chronological player analyses sort games using their timestamps. Original record order is used to resolve identical timestamps consistently.

## Storage

Raw datasets are kept in `data/raw/`.

Preprocessed datasets are kept in `data/processed/`.

Small synthetic datasets used during development and testing are kept in `data/samples/`.

Large raw and generated processed datasets are excluded from version control. The retained small benchmark dataset and synthetic fixtures are supplied for reproducible demonstrations.