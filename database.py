"""Opens the SQLite database, creates it on first run and loads the report queries."""
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import seed_data

HERE = os.path.dirname(os.path.abspath(__file__))


def now_str():
    """The current time in the same text format the database uses."""
    return datetime.now().strftime(seed_data.FMT)


def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row             # lets us write row["title"] instead of row[1]
    conn.execute("PRAGMA foreign_keys = ON")   # SQLite only checks foreign keys when this is on
    return conn


@contextmanager
def open_db(db_path):
    """Use as `with open_db(path) as conn:`. Saves the changes if all went well, then closes."""
    conn = connect(db_path)
    try:
        with conn:          # commits at the end, or rolls back if there was an error
            yield conn
    finally:
        conn.close()


def create_if_missing(db_path, with_sample_data=True):
    """Builds the tables from sql/schema.sql (and sample data) the first time the app runs."""
    if os.path.exists(db_path):
        return
    conn = connect(db_path)
    with open(os.path.join(HERE, "sql", "schema.sql")) as f:
        conn.executescript(f.read())
    if with_sample_data:
        seed_data.seed(conn, datetime.now().replace(microsecond=0))
    conn.close()


def load_reports():
    """Reads sql/reports.sql and splits it into a dict: {query name: SQL text}."""
    with open(os.path.join(HERE, "sql", "reports.sql")) as f:
        text = f.read()
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)
    # parts = [header, name1, sql1, name2, sql2, ...]
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}
