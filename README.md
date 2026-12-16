# Help Desk Ticket System

A small IT help desk app for a made-up dental office, **Riverbend Dental Group**. Staff submit
tickets, technicians assign and work them, and a manager sees which tickets are late and how fast
the team is fixing problems. Built with **Python, Flask, SQLite and SQL**.

![Dashboard](docs/screenshots/dashboard.png)

## What it does

- **Submit a ticket:** pick who needs help, a category, a priority and describe the problem.
- **Work a ticket:** assign a technician, change status (New, In progress, Waiting on user, Resolved),
  change priority and add notes. Every change is saved in the ticket's history.
- **Service levels (SLAs):** each priority has a target time to respond and to resolve.
  Every ticket shows *On track*, *Due soon*, *Overdue*, *Met* or *Missed*.
- **Dashboard:** open tickets, tickets waiting for a technician, overdue tickets and each technician's workload.
- **Reports:** 7 SQL reports (service levels, workload, technician performance, categories,
  weekly volume, departments, overdue list). Each one downloads as a CSV for Excel.
- **Knowledge base:** 3 self-help articles for the most common problems, in [`knowledge-base/`](knowledge-base).

### Help desk rules the app enforces
1. A new ticket starts as **New** with no technician.
2. Assigning a technician to a new ticket moves it to **In progress** and records the *first response* time.
3. A ticket can't change status until a technician is assigned.
4. A ticket can't be **Resolved** without writing down what fixed it. The database also blocks this
   with a `CHECK` rule, so the data stays correct even if the app had a bug.
5. Reopening a resolved ticket clears its resolved time.

| Priority | Means | Respond within | Resolve within |
|---|---|---|---|
| Critical | A team or patient care is stopped | 1 hour | 4 hours |
| High | One person can't work | 2 hours | 8 hours |
| Medium | Work is slowed down | 4 hours | 24 hours |
| Low | A request or small annoyance | 8 hours | 72 hours |

## Database design

Six tables in SQLite ([`sql/schema.sql`](sql/schema.sql)):

```mermaid
erDiagram
    requesters  ||--o{ tickets : submits
    categories  ||--o{ tickets : groups
    priorities  ||--o{ tickets : sets_deadline_for
    technicians |o--o{ tickets : works
    tickets     ||--|{ ticket_updates : has_history
```

- **tickets** is the main table. It points to one requester, one category, one priority and
  (once assigned) one technician, using foreign keys.
- **priorities** holds the SLA targets, so changing a target is one update, not a code change.
- **ticket_updates** is an audit trail: who changed what, and when.

## Sample data

On first run the app creates `helpdesk.db` and fills it with **250 realistic tickets over 12 weeks**
from 30 staff in 7 departments, worked by 4 technicians ([`seed_data.py`](seed_data.py)). The tickets
are made up but follow real help desk patterns: password problems are the most common, Mondays are
busiest, and printer fixes wait on parts. Dates are generated relative to today, so the data always
looks current (exact numbers change slightly depending on the day you run it).

## What the reports show (sample data)

- **Password and login problems are about 30% of all tickets.** A self-service password reset
  (knowledge base article 1) would take the biggest load off the team.
- **About 1 in 5 tickets miss their resolve target.** Low priority tickets miss most often, because
  they get pushed aside by urgent work.
- **Printer and new-user tickets take the longest** (around 30 and 40 hours on average). Printers
  wait on parts and toner; new user setups wait on a manager's approval. Keeping spare toner and
  asking managers to approve access before the start date would cut both.
- **The newest technician misses more targets** than the others, which points to training or pairing
  with the tier 2 technician, not more tickets.

## How to run it

You need **Python 3.10 or newer** ([python.org/downloads](https://www.python.org/downloads/)).
On Windows, open PowerShell in this folder and run:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5000>. (On Mac or Linux use `source .venv/bin/activate`.)

To start over with fresh sample data, stop the app, delete `helpdesk.db` and run it again.

### Run the tests

```powershell
python -m pytest
```

11 automated tests check that pages load, the help desk rules above are enforced, the search box
is safe from SQL injection and the reports export to CSV.

## Project structure

```
app.py               web pages and the help desk rules
database.py          opens the database, creates it on first run, loads report queries
seed_data.py         generates the sample tickets
sql/schema.sql       table design (keys, CHECK rules, indexes)
sql/reports.sql      the 7 report queries
templates/           HTML pages (Jinja templates)
static/style.css     styles
knowledge-base/      3 self-help articles
tests/test_app.py    automated tests
```

## Screenshots

| Ticket list | Working a ticket |
|---|---|
| ![Tickets](docs/screenshots/tickets.png) | ![Ticket](docs/screenshots/ticket.png) |
| **New ticket form** | **Reports** |
| ![New ticket](docs/screenshots/new-ticket.png) | ![Reports](docs/screenshots/reports.png) |

## Ideas for next steps

- Sign-in for technicians and requesters, so the app knows who made each change.
- Email the requester when their ticket is updated.
- Count only business hours toward SLA targets (right now it counts all hours).
- Connect the reports to Power BI or Excel for charts.

**Topics:** IT support · help desk · ticketing · Python · Flask · SQLite · SQL
