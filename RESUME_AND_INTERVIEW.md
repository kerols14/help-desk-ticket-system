# How to present this project

## Resume entry
**Help Desk Ticket System** | Python, Flask, SQLite, SQL, HTML/CSS | *link to your GitHub repo*

Pick 2 to 3 of these bullets:
- Built a web-based IT help desk ticketing system (Python, Flask, SQLite) to submit, assign, prioritize and resolve support tickets, with a full change history for every ticket.
- Designed a 6-table relational database with foreign keys, CHECK constraints and indexes, and modeled service level targets (SLAs) for 4 priority levels.
- Wrote 7 SQL reports (joins, CTEs, aggregates, date math) covering SLA compliance, technician workload, ticket volume trends and overdue tickets, exportable to CSV for Excel.
- Analyzed 250 sample tickets and found password issues made up ~30% of volume; wrote 3 self-service knowledge base articles targeting the most common problems.
- Enforced help desk business rules in code and in the database (no resolving without a documented fix, first-response tracking) and covered them with 11 automated tests (pytest).

## The 60-second interview explanation
> "Help desk is one of the most common first jobs in IT, so I built the system a help desk runs on. It's a web app for a made-up dental office. An employee submits a ticket with a category and a priority. A technician assigns it to themselves, adds notes, and resolves it, and the app records every change.
>
> Each priority has a service level target, like Critical tickets must be fixed within 4 hours, so every ticket shows whether it's on track or overdue. The dashboard shows what's waiting to be assigned and who has the most work.
>
> The part I focused on was the database and the reports. I designed six tables in SQLite and wrote SQL reports a help desk manager would use: are we meeting our targets, what kinds of problems come up most, and is the backlog growing. In the sample data, about 30% of tickets were password problems, so I wrote a knowledge base article on self-service password resets, since that would cut the most tickets.
>
> I also wrote automated tests for the rules, like a ticket can't be closed without writing down the fix."

## Questions you might get, and good answers

**What is an SLA?**
A service level agreement: a promise about how fast support will respond and fix things. Here each
priority has two targets, time to first response and time to resolve.

**How do you calculate if a ticket met its SLA?**
Resolved time minus created time, in hours, compared to the priority's target. In SQLite that's
`(julianday(resolved_at) - julianday(created_at)) * 24 <= resolve_hours`.

**Why a separate ticket_updates table instead of a "notes" column?**
A ticket has many updates over time. Storing them as separate rows keeps a full history (who, what,
when), which is how real systems like ServiceNow or Jira Service Management keep an audit trail.

**Why LEFT JOIN in the workload report?**
Unassigned tickets have no technician. An inner join would drop them, and they're exactly the ones
a manager needs to see.

**How did you prevent SQL injection?**
User input is never pasted into the SQL text. The app passes values as parameters (`:q`), and the
database treats them as data, not code. There's a test that searches for `'; DROP TABLE tickets; --`.

**Why put rules in the database too (CHECK constraint)?**
Defense in depth. The app checks the rule and shows a friendly message, but if someone edits the
data another way, the database still refuses a resolved ticket with no fix written down.

**Is the data real?**
No, it's generated sample data, written to follow realistic patterns. The app works the same with real tickets.

**What would you do next?**
Sign-ins so the app knows who made each change, email notifications, and counting only business hours toward SLA targets.

## Key terms to know
- **Ticket life cycle:** New, In progress, Waiting on user, Resolved.
- **Tier 1 / tier 2:** front-line support handles common issues; harder ones are escalated to tier 2.
- **First response time vs. resolution time:** how fast someone picks it up vs. how fast it's fixed.
- **Backlog:** open tickets not yet resolved. If more tickets come in each week than get resolved, the backlog grows.
- **Knowledge base:** self-help articles that let users fix common problems without a ticket.
- **Foreign key:** a column that points to a row in another table (`tickets.tech_id` points to `technicians.tech_id`).
- **CHECK constraint:** a rule the database enforces on every row.
