-- Help Desk Ticket System: database design
-- Six tables. Each ticket belongs to one requester, one category and one priority,
-- and may be assigned to one technician. Every change to a ticket is logged in ticket_updates.

PRAGMA foreign_keys = ON;

-- People who ask for help (employees of the made-up company "Riverbend Dental Group").
CREATE TABLE requesters (
    requester_id  INTEGER PRIMARY KEY,
    full_name     TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    department    TEXT NOT NULL
);

-- IT staff who work tickets.
CREATE TABLE technicians (
    tech_id    INTEGER PRIMARY KEY,
    full_name  TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE,
    tier       INTEGER NOT NULL CHECK (tier IN (1, 2)),   -- 1 = front line, 2 = escalation
    active     INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);

-- What kind of problem it is.
CREATE TABLE categories (
    category_id  INTEGER PRIMARY KEY,
    name         TEXT NOT NULL UNIQUE
);

-- Priority levels and their service level targets (SLA), in hours.
CREATE TABLE priorities (
    priority_id     INTEGER PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE,
    sort_order      INTEGER NOT NULL,
    response_hours  REAL NOT NULL,   -- a technician must respond within this time
    resolve_hours   REAL NOT NULL    -- the ticket must be resolved within this time
);

CREATE TABLE tickets (
    ticket_id          INTEGER PRIMARY KEY,
    title              TEXT NOT NULL,
    description        TEXT NOT NULL,
    requester_id       INTEGER NOT NULL REFERENCES requesters(requester_id),
    category_id        INTEGER NOT NULL REFERENCES categories(category_id),
    priority_id        INTEGER NOT NULL REFERENCES priorities(priority_id),
    tech_id            INTEGER REFERENCES technicians(tech_id),       -- empty until assigned
    status             TEXT NOT NULL DEFAULT 'New'
                       CHECK (status IN ('New', 'In progress', 'Waiting on user', 'Resolved')),
    created_at         TEXT NOT NULL,   -- dates are stored as 'YYYY-MM-DD HH:MM:SS'
    first_response_at  TEXT,            -- first time a technician touched it
    resolved_at        TEXT,
    resolution         TEXT,            -- what fixed it (required to resolve)
    -- A resolved ticket must have a fix written down and a resolved time.
    CHECK (status <> 'Resolved' OR (resolved_at IS NOT NULL AND resolution IS NOT NULL))
);

-- The ticket's history: notes, assignments and status changes.
CREATE TABLE ticket_updates (
    update_id   INTEGER PRIMARY KEY,
    ticket_id   INTEGER NOT NULL REFERENCES tickets(ticket_id),
    author      TEXT NOT NULL,
    note        TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

-- Indexes make the common lookups (open tickets, a ticket's history) fast.
CREATE INDEX idx_tickets_status   ON tickets(status);
CREATE INDEX idx_tickets_tech     ON tickets(tech_id);
CREATE INDEX idx_updates_ticket   ON ticket_updates(ticket_id);
