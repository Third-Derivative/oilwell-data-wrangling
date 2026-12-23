"""Read one well file's scanned text and pull out a table row.

A well file is a stack of forms about the same well, so the same facts come
up again and again. Scans garble any one copy, but rarely in the same way
twice. Every field here is therefore decided by a vote over the whole file,
and the size of the vote is kept so that a weak answer can be seen.
"""

import re
import statistics
from collections import Counter
from datetime import date

from locate import read_spot

# The two counties these wells are in, McKenzie and Williams. A reading from
# anywhere else is a misread.
LATITUDE_RANGE = (47.4, 48.7)
LONGITUDE_RANGE = (102.8, 104.06)
# South-east corner of township 153N 100W, worked out from these wells, and
# the size of a township in degrees at this latitude. Good to about 200 yards.
TOWNSHIP_CORNER = (153, 100, 48.0240, 103.4735)
TOWNSHIP_SIZE = (0.0868, 0.1303)
SLACK = 0.0007

# Degrees, minutes, seconds. A stop or comma straight after the degrees means
# a drilling log column such as "48.9 49.1", not a map position.
ANGLE = r"[^\d.,]{1,4}(\d{1,2})[^\d.,]{1,3}(\d{1,2}[.,]\d+)"
LATITUDE = re.compile(r"\b(4[78])" + ANGLE)
LONGITUDE = re.compile(r"\b(10[234])" + ANGLE)
# A drilling plan also prints the centre of the drill site, which is often the
# well next door.
SITE_CENTRE = re.compile(
    r"Site (?:Cent\w+|Position).{0,160}?Lon\w+[^W\n]{0,40}", re.I | re.S)
API_NUMBER = re.compile(r"\b33\s?[-. ]\s?(053|105)\s?[-. ]\s?(\d{5})\b")
TOWNSHIP = re.compile(
    r"\b(1[2-6]\d)\s?N[^0-9A-Za-z]{0,4}R?\s?(\d{2,3})\s?W")
LEASE = r"\b([A-Z][A-Za-z&.]*(?: (?:&|of|[A-Z][A-Za-z&.]*)){0,3})\s*[#(]*\s*"
# "Kline Federal 5300 41-18 9T": lease, block, spot, bore
BLOCK_NAME = re.compile(
    LEASE + r"([5\u00a7S]\d0\d)\s+(\d\d-\d\d)"
    r"(?:\s?([A-Z]|\d{0,2}[A-Z]{1,3}\d?[A-Z]?|\d{0,2}[78]\d?))?\b")
# "Atlanta 1-6H", "Magnum 1-36-25H"
PLAIN_NAME = re.compile(LEASE + r"(\d{1,3}-\d{1,3}(?:-\d{1,3})?H?)\b")
NOT_NAMES = re.compile(
    r"\b(?:form|sfn|page|section|sec|date|phone|fax|api|hole|casing|depth|"
    r"rig|job|well|file|no|number|stage|tubing|run|bit|north dakota|rev|"
    r"township|suite|box|bha|motor|report|day|survey|lot|unit|cement|sand|"
    r"mesh|formation|shoe|liner|drilling|pump|spacing|order|case)\b", re.I)
COMPANY = re.compile(
    r"([A-Z][A-Za-z&.,' ]{3,45}?(?:,? (?:LLC|L\.L\.C|Inc|LP|Corporation|"
    r"Company|Corp|Ltd)\b\.?))")
OPERATOR_LABEL = re.compile(r"^\W*(?:Operator|Company)\b", re.I)
STIMULATION_LABEL = re.compile(r"^\W{0,3}Dat\S{0,3} S\w+ulated", re.I)
FORMATIONS = {
    "bakken": "Bakken", "threeforks": "Three Forks", "3forks": "Three Forks",
    "madison": "Madison", "duperow": "Duperow", "redriver": "Red River",
    "birdbear": "Birdbear", "interlake": "Interlake", "dakota": "Dakota",
}


def winner(votes):
    """Return the most common value and its share of the votes."""
    votes = Counter(v for v in votes if v)
    if not votes:
        return None, 0.0
    value, count = votes.most_common(1)[0]
    return value, round(count / votes.total(), 2)


def to_degrees(match):
    """Turn a degrees, minutes, seconds match into one number, or None."""
    whole, minutes, seconds = (float(g.replace(",", "."))
                               for g in match.groups())
    if minutes >= 60 or seconds >= 60:
        return None
    return whole + minutes / 60 + seconds / 3600


def read_position(text):
    """Return the latitude and longitude that the file prints most.

    A file also prints the far end of the well, up to two miles away. Values
    are grouped to about 100 yards and the largest group wins. One lone value
    is not trusted.
    """
    text = SITE_CENTRE.sub(" ", text)
    result = []
    for pattern, (low, high) in ((LATITUDE, LATITUDE_RANGE),
                                 (LONGITUDE, LONGITUDE_RANGE)):
        found = [to_degrees(m) for m in pattern.finditer(text)]
        found = [v for v in found if v and low < v < high]
        if len(found) < 2:
            return None, None
        middle = Counter(round(v, 3) for v in found).most_common(1)[0][0]
        group = [v for v in found if abs(v - middle) <= 0.001]
        result.append(round(statistics.median(group), 5))
    return result[0], -result[1]


def tidy_lease(lease):
    """Write a lease name one way, or return None if it isn't one."""
    lease = re.sub(r"\s+", " ", lease).strip(" .")
    if NOT_NAMES.search(lease) or len(lease) < 3:
        return None
    lease = " ".join(w if w in ("&", "of") else w.capitalize()
                     for w in lease.split())
    return lease.replace("Swd", "SWD").replace(" Of ", " of ")


def tidy_bore(bore):
    """Undo the scanner's usual slip of reading T as 7 and B as 8."""
    if not bore or not bore.isdigit():
        return bore or ""
    spot = -1 if bore[-1] in "78" else -2
    letter = {"7": "T", "8": "B"}[bore[spot]]
    return bore[:spot] + letter + (bore[-1] if spot == -2 else "")


def names_in(text):
    """Yield (lease and spot, bore) for every well name in some text."""
    for lease, block, spot, bore in BLOCK_NAME.findall(text):
        lease, bore = tidy_lease(lease), tidy_bore(bore)
        if lease:
            # "24-31H" and "41-12T" carry their letter without a space.
            if bore.isalpha() and len(bore) == 1:
                spot, bore = spot + bore, ""
            yield f"{lease} 5{block[1:]} {spot}", bore
    for lease, spot in PLAIN_NAME.findall(text):
        lease = tidy_lease(lease)
        if lease:
            yield f"{lease} {spot}", ""


def read_name(text, lines):
    """Vote on the well's name, trusting labelled lines most.

    The lease and spot are settled first. The bore, such as "9T", is added
    when at least a third of those mentions carry one.
    """
    votes = Counter(names_in(text))
    for index, line in enumerate(lines[:-1]):
        if "well name and number" in line.lower():
            for found in names_in(lines[index + 1]):
                votes[found] += 5
    if not votes:
        return None, 0.0
    bases = Counter()
    for (base, _), count in votes.items():
        bases[base] += count
    base, base_count = bases.most_common(1)[0]
    bores = Counter({bore: count for (found, bore), count in votes.items()
                     if found == base and bore})
    name = base
    if bores.total() * 3 >= base_count:
        name = f"{base} {bores.most_common(1)[0][0]}"
    return name, round(base_count / votes.total(), 2)


def read_operator(lines):
    """Vote on the company named under an operator or company label."""
    votes = []
    for index, line in enumerate(lines):
        if OPERATOR_LABEL.search(line):
            for near in lines[index:index + 2]:
                match = COMPANY.search(near)
                if match:
                    name = re.sub(r"^\W*(?:Operator|Company)\W*", "",
                                  match[1], flags=re.I)
                    votes.append(name.strip(" .,").title())
                    break
    name, share = winner(votes)
    if name:
        name = re.sub(r"\bLlc\b", "LLC", name)
        name = re.sub(r",? Inc$", ", Inc.", name)
        name = re.sub(r"\bSm\b", "SM", name).replace("America, LLC",
                                                      "America LLC")
    return name, share


def contains(township, latitude, longitude):
    """Say whether a position lies in a township, give or take the slack."""
    north, west, south_edge, east_edge = TOWNSHIP_CORNER
    height, width = TOWNSHIP_SIZE
    south = south_edge + (int(township[0]) - north) * height
    east = east_edge + (int(township[1]) - west) * width
    return (south - SLACK <= latitude <= south + height + SLACK
            and east - SLACK <= -longitude <= east + width + SLACK)


def read_township(text, latitude, longitude):
    """Vote on the township, keeping only those that fit the position."""
    votes = TOWNSHIP.findall(text)
    if latitude:
        votes = [v for v in votes
                 if contains(v, latitude, longitude)] or votes
    found, share = winner(votes)
    return (f"{found[0]}N {found[1]}W" if found else None), share


def to_number(text):
    """Turn '3,649,776' into 3649776."""
    return int(re.sub(r"\D", "", text))


def read_treatments(lines, today=None):
    """Read each fracture treatment: when, where, fluid and sand.

    A file repeats the same treatment in several reports. Repeats share a
    sand weight, so they are merged and the most common reading is kept.
    """
    today = today or date.today()
    rows = []
    for index, line in enumerate(lines[:-3]):
        if not STIMULATION_LABEL.search(line):
            continue
        first, second = lines[index + 1], lines[index + 3]
        volume = re.search(r"(\d[\d,]{3,8})\s*[|\[\]]*\s*Bar", first, re.I)
        sand = re.search(r"Frac\D{0,6}(\d[\d,]{5,11})\s+(\d{4,5})\b",
                         second, re.I)
        if not volume or not sand:
            continue
        day = re.search(r"\b([01]?\d)/([0-3]?\d)/(20[01]\d)\b", first)
        when = None
        if day:
            month, number, year = map(int, day.groups())
            try:
                when = date(year, month, number)
            except ValueError:
                when = None
            if when and when > today:
                when = None
        letters = re.sub(r"[^a-z0-9]", "", first.lower())
        rows.append({
            "date": when.isoformat() if when else None,
            "formation": next((name for key, name in FORMATIONS.items()
                               if key in letters), None),
            "fluid_barrels": to_number(volume[1]),
            "sand_pounds": to_number(sand[1]),
        })
    merged = {}
    for row in rows:
        merged.setdefault(row["sand_pounds"], []).append(row)
    return [{key: winner([r[key] for r in group])[0] for key in group[0]}
            for group in merged.values()]


def read_well(text, file_number):
    """Return one row for a well file, with how sure each vote was."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    found = API_NUMBER.findall(text)
    county, _ = winner(a for a, _ in found)
    number, api_share = winner(b for _, b in found)
    name, name_share = read_name(text, lines)
    operator, operator_share = read_operator(lines)
    latitude, longitude = read_position(text)
    township, township_share = read_township(text, latitude, longitude)
    return {
        "file_number": file_number,
        "api_number": f"33-{county}-{number}" if number else None,
        "well_name": name,
        "operator": operator,
        "township": township,
        "latitude": latitude,
        "longitude": longitude,
        "spot": read_spot(text, township),
        "treatments": read_treatments(lines),
        "votes": {"api_number": api_share, "well_name": name_share,
                  "operator": operator_share, "township": township_share},
    }
