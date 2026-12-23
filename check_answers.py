"""Check the results against things the reader never uses.

    python check_answers.py

1. A well's name says where it was drilled. "Kline Federal 5300 41-18" is in
   township 153N 100W, section 18, fourth quarter down, first across. The map
   position in the file should fall on that spot.
2. well_url.csv is the team's own list of wells by API number. The names should
   match, apart from slips in that list and wells renamed while drilling.
3. Positions that were worked out can't be checked against their own file. So
   the same method is tried on wells whose file does print a position, with
   every other well in the same section hidden from it.
"""

import csv
import re
import statistics
from difflib import SequenceMatcher
from pathlib import Path

from load_wells import read_folder
from locate import (FEET_PER_DEGREE_EAST, FEET_PER_DEGREE_NORTH, MILE,
                    feet_between, on_grid, walk)
from reader import TOWNSHIP_CORNER, TOWNSHIP_SIZE

HERE = Path(__file__).resolve().parent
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


def try_walking(wells):
    """Return (feet off, well) for each printed position, worked out blind."""
    usable = [(well, on_grid(well["township"], well["spot"]),
               (well["latitude"], well["longitude"]))
              for well in wells
              if well["spot"] and well["position_from"] == "printed"]
    results = []
    for well, place, position in usable:
        others = [(spot, where) for other, spot, where in usable
                  if (other["township"], other["spot"][0])
                  != (well["township"], well["spot"][0])]
        found = walk(place, others)
        results.append((round(feet_between(found, position)), well))
    return sorted(results, key=lambda item: item[0])


def main():
    """Print every check, naming the answers that fail."""
    with open(HERE / "wells.csv", encoding="utf-8") as handle:
        wells = list(csv.DictReader(handle))
    with open(HERE / "well_url.csv", encoding="utf-8") as handle:
        listed = {row["DrillingEdge URL"].strip().rsplit("/", 1)[-1]:
                  row["Well Name"].strip() for row in csv.DictReader(handle)}
    results = [(well, on_named_square(well)) for well in wells
               if well["position_from"] == "printed"]
    known = [(well, fits) for well, fits in results if fits is not None]
    print(f"printed position fits the name: {sum(f for _, f in known)} of "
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
    tries = try_walking(read_folder(HERE / "ocr_data_output"))
    feet = [off for off, _ in tries]
    print(f"working out {len(feet)} printed positions blind: typically "
          f"{statistics.median(feet):.0f} feet off, at most {feet[-1]} "
          f"({tries[-1][1]['well_name']})")


if __name__ == "__main__":
    main()
