# Application Screenshots

The following screenshots were captured from the running Plytica desktop application with the included benchmark and synthetic datasets. They show real application output rather than mockups.

## Dataset overview

The validated benchmark contains 545,702 games involving 494,661 unique players and 141 distinct opening names.

![Overview dashboard displaying dataset counts and time-control distribution](screenshots/overview.png)

## Data preparation

The synthetic compressed PGN fixture contains five games. The application accepts three, excludes one unsupported game and rejects one invalid game with a diagnostic reason.

![Preprocessing results with accepted, excluded and rejected counts](screenshots/data-preparation.png)

## Opening explorer

The workspace supports time-control and rating filters, a scrollable percentage visualisation, numerical data tables and result exports.

![Opening popularity computed using the benchmark](screenshots/opening-explorer.png)

## Player progression

The largest observed rating improvements for blitz games in the selected dataset.

![Top ten player rating improvements for blitz](screenshots/player-progression.png)

## Time-format similarity

The ten closest players to the selected player based on their bullet, blitz and rapid percentages.

![Time-format preference similarity rankings](screenshots/time-format-similarity.png)

## Favourite Black-opening similarity

The closest players who share the selected player's favourite Black opening, ranked by the difference in opening preference percentages.

![Favourite Black-opening similarity rankings](screenshots/black-opening-similarity.png)

[Return to the project overview](../README.md)
