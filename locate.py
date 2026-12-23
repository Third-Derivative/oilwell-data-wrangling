"""Work out a position for a well whose file doesn't print a usable one.

Every form gives the well's section and its distance in feet from two of the
section's sides, such as "660 F N L, 2305 F E L, NWNE 10 153N 101W". The
sections form a grid of miles, so two wells with such distances can be
measured against each other. This starts at the nearest well whose file prints
its position and walks the difference north and east.
"""

import math
import re
from collections import Counter

MILE = 5_280
FEET_PER_DEGREE_NORTH = 364_800
FEET_PER_DEGREE_EAST = 243_900  # at 48 degrees north
# The top row of sections is cut short to make the survey fit the curve of the
# earth. File 15358 gives a well's distance from both ends of section 4: 2,094
# and 3,028 feet, which add up to 5,122 and not 5,280.
TOP_ROW_SHORT = MILE - (2_094 + 3_028)
WEST_RANGE = 101
MIN_VOTES = 3
QUARTER_SLACK = 100  # Sections are rarely exactly a mile, so nor are quarters.

FEET = r"(?<![\d,.])(\d{1,2},\d{3}|\d{3,4})\W{0,3}F[^A-Za-z0-9]{0,2}"
SIDE = r"[^A-Za-z0-9]{0,2}L?\b"
# "660' FNL & 2305' FEL", "660 F N L 2305 F E L"
FOOTAGE = re.compile(FEET + "([NS])" + SIDE + ".{0,12}?" + FEET + "([EW])"
                     + SIDE)
# "SWSW Sec. 2, T.153N", "NW NE 10-153N-101W", "Lot 1 18 153 N"
PLACE = re.compile(
    r"\b(?:([NS][EW])\W?([NS][EW])|L[O0]T\W?\d)\W{1,4}(?:Sec\w*\W{0,3})?"
    r"(\d{1,2})\W{1,4}T?\W{0,2}(15\d)\W?N?\W{0,4}R?\W{0,2}(10\d)\b", re.I)


def quarter(south, east):
    """Name the quarter of a quarter a spot is in, such as "SWSW"."""
    def half(value, size, names):
        return names[value % size >= size / 2]
    return (half(south, MILE / 2, "NS") + half(east, MILE / 2, "WE")
            + half(south, MILE, "NS") + half(east, MILE, "WE"))


def in_quarter(south, east, name):
    """Say whether a spot is in the named quarter, give or take the slack."""
    slack = (-QUARTER_SLACK, 0, QUARTER_SLACK)
    return any(quarter(south + a, east + b) == name
               for a in slack for b in slack)


def read_spot(text, township):
    """Return (section, feet south, feet east) in the section, or None.

    The section and its quarter are voted on together, then the distances, and
    both need a few votes, because one misread digit moves a well by miles.
    Distances that don't fall in that quarter belong to some other point, such
    as the far end of the well, and are left out.
    """
    here = tuple(re.findall(r"\d+", township or ""))
    places = Counter()
    for first, second, section, north, west in PLACE.findall(text):
        if (north, west) == here and 1 <= int(section) <= 36:
            places[(first + second).upper(), int(section)] += 1
    if not places or places.most_common(1)[0][1] < MIN_VOTES:
        return None
    name, section = places.most_common(1)[0][0]
    short = TOP_ROW_SHORT if section <= 6 else 0
    spots = Counter()
    for up, north_south, across, east_west in FOOTAGE.findall(text):
        up, across = (int(n.replace(",", "")) for n in (up, across))
        south = up + short if north_south == "N" else MILE - up
        east = across if east_west == "W" else MILE - across
        if (0 <= south <= MILE and 0 <= east <= MILE
                and (not name or in_quarter(south, east, name))):
            spots[south, east] += 1
    if not spots:
        return None
    (south, east), count = spots.most_common(1)[0]
    return (section, south, east) if count >= MIN_VOTES else None


def on_grid(township, spot):
    """Return feet south and east of the north-west corner of the grid."""
    section, south, east = spot
    row, column = divmod(section - 1, 6)
    # Sections run right to left, then left to right, like a plough.
    column = column if row % 2 else 5 - column
    ranges_east = WEST_RANGE - int(township.split()[1][:-1])
    return (row * MILE + south, (ranges_east * 6 + column) * MILE + east)


def walk(place, known):
    """Return a position from the nearest known well, and the feet walked.

    ``place`` is a spot on the grid; ``known`` holds pairs of a spot on the
    grid and a printed (latitude, longitude).
    """
    start, (latitude, longitude) = min(
        known, key=lambda item: math.dist(item[0], place))
    south, east = (a - b for a, b in zip(place, start))
    return (round(latitude - south / FEET_PER_DEGREE_NORTH, 5),
            round(longitude + east / FEET_PER_DEGREE_EAST, 5),
            round(math.dist(start, place)))


def feet_between(first, second):
    """Return the feet between two (latitude, longitude) positions."""
    return math.hypot((first[0] - second[0]) * FEET_PER_DEGREE_NORTH,
                      (first[1] - second[1]) * FEET_PER_DEGREE_EAST)
