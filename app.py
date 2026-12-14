"""
Help Desk Ticket System: a small Flask web app on top of a SQLite database.

Run it with:  python app.py   then open http://127.0.0.1:5000
"""
import csv
import io
import os
from datetime import datetime

from flask import Flask, Response, abort, flash, redirect, render_template, request, url_for

import database

STATUSES = ["New", "In progress", "Waiting on user", "Resolved"]

# One query used by the ticket list, the dashboard and the ticket page.
# It joins the lookup tables and works out each ticket's deadline and SLA state.
TICKET_SELECT = """
SELECT t.*,
       r.full_name  AS requester, r.department,
       c.name       AS category,
       p.name       AS priority, p.sort_order AS priority_rank, p.response_hours, p.resolve_hours,
       te.full_name AS technician,
       datetime(t.created_at, '+' || p.resolve_hours || ' hours') AS due_at,
       CASE
         WHEN t.status = 'Resolved' AND julianday(t.resolved_at) <= julianday(t.created_at) + p.resolve_hours / 24.0
              THEN 'Met'
         WHEN t.status = 'Resolved' THEN 'Missed'
         WHEN julianday(:now) > julianday(t.created_at) + p.resolve_hours / 24.0 THEN 'Overdue'
         WHEN julianday(:now) > julianday(t.created_at) + p.resolve_hours * 0.75 / 24.0 THEN 'Due soon'
         ELSE 'On track'
       END AS sla
FROM tickets t
JOIN requesters r        ON r.requester_id = t.requester_id
JOIN categories c        ON c.category_id = t.category_id
JOIN priorities p        ON p.priority_id = t.priority_id
LEFT JOIN technicians te ON te.tech_id = t.tech_id
"""


def create_app(db_path=None, with_sample_data=True):
    app = Flask(__name__)
    app.secret_key = os.environ.get("SECRET_KEY", "dev-only-secret")  # needed for flash messages
    db_path = db_path or os.path.join(database.HERE, "helpdesk.db")
    database.create_if_missing(db_path, with_sample_data)
    reports = database.load_reports()

    def db():
        return database.open_db(db_path)

    def lookups(conn):
        """The drop-down lists used on the forms."""
        return {
            "requesters": conn.execute("SELECT * FROM requesters ORDER BY full_name").fetchall(),
            "categories": conn.execute("SELECT * FROM categories ORDER BY name").fetchall(),
            "priorities": conn.execute("SELECT * FROM priorities ORDER BY sort_order").fetchall(),
            "technicians": conn.execute("SELECT * FROM technicians WHERE active = 1 ORDER BY full_name").fetchall(),
            "statuses": STATUSES,
        }

    # ---------------------------------------------------------------- dashboard
    @app.route("/")
    def dashboard():
        now = database.now_str()
        with db() as conn:
            counts = conn.execute(reports["dashboard_counts"], {"now": now}).fetchone()
            workload = conn.execute(reports["open_by_technician"], {"now": now}).fetchall()
            overdue = conn.execute(reports["overdue_tickets"], {"now": now}).fetchall()[:8]
            unassigned = conn.execute(
                TICKET_SELECT + " WHERE t.status = 'New' AND t.tech_id IS NULL ORDER BY p.sort_order, t.created_at",
                {"now": now}).fetchall()
        return render_template("dashboard.html", counts=counts, workload=workload,
                               overdue=overdue, unassigned=unassigned)

    # ---------------------------------------------------------------- ticket list
    @app.route("/tickets")
    def ticket_list():
        # Filters come from the URL, e.g. /tickets?status=open&tech=2&q=printer
        status = request.args.get("status", "open")
        tech = request.args.get("tech", "")
        priority = request.args.get("priority", "")
        q = request.args.get("q", "").strip()

        where, params = [], {"now": database.now_str()}
        if status == "open":
            where.append("t.status <> 'Resolved'")
        elif status in STATUSES:
            where.append("t.status = :status")
            params["status"] = status
        if tech == "none":
            where.append("t.tech_id IS NULL")
        elif tech.isdigit():
            where.append("t.tech_id = :tech")
            params["tech"] = int(tech)
        if priority.isdigit():
            where.append("t.priority_id = :priority")
            params["priority"] = int(priority)
        if q:
            # Values are passed as parameters, never pasted into the SQL text (prevents SQL injection).
            where.append("(t.title LIKE :q OR t.description LIKE :q OR r.full_name LIKE :q)")
            params["q"] = f"%{q}%"

        sql = TICKET_SELECT + (" WHERE " + " AND ".join(where) if where else "")
        sql += " ORDER BY (t.status = 'Resolved'), p.sort_order, t.created_at DESC"
        with db() as conn:
            tickets = conn.execute(sql, params).fetchall()
            lists = lookups(conn)
        return render_template("tickets.html", tickets=tickets, filters=request.args,
                               status=status, **lists)

    # ---------------------------------------------------------------- new ticket
    @app.route("/tickets/new", methods=["GET", "POST"])
    def new_ticket():
        with db() as conn:
            lists = lookups(conn)
        form = request.form
        if request.method == "POST":
            errors = []
            title = form.get("title", "").strip()
            description = form.get("description", "").strip()
            if not title:
                errors.append("Give the ticket a short title.")
            if len(title) > 120:
                errors.append("Keep the title under 120 characters.")
            if not description:
                errors.append("Describe the problem.")
            ids = {}
            for field, table in [("requester_id", "requesters"), ("category_id", "categories"),
                                 ("priority_id", "priorities")]:
                value = form.get(field, "")
                if not value.isdigit() or not any(row[0] == int(value) for row in lists[table]):
                    errors.append(f"Choose a {field.replace('_id', '')}.")
                else:
                    ids[field] = int(value)
            if errors:
                for e in errors:
                    flash(e, "error")
                return render_template("new_ticket.html", form=form, **lists), 400

            now = database.now_str()
            with db() as conn:
                cur = conn.execute(
                    """INSERT INTO tickets (title, description, requester_id, category_id, priority_id, created_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (title, description, ids["requester_id"], ids["category_id"], ids["priority_id"], now))
                ticket_id = cur.lastrowid
                conn.execute("INSERT INTO ticket_updates (ticket_id, author, note, created_at) VALUES (?, ?, ?, ?)",
                             (ticket_id, "System", "Ticket submitted.", now))
            flash(f"Ticket #{ticket_id} submitted.", "ok")
            return redirect(url_for("ticket_detail", ticket_id=ticket_id))
        return render_template("new_ticket.html", form=form, **lists)

    # ---------------------------------------------------------------- one ticket
    @app.route("/tickets/<int:ticket_id>")
    def ticket_detail(ticket_id):
        with db() as conn:
            ticket = conn.execute(TICKET_SELECT + " WHERE t.ticket_id = :id",
                                  {"now": database.now_str(), "id": ticket_id}).fetchone()
            if ticket is None:
                abort(404)
            history = conn.execute("SELECT * FROM ticket_updates WHERE ticket_id = ? ORDER BY created_at, update_id",
                                   (ticket_id,)).fetchall()
            lists = lookups(conn)
        return render_template("ticket.html", t=ticket, history=history, **lists)

    @app.route("/tickets/<int:ticket_id>/update", methods=["POST"])
    def update_ticket(ticket_id):
        """Assign, change status or priority, and add a note. The help desk rules live here."""
        form = request.form
        with db() as conn:
            t = conn.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
            if t is None:
                abort(404)
            techs = {row["tech_id"]: row["full_name"] for row in
                     conn.execute("SELECT tech_id, full_name FROM technicians WHERE active = 1")}
            priorities = {row["priority_id"]: row["name"] for row in conn.execute("SELECT * FROM priorities")}

            tech_id = int(form["tech_id"]) if form.get("tech_id", "").isdigit() else None
            status = form.get("status", t["status"])
            priority_id = int(form["priority_id"]) if form.get("priority_id", "").isdigit() else t["priority_id"]
            note = form.get("note", "").strip()
            resolution = form.get("resolution", "").strip()

            # --- Rules ---
            errors = []
            if tech_id is not None and tech_id not in techs:
                errors.append("That technician doesn't exist.")
            if status not in STATUSES:
                errors.append("Unknown status.")
            if priority_id not in priorities:
                errors.append("Unknown priority.")
            # 1. Assigning a new ticket starts work on it.
            if tech_id and t["status"] == "New" and status == "New":
                status = "In progress"
            # 2. Only an assigned ticket can be worked on or closed.
            if status != "New" and tech_id is None:
                errors.append("Assign a technician before changing the status.")
            # 3. A ticket can't be resolved without writing down what fixed it.
            if status == "Resolved" and not resolution:
                errors.append("Write what fixed the problem before resolving the ticket.")
            if errors:
                for e in errors:
                    flash(e, "error")
                return redirect(url_for("ticket_detail", ticket_id=ticket_id))

            now = database.now_str()
            changes = []
            if tech_id != t["tech_id"]:
                changes.append(f"Assigned to {techs[tech_id]}." if tech_id else "Unassigned.")
            if priority_id != t["priority_id"]:
                changes.append(f"Priority changed to {priorities[priority_id]}.")
            if status != t["status"]:
                changes.append(f"Status changed to {status}." if status != "Resolved" else f"Resolved: {resolution}")
            if note:
                changes.append(note)
            if not changes:
                flash("Nothing changed.", "error")
                return redirect(url_for("ticket_detail", ticket_id=ticket_id))

            # 4. The first time a technician acts on a ticket is its "first response" (used for SLA reports).
            first_response = t["first_response_at"] or (now if tech_id else None)
            # 5. Reopening a resolved ticket clears its resolved time.
            resolved_at = (t["resolved_at"] or now) if status == "Resolved" else None
            conn.execute(
                """UPDATE tickets SET tech_id = ?, status = ?, priority_id = ?, first_response_at = ?,
                          resolved_at = ?, resolution = ? WHERE ticket_id = ?""",
                (tech_id, status, priority_id, first_response, resolved_at,
                 resolution if status == "Resolved" else None, ticket_id))
            author = techs.get(tech_id, "Help desk")
            conn.execute("INSERT INTO ticket_updates (ticket_id, author, note, created_at) VALUES (?, ?, ?, ?)",
                         (ticket_id, author, " ".join(changes), now))
        flash("Ticket updated.", "ok")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))

    # ---------------------------------------------------------------- reports
    REPORT_TITLES = {
        "sla_by_priority": "Service levels by priority (resolved tickets)",
        "open_by_technician": "Open tickets by technician",
        "technician_performance": "Technician performance (resolved tickets)",
        "by_category": "Tickets by category",
        "weekly_volume": "Tickets opened vs. resolved, last 8 weeks",
        "by_department": "Tickets by department",
        "overdue_tickets": "Overdue open tickets",
    }

    @app.route("/reports")
    def report_page():
        now = database.now_str()
        with db() as conn:
            results = {name: conn.execute(reports[name], {"now": now}).fetchall() for name in REPORT_TITLES}
        return render_template("reports.html", results=results, titles=REPORT_TITLES)

    @app.route("/reports/<name>.csv")
    def report_csv(name):
        """Download any report as a CSV file to open in Excel."""
        if name not in REPORT_TITLES:
            abort(404)
        with db() as conn:
            cur = conn.execute(reports[name], {"now": database.now_str()})
            out = io.StringIO()
            writer = csv.writer(out)
            writer.writerow([col[0] for col in cur.description])
            writer.writerows(cur.fetchall())
        return Response(out.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": f"attachment; filename={name}.csv"})

    @app.template_filter("short")
    def short_date(value):
        """'2026-12-14 09:30:00' -> 'Dec 14, 9:30 AM'"""
        if not value:
            return ""
        d = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        return d.strftime("%b %d, %I:%M %p").replace(" 0", " ")

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
