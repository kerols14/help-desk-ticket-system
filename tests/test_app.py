"""
Automated tests. Run them with:  python -m pytest
Each test gets its own fresh database in a temporary folder.
"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database  # noqa: E402
from app import create_app  # noqa: E402


@pytest.fixture
def setup(tmp_path):
    db_path = str(tmp_path / "test.db")
    app = create_app(db_path)
    app.config["TESTING"] = True
    return app.test_client(), db_path


def query(db_path, sql, *args):
    with database.open_db(db_path) as conn:
        return conn.execute(sql, args).fetchone()


def new_ticket(client, title="Printer won't print"):
    r = client.post("/tickets/new", data={"requester_id": 1, "category_id": 1, "priority_id": 2,
                                          "title": title, "description": "It says offline."})
    assert r.status_code == 302
    return int(r.headers["Location"].rsplit("/", 1)[1])


def test_every_page_loads(setup):
    client, _ = setup
    for url in ["/", "/tickets", "/tickets?status=all", "/tickets/new", "/tickets/1", "/reports"]:
        assert client.get(url).status_code == 200, url


def test_sample_data_was_loaded(setup):
    _, db = setup
    assert query(db, "SELECT COUNT(*) FROM tickets")[0] > 200
    assert query(db, "SELECT COUNT(*) FROM technicians")[0] == 4


def test_submit_ticket_starts_as_new_and_unassigned(setup):
    client, db = setup
    tid = new_ticket(client)
    t = query(db, "SELECT * FROM tickets WHERE ticket_id = ?", tid)
    assert t["status"] == "New" and t["tech_id"] is None and t["first_response_at"] is None
    assert query(db, "SELECT COUNT(*) FROM ticket_updates WHERE ticket_id = ?", tid)[0] == 1


def test_ticket_needs_a_title(setup):
    client, db = setup
    before = query(db, "SELECT COUNT(*) FROM tickets")[0]
    r = client.post("/tickets/new", data={"requester_id": 1, "category_id": 1, "priority_id": 2,
                                          "title": "", "description": "x"})
    assert r.status_code == 400
    assert query(db, "SELECT COUNT(*) FROM tickets")[0] == before


def test_assigning_starts_work_and_records_first_response(setup):
    client, db = setup
    tid = new_ticket(client)
    client.post(f"/tickets/{tid}/update", data={"tech_id": 1, "status": "New", "priority_id": 2})
    t = query(db, "SELECT * FROM tickets WHERE ticket_id = ?", tid)
    assert t["status"] == "In progress" and t["tech_id"] == 1 and t["first_response_at"] is not None


def test_cannot_resolve_without_technician(setup):
    client, db = setup
    tid = new_ticket(client)
    client.post(f"/tickets/{tid}/update", data={"tech_id": "", "status": "Resolved", "priority_id": 2,
                                                "resolution": "Fixed"})
    assert query(db, "SELECT status FROM tickets WHERE ticket_id = ?", tid)[0] == "New"


def test_cannot_resolve_without_writing_the_fix(setup):
    client, db = setup
    tid = new_ticket(client)
    client.post(f"/tickets/{tid}/update", data={"tech_id": 1, "status": "Resolved", "priority_id": 2})
    assert query(db, "SELECT status FROM tickets WHERE ticket_id = ?", tid)[0] == "New"


def test_resolve_then_reopen(setup):
    client, db = setup
    tid = new_ticket(client)
    client.post(f"/tickets/{tid}/update", data={"tech_id": 1, "status": "Resolved", "priority_id": 2,
                                                "resolution": "Re-added the printer."})
    t = query(db, "SELECT * FROM tickets WHERE ticket_id = ?", tid)
    assert t["status"] == "Resolved" and t["resolved_at"] and t["resolution"] == "Re-added the printer."
    client.post(f"/tickets/{tid}/update", data={"tech_id": 1, "status": "In progress", "priority_id": 2})
    t = query(db, "SELECT * FROM tickets WHERE ticket_id = ?", tid)
    assert t["status"] == "In progress" and t["resolved_at"] is None and t["resolution"] is None


def test_database_blocks_resolved_ticket_without_fix(setup):
    """The CHECK rule in schema.sql protects the data even if the app had a bug."""
    _, db = setup
    with pytest.raises(sqlite3.IntegrityError):
        with database.open_db(db) as conn:
            conn.execute("UPDATE tickets SET status = 'Resolved', resolution = NULL WHERE ticket_id = 1")


def test_search_is_safe_from_sql_injection(setup):
    client, db = setup
    before = query(db, "SELECT COUNT(*) FROM tickets")[0]
    r = client.get("/tickets", query_string={"q": "'; DROP TABLE tickets; --"})
    assert r.status_code == 200
    assert query(db, "SELECT COUNT(*) FROM tickets")[0] == before


def test_reports_download_as_csv(setup):
    client, _ = setup
    r = client.get("/reports/sla_by_priority.csv")
    assert r.status_code == 200 and r.mimetype == "text/csv"
    assert r.data.decode().splitlines()[0].startswith("priority,resolved_tickets")
    assert client.get("/reports/not_a_report.csv").status_code == 404
