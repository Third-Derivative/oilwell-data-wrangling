"""Map and search page for the wells.

Run load_wells.py first, then:

    python app.py

and open http://127.0.0.1:5000. Nothing is loaded from other sites.
"""

import sqlite3
from pathlib import Path

from flask import Flask, jsonify, render_template, request

DATABASE = Path(__file__).resolve().parent / "wells.db"
SEARCH_LIMIT = 100
SEARCH = """
SELECT * FROM wells
WHERE well_name LIKE :term ESCAPE '\\'
   OR operator LIKE :term ESCAPE '\\'
   OR api_number LIKE :term ESCAPE '\\'
   OR file_number LIKE :term ESCAPE '\\'
ORDER BY well_name
LIMIT :limit
"""


def create_app(database=DATABASE):
    """Build the app around one database file."""
    app = Flask(__name__)

    def query(sql, values=()):
        connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            return [dict(row) for row in connection.execute(sql, values)]
        finally:
            connection.close()

    @app.get("/")
    def index():
        wells = query("SELECT * FROM wells ORDER BY well_name")
        treatments = {}
        for row in query("SELECT * FROM treatments ORDER BY date"):
            treatments.setdefault(row.pop("file_number"), []).append(row)
        for well in wells:
            well["treatments"] = treatments.get(well["file_number"], [])
        return render_template("map.html", wells=wells)

    @app.get("/api/search")
    def search():
        words = request.args.get("q", "").strip()
        if not words:
            return jsonify([])
        # % and _ mean "anything" to LIKE, so typed ones are escaped.
        for sign in "\\%_":
            words = words.replace(sign, "\\" + sign)
        return jsonify(query(SEARCH, {"term": f"%{words}%",
                                      "limit": SEARCH_LIMIT}))

    return app


if __name__ == "__main__":
    if not DATABASE.exists():
        raise SystemExit("wells.db is missing. Run load_wells.py first.")
    create_app().run()
