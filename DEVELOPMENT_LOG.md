# Development log

## 2026-12: final version

- New reader: every answer is a vote over the whole file. Kept as one
  module of regular expressions and counters, standard library only.
- A position must be written as degrees, minutes and seconds. Without that
  rule, drilling logs with columns such as "48.9 49.1" won the vote.
- T is often scanned as 7 and B as 8 at the end of a name ("9T", "12B").
  Both are put back.
- `check_answers.py` compares positions with the spot in each name. It caught
  two bad positions during the work (files 28194 and 28652).
- SQLite in place of MySQL, a search that escapes what is typed, and a map
  page drawn on the section grid with no outside map service.
- Removed: `llm_cleanup.py`, `latlong.py` and `llm_finder.py`, which needed a
  paid key, a copy of the old reader, and the PDFs.
- Passwords and keys taken out of the code. Older commits were replaced for
  the same reason. See `HISTORY.md`.

## 2026-12-23: 76 positions, and faster

- Three files print no usable position. It is now worked out from what they do
  print: the section, and the distance in feet from two of its sides. The
  new `locate.py` starts at the nearest well with a printed position and walks
  the difference. The table and the map say which positions are worked out.
- Tried on 48 wells whose position is known, with their whole section hidden,
  this is typically 24 feet off and at most 90. The other 25 have too few
  clear readings of the section or the distances to be used in the test.
- The same comparison found a mistake. Jefferies 5301 43-12B was 555 feet off:
  its drilling plan prints the "site centre", which is the well next door, and
  that got the most votes. Site centres are now skipped. It is still about
  70 feet off, because the file mostly prints the spot from before the well was
  moved 100 feet. Nine other positions changed by 40 feet or less.
- `load_wells.py` reads the files side by side: about 8 seconds before, 2 to 3
  now. `ocr.py` reads the pages side by side: 30 real pages took 31 seconds
  before and 9 now, with the same text. Both on a four-core machine.

## Why three positions were missing

- They are the oldest wells here, and their forms ask for the section and the
  distances but not for latitude and longitude.
- Files 11745 and 15358 do print a position, but only on a drilling company's
  survey pages from 2002 and 2003. The scan text garbled it, and it is
  wrong: it puts both wells about 0.85 miles from where the forms say they are.
  It is not used. A sharper scan of file 11920 found no position at all.
- As an outside check, public well listings (ShaleXP, DrillingEdge) put the three
  wells 20 to 23 feet from the worked-out positions. Those listings may be based
  on the same distances.

## What went wrong, and next time

In the class version:

- It took the first match for each field. In a scan the first match is often a
  smudge or a label.
- "153N 101W" was read as degrees. Every well should be in North Dakota, and no
  check said so.
- The AI cleanup got only the first 1,500 characters of each file, where the
  answers aren't.
- One of the 77 PDFs, file 90258, was never turned into text.

In this version:

- "73 of 73 positions fit the well's name" was true and still missed the
  Jefferies mistake, because the square in a name is a quarter mile wide.

Next time:

- Read the same fact in two different ways and compare them. That found more than
  any amount of voting.
- Look at the pages where a field comes back empty before writing "not in the
  file".
- Scan at a higher resolution. Small print, such as those survey pages, needs it.
- Count the files going in and the rows coming out.
