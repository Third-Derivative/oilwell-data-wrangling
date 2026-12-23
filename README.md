# SiteScout: oil wells from scanned paper

> **Retired, December 2026.** A class project from DSCI 560 at USC (fall
> 2025, a team of three). This is its final version and it gets no more
> updates.

North Dakota keeps a file for every oil well: hundreds of scanned pages of
forms, letters and drilling logs. This program reads the text of 76 of those
files and pulls out who drilled each well, what it is called, where it is and
how much fluid and sand went into it. A small web page puts them on a map.

## Run it

Python 3.10 or newer. No database server, no keys, no internet.

    pip install -r requirements.txt
    python load_wells.py       # reads the scans, a few seconds
    python app.py              # then open http://127.0.0.1:5000
    python check_answers.py    # checks the results
    python -m pytest

The results are also here as tables: `wells.csv` and `treatments.csv`.

| File | What it does |
| --- | --- |
| `reader.py` | Turns the text of one file into one row |
| `locate.py` | Works out a position from the distances to the section lines |
| `load_wells.py` | Runs the reader on every file and saves the tables |
| `app.py`, `templates/map.html` | The map and the search box |
| `check_answers.py` | Holds the results against the well names and the team's list |
| `ocr.py` | Turns new PDFs into text (needs Tesseract) |
| `ocr_data_output/` | The text of the 76 scans |
| `legacy/first_version.py` | The first reader, kept for comparison |

## What changed

The first version took the first line that looked like an answer. Scans are
full of smudges, and the same form prints a label on one line and its answer
on another, so the first match was often junk. The final version collects
every mention in the file and keeps the one that comes up most.

| Answers out of 76 files | First version | Final version |
| --- | ---: | ---: |
| Map position | 0 | 76 (73 printed, 3 worked out) |
| Township | 9 right | 76 found |
| Well name | 27 right | 76 found |
| Company | 39 right | 76 found |
| State API number | not read | 76 found |
| Fracturing treatment | 1 found | 47 found |

- The first version read "153N 101W" as degrees of latitude and longitude. It
  is a township: a square of land six miles wide.
- **Three positions are worked out, not read.** These old wells' forms give the
  section and the distance in feet from two of its sides, but no usable latitude
  and longitude. `locate.py` starts at the nearest well with a printed
  position and walks the difference. Tried on 48 wells with a known position,
  this is typically 24 feet off and at most 90. The `position_from` column says
  "printed" or "worked out", and the map draws the three as rings.
- **How the positions were checked.** A well's name says where it was drilled:
  "5300 41-18" is township 153N 100W, section 18, bottom left quarter. The
  reader doesn't use this. All 73 printed positions land on the square their
  name gives, a quarter mile across for 49 wells and a mile for 24. The distances
  in the forms are a finer check: they found one position that was 555 feet off,
  now corrected.
- **How the names were checked.** 37 wells are also in the team's own list,
  `well_url.csv`. 25 names are identical. The other 12 are slips in that
  list or wells that were renamed while they were drilled. The other 39
  names have not been checked against anything outside the scans.
- "Right" for the first version means it matched what the same file says most
  often. A township that fits the position is preferred, so the township and
  the position are not two separate proofs.
- The AI cleanup step is gone. It sent only the first 1,500 characters of
  files that average about 335,000, and none of those openings held a
  readable position or any treatment data.
- MySQL is gone, along with the login written into the code. The search box
  no longer pastes what you type into the database query. The map page, which
  was missing from the repo, exists.

## Limits

- 29 files have no treatment. Some wells never had one, and in others the
  table was too smudged to read.
- 25 of the treatments that were found have no readable date.
- Treatment numbers are read from one table, so there is no vote to catch a
  misread digit. Check the scan before relying on one.
- The text in this repo is from the original run of `ocr.py`. The current one
  was tried on 30 pages only. Its text is close to the original but not the
  same, most likely because the Tesseract version differs.
- One more scan, file 90258 (Atlanta #1 SWD), was collected but never turned into
  text, so it isn't in the results.
- The PDFs are not here any more, because they took 1.1 GB. They are public
  files of the North Dakota Department of Mineral Resources, listed by the
  file number in each name.

## Team

Khang Nguyen was the main engineer. Tanya Charan and Nirali Modi worked on
design and testing, and often committed the team's work. `HISTORY.md` lists
the old commits.
