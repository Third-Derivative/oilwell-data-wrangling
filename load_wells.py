"""Read every scanned well file and save the results.

    python load_wells.py

reads ocr_data_output/*_ocr.txt and writes wells.db (used by app.py) and two
tables, wells.csv and treatments.csv.
"""

import argparse
import csv
import sqlite3
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from locate import on_grid, walk
from reader import read_well

HERE = Path(__file__).resolve().parent
WELL_COLUMNS = ("file_number", "api_number", "well_name", "operator",
                "township", "latitude", "longitude", "position_from")
TREATMENT_COLUMNS = ("file_number", "date", "formation", "fluid_barrels",
                     "sand_pounds")
SCHEMA = """
DROP TABLE IF EXISTS treatments;
DROP TABLE IF EXISTS wells;
CREATE TABLE wells (
    file_number TEXT PRIMARY KEY,
    api_number TEXT,
    well_name TEXT,
    operator TEXT,
    township TEXT,
    latitude REAL,
    longitude REAL,
    position_from TEXT
);
CREATE TABLE treatments (
    file_number TEXT NOT NULL REFERENCES wells (file_number),
    date TEXT,
    formation TEXT,
    fluid_barrels INTEGER,
    sand_pounds INTEGER
);
"""


def read_file(path):
    """Return the row for one scan."""
    return read_well(path.read_text(encoding="utf-8", errors="replace"),
                     path.name[1:].removesuffix("_ocr.txt"))


def add_positions(wells):
    """Say where each position is from, working out the ones not printed."""
    known = [(on_grid(well["township"], well["spot"]),
              (well["latitude"], well["longitude"]))
             for well in wells if well["latitude"] and well["spot"]]
    for well in wells:
        well["position_from"] = "printed" if well["latitude"] else None
        if not well["latitude"] and well["spot"] and known:
            place = on_grid(well["township"], well["spot"])
            well["latitude"], well["longitude"], _ = walk(place, known)
            well["position_from"] = "worked out"
    return wells


def read_folder(folder, jobs=None):
    """Return one row per scan in the folder, in file number order.

    The files don't depend on each other, so they are read side by side, one
    process per core unless ``jobs`` says otherwise.
    """
    paths = sorted(Path(folder).glob("W*_ocr.txt"))
    with ProcessPoolExecutor(jobs) as pool:
        return add_positions(list(pool.map(read_file, paths)))


def treatment_rows(wells):
    """Flatten the treatments of all wells into rows."""
    return [{"file_number": well["file_number"], **treatment}
            for well in wells for treatment in well["treatments"]]


def save_database(wells, path):
    """Write both tables into a fresh SQLite file."""
    with sqlite3.connect(path) as connection:
        connection.executescript(SCHEMA)
        for table, columns, rows in (
                ("wells", WELL_COLUMNS, wells),
                ("treatments", TREATMENT_COLUMNS, treatment_rows(wells))):
            names = ", ".join(columns)
            marks = ", ".join(f":{column}" for column in columns)
            connection.executemany(
                f"INSERT INTO {table} ({names}) VALUES ({marks})",
                [{column: row[column] for column in columns}
                 for row in rows])
    connection.close()


def save_csv(rows, columns, path):
    """Write rows to a CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, columns, extrasaction="ignore",
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    """Read the scans and report how many answers were found."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--scans", default=HERE / "ocr_data_output")
    parser.add_argument("--out", default=HERE, type=Path)
    parser.add_argument("--jobs", type=int,
                        help="processes to use (default: one per core)")
    options = parser.parse_args()
    wells = read_folder(options.scans, options.jobs)
    if not wells:
        parser.error(f"no W*_ocr.txt files in {options.scans}")
    save_database(wells, options.out / "wells.db")
    save_csv(wells, WELL_COLUMNS, options.out / "wells.csv")
    save_csv(treatment_rows(wells), TREATMENT_COLUMNS,
             options.out / "treatments.csv")
    print(f"{len(wells)} files read")
    for column in ("api_number", "well_name", "operator", "township",
                   "treatments"):
        print(f"  {column}: {sum(bool(well[column]) for well in wells)}")
    for source in ("printed", "worked out"):
        print(f"  position {source}: "
              f"{sum(well['position_from'] == source for well in wells)}")


if __name__ == "__main__":
    main()
