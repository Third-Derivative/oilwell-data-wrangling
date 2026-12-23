"""Check wells.csv against two things the reader never uses.

    python check_answers.py

1. A well's name says where it was drilled. "Kline Federal 5300 41-18" is in
   township 153N 100W, section 18, fourth quarter down, first across. The map
   position in the file should fall on that spot.
2. well_url.csv is the team's own list of wells by API number. The names should
   match, apart from slips in that list and wells renamed while drilling.
"""

import csv
import re
from difflib import SequenceMatcher
from pathlib import Path

from reader import TOWNSHIP_CORNER, TOWNSHIP_SIZE

HERE = Path(__file__).resolve().parent
FEET_PER_DEGREE_NORTH = 364_800
FEET_PER_DEGREE_EAST = 243_900  # at 48 degrees north
MILE = 5_280
MARGIN = 300  # the grid here is good to about this many feet
# 5300 41-18: range 100, row 4, column 1, section 18
SPOT = re.compile(r" 53(0[01]) (\d)(\d)-(\d\d)")
# "Atlanta 14-6H" is in section 6, "Magnum 1-36-25H" starts in section 36.
SECTION = re.compile(r" \d{1,2}-(\d{1,2})(?:-\d{1,2})?H$")


def feet_from_corner(well):
    """Return feet south and east of the north-west corner of a township."""
    _, west, south_edge, east_edge = TOWNSHIP_CORNER
    height, width = TOWNSHIP_SIZE
    range_number = int(re.search(r"(\d+)W", well["township"])[1])
    north_edge = south_edge + height
    west_edge = east_edge + (range_number - west + 1) * width
    return ((north_edge - float(well["latitude"])) * FEET_PER_DEGREE_NORTH,
            (west_edge + float(well["longitude"])) * FEET_PER_DEGREE_EAST)


def named_square(name):
    """Return the square a name points to: south, east and size in feet."""
    spot, plain = SPOT.search(name), SECTION.search(name)
    if not spot and not plain:
        return None
    section = int(spot[4] if spot else plain[1])
    row, column = divmod(section - 1, 6)
    # Sections run right to left, then left to right, like a plough.
    column = column if row % 2 else 5 - column
    south, east, size = row * MILE, column * MILE, MILE
    if spot:
        size = MILE / 4
        south += (int(spot[2]) - 1) * size
        east += (int(spot[3]) - 1) * size
    return south, east, size


def on_named_square(well):
    """Say whether the position fits the name, or None if it can't be told."""
    square = named_square(well["well_name"])
    if square is None or not well["latitude"]:
        return None
    return all(edge - MARGIN <= value <= edge + square[2] + MARGIN
               for value, edge in zip(feet_from_corner(well), square[:2]))


def main():
    """Print both checks, naming every answer that fails."""
    with open(HERE / "wells.csv", encoding="utf-8") as handle:
        wells = list(csv.DictReader(handle))
    with open(HERE / "well_url.csv", encoding="utf-8") as handle:
        listed = {row["DrillingEdge URL"].strip().rsplit("/", 1)[-1]:
                  row["Well Name"].strip() for row in csv.DictReader(handle)}
    results = [(well, on_named_square(well)) for well in wells]
    known = [(well, fits) for well, fits in results if fits is not None]
    print(f"position fits the name: {sum(f for _, f in known)} of "
          f"{len(known)}")
    for well, fits in known:
        if not fits:
            print("  ", well["file_number"], well["well_name"],
                  *(round(value) for value in feet_from_corner(well)))
    pairs = [(well["well_name"], listed[well["api_number"]])
             for well in wells if well["api_number"] in listed]
    same = 0
    for ours, theirs in pairs:
        plain = [re.sub(r"[^A-Z0-9]", "", name.upper())
                 for name in (ours, theirs)]
        if plain[0] == plain[1]:
            same += 1
        else:
            ratio = SequenceMatcher(None, *plain).ratio()
            print(f"   {ours} / {theirs} ({ratio:.0%} alike)")
    print(f"name is the same as in the list: {same} of {len(pairs)}")


if __name__ == "__main__":
    main()
