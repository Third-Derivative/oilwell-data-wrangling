"""Tests for the reader, the loader and the map page."""

import csv
from collections import Counter
from pathlib import Path

import pytest

import load_wells
from app import create_app
from check_answers import on_named_square
from reader import names_in, read_position, read_treatments, read_well

HERE = Path(__file__).resolve().parent.parent
PAGE = """Well File No. 99999
Well Name and Number
Maple Federal 5300 41-18 9T
API 33-053-99999  153 N 100 W
Latitude: 48° 4' 8.200 N Longitude: 103° 36' 11.950 W
48° 04' 8.20" | -103° 36' 11.95" T153N R100W
8,099.8 -10.4 48.9 49.1 0.00
8,199.8 -10.4 48.9 49.1 0.00
8,299.8 -10.4 48.9 49.1 0.00
Date Stimulated Formation Top Bottom Stages Volume Units
04/24/2015 Three Forks 10882 20300 36 74,826 Barrels
Type Treatment Acid % Lbs Proppant Maximum Pressure
Sand Frac 4,539,124 8672 41.2
"""


@pytest.fixture(scope="module")
def wells():
    """Read all 76 scans once."""
    return load_wells.read_folder(HERE / "ocr_data_output")


@pytest.fixture(scope="module")
def client(wells, tmp_path_factory):
    """Serve a fresh database."""
    path = tmp_path_factory.mktemp("data") / "wells.db"
    load_wells.save_database(wells, path)
    return create_app(path).test_client()


def test_made_up_page():
    well = read_well(PAGE, "99999")
    assert well["api_number"] == "33-053-99999"
    assert well["well_name"] == "Maple Federal 5300 41-18 9T"
    assert well["township"] == "153N 100W"
    assert (well["latitude"], well["longitude"]) == (48.06894, -103.60332)
    assert well["treatments"] == [{
        "date": "2015-04-24", "formation": "Three Forks",
        "fluid_barrels": 74826, "sand_pounds": 4539124}]


def test_empty_page_gives_no_answers():
    well = read_well("", "1")
    assert well["well_name"] is None
    assert well["latitude"] is None and well["longitude"] is None
    assert well["treatments"] == []


def test_drilling_log_is_not_a_position():
    assert read_position("48.9 49.1 0.00\n103.6 36.1 11.95\n" * 9) == (
        None, None)


@pytest.mark.parametrize("scanned, name", [
    ("Maple 5300 41-18 97", ("Maple 5300 41-18", "9T")),
    ("Maple 5300 41-18 128", ("Maple 5300 41-18", "12B")),
    ("Maple 5300 41-18 1372", ("Maple 5300 41-18", "13T2")),
    ("MAPLE §300 11-187", ("Maple 5300 11-18T", "")),
    ("Maple 1-36-25H", ("Maple 1-36-25H", "")),
])
def test_scanner_slips_in_names(scanned, name):
    assert list(names_in(scanned))[0] == name


def test_repeats_of_one_treatment_are_merged():
    lines = [line for line in PAGE.splitlines()[-4:]] * 3
    assert len(read_treatments(lines)) == 1


def test_every_file_is_read(wells):
    assert len(wells) == 76
    for column in ("api_number", "well_name", "operator", "township"):
        assert all(well[column] for well in wells)
    assert len({well["api_number"] for well in wells}) == 76
    assert len({well["well_name"] for well in wells}) == 76
    assert sum(bool(well["treatments"]) for well in wells) == 47


def test_every_position_fits_its_name(wells):
    fits = Counter(on_named_square(well) for well in wells)
    assert fits == {True: 73, None: 3}


def test_saved_tables_are_current(wells, tmp_path):
    for name, rows, columns in (
            ("wells.csv", wells, load_wells.WELL_COLUMNS),
            ("treatments.csv", load_wells.treatment_rows(wells),
             load_wells.TREATMENT_COLUMNS)):
        load_wells.save_csv(rows, columns, tmp_path / name)
        assert (tmp_path / name).read_text() == (HERE / name).read_text()


def test_one_known_treatment(wells):
    with open(HERE / "treatments.csv", encoding="utf-8") as handle:
        rows = {row["file_number"]: row for row in csv.DictReader(handle)}
    assert rows["20407"]["sand_pounds"] == "4539124"
    assert rows["20407"]["fluid_barrels"] == "74826"


def test_page_opens(client):
    answer = client.get("/")
    assert answer.status_code == 200
    assert b"76 well files" in answer.data


def test_search(client):
    names = {row["well_name"]
             for row in client.get("/api/search?q=kline").get_json()}
    assert len(names) == 12
    assert client.get("/api/search?q=").get_json() == []


@pytest.mark.parametrize("words", ["%", "_", "' OR '1'='1", "\\"])
def test_search_treats_signs_as_text(client, words):
    answer = client.get("/api/search", query_string={"q": words})
    assert answer.status_code == 200
    assert answer.get_json() == []
