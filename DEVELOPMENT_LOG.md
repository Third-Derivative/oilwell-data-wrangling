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
