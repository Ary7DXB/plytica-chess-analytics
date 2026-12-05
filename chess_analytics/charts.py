"""
The following module is responsible for creating opening popularity
charts without directly opening a graphical window.
"""

from collections.abc import Iterable
from textwrap import fill
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from .models import OpeningPopularity


# The following function builds a reusable figure for CLI and GUI adapters.

def create_opening_chart(results: Iterable[OpeningPopularity]) -> Figure:

    """Construct the required opening popularity bar chart.

    :param results: Structured popularity results.
    :return: Matplotlib Figure, including a message when no openings qualify.
    """

    # Convert the supplied results into a tuple for repeated access.

    records = tuple(results)

    # Initialise the figure with a width based on the number of openings.
    # Restrict the width to between 8 and 24 inches.

    figure = Figure(figsize=(max(8, min(24, len(records) * 0.6)), 5.4),
                    layout="constrained")

    # Create the plotting area and configure the chart title and axis labels.

    axes = figure.add_subplot(111)
    axes.set_title("Opening popularity")
    axes.set_xlabel("Opening")
    axes.set_ylabel("Percentage of filtered games")

    # Format the values on the vertical axis as percentages.

    axes.yaxis.set_major_formatter(PercentFormatter(xmax=100))

    # Generate the bar chart if qualifying opening records are available.

    if records:

        # Retrieve the bar positions and corresponding popularity percentages.

        positions = range(len(records))
        percentages = [record.percentage for record in records]

        # Plot the popularity percentage of each opening.

        axes.bar(positions, percentages)

        # Set the limits after plotting so the largest bar is fully visible.

        axes.set_ylim(0, min(100, max(percentages) * 1.10))

        # Wrap and rotate opening names to improve label readability.

        axes.set_xticks(list(positions), [fill(record.name, width=20) for record in records],
                        rotation=50, ha="right", fontsize=8)

    # Handle cases where no openings meet the required popularity threshold.

    else:

        # Remove the opening labels and configure the default percentage range.

        axes.set_xticks([])
        axes.set_ylim(0, 100)

        # Display an explanatory message in the centre of the plotting area.

        axes.text(0.5, 0.5, "No openings meet the 1% threshold.",
                  transform=axes.transAxes, ha="center", va="center")

    # Display horizontal grid lines behind the bars to improve readability.

    axes.set_axisbelow(True)
    axes.grid(axis="y", alpha=0.25)

    # Return the completed figure for use by the CLI or GUI.
    
    return figure