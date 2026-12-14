-- Help Desk reports.
-- The app loads each query by its "-- name:" line. You can also paste any of them
-- into DB Browser for SQLite; replace :now with a date such as '2026-12-14 09:00:00'.
-- "Open" means any status except Resolved.
-- Hours between two dates = (julianday(later) - julianday(earlier)) * 24.


-- name: dashboard_counts
-- The four numbers at the top of the dashboard.
SELECT
    SUM(t.status <> 'Resolved')                                   AS open_tickets,
    SUM(t.status = 'New' AND t.tech_id IS NULL)                   AS unassigned,
    SUM(t.status <> 'Resolved'
        AND (julianday(:now) - julianday(t.created_at)) * 24 > p.resolve_hours) AS overdue,
    SUM(t.status = 'Resolved'
        AND t.resolved_at >= datetime(:now, '-7 days'))           AS resolved_last_7_days
FROM tickets t
JOIN priorities p ON p.priority_id = t.priority_id;


-- name: open_by_technician
-- Workload: how many open tickets each technician has, and how many are past their deadline.
SELECT
    COALESCE(te.full_name, '(Unassigned)')                        AS technician,
    COUNT(*)                                                      AS open_tickets,
    SUM((julianday(:now) - julianday(t.created_at)) * 24 > p.resolve_hours) AS overdue,
    ROUND(MAX(julianday(:now) - julianday(t.created_at)), 1)      AS oldest_days
FROM tickets t
JOIN priorities p        ON p.priority_id = t.priority_id
LEFT JOIN technicians te ON te.tech_id = t.tech_id   -- LEFT JOIN keeps unassigned tickets
WHERE t.status <> 'Resolved'
GROUP BY te.full_name
ORDER BY open_tickets DESC;


-- name: sla_by_priority
-- Service levels: average time to respond and resolve, against the target for each priority.
SELECT
    p.name                                                        AS priority,
    COUNT(*)                                                      AS resolved_tickets,
    p.response_hours                                              AS response_target_h,
    ROUND(AVG((julianday(t.first_response_at) - julianday(t.created_at)) * 24), 1) AS avg_response_h,
    p.resolve_hours                                               AS resolve_target_h,
    ROUND(AVG((julianday(t.resolved_at) - julianday(t.created_at)) * 24), 1)       AS avg_resolve_h,
    ROUND(100.0 * AVG((julianday(t.resolved_at) - julianday(t.created_at)) * 24
                      <= p.resolve_hours), 0)                     AS pct_within_target
FROM tickets t
JOIN priorities p ON p.priority_id = t.priority_id
WHERE t.status = 'Resolved'
GROUP BY p.priority_id
ORDER BY p.sort_order;


-- name: by_category
-- Which problems come up most, and how long each kind takes to fix.
SELECT
    c.name                                                        AS category,
    COUNT(*)                                                      AS total_tickets,
    SUM(t.status <> 'Resolved')                                   AS still_open,
    ROUND(AVG(CASE WHEN t.status = 'Resolved'
                   THEN (julianday(t.resolved_at) - julianday(t.created_at)) * 24 END), 1) AS avg_resolve_h,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM tickets), 0)   AS pct_of_all
FROM tickets t
JOIN categories c ON c.category_id = t.category_id
GROUP BY c.category_id
ORDER BY total_tickets DESC;


-- name: weekly_volume
-- Tickets opened vs. resolved each week for the last 8 weeks. If "opened" keeps beating
-- "resolved", the backlog is growing and the team needs help.
WITH opened AS (
    SELECT date(created_at, 'weekday 1', '-7 days') AS week_start, COUNT(*) AS n
    FROM tickets GROUP BY week_start
), closed AS (
    SELECT date(resolved_at, 'weekday 1', '-7 days') AS week_start, COUNT(*) AS n
    FROM tickets WHERE resolved_at IS NOT NULL GROUP BY week_start
)
SELECT o.week_start,
       o.n               AS opened,
       COALESCE(c.n, 0)  AS resolved
FROM opened o
LEFT JOIN closed c ON c.week_start = o.week_start
WHERE o.week_start >= date(:now, '-56 days')
ORDER BY o.week_start;


-- name: overdue_tickets
-- Open tickets past their resolve target, worst first. This is the list a manager chases.
SELECT
    t.ticket_id,
    t.title,
    p.name                                                        AS priority,
    COALESCE(te.full_name, '(Unassigned)')                        AS technician,
    t.status,
    ROUND((julianday(:now) - julianday(t.created_at)) * 24 - p.resolve_hours, 1) AS hours_over
FROM tickets t
JOIN priorities p        ON p.priority_id = t.priority_id
LEFT JOIN technicians te ON te.tech_id = t.tech_id
WHERE t.status <> 'Resolved'
  AND (julianday(:now) - julianday(t.created_at)) * 24 > p.resolve_hours
ORDER BY hours_over DESC;


-- name: by_department
-- Which departments ask for the most help (useful for planning training).
SELECT
    r.department,
    COUNT(*)                                                      AS tickets,
    COUNT(DISTINCT r.requester_id)                                AS people,
    ROUND(1.0 * COUNT(*) / COUNT(DISTINCT r.requester_id), 1)     AS tickets_per_person
FROM tickets t
JOIN requesters r ON r.requester_id = t.requester_id
GROUP BY r.department
ORDER BY tickets DESC;


-- name: technician_performance
-- Resolved tickets per technician and their average resolve time.
SELECT
    te.full_name                                                  AS technician,
    te.tier,
    COUNT(*)                                                      AS resolved_tickets,
    ROUND(AVG((julianday(t.resolved_at) - julianday(t.created_at)) * 24), 1) AS avg_resolve_h,
    ROUND(100.0 * AVG((julianday(t.resolved_at) - julianday(t.created_at)) * 24
                      <= p.resolve_hours), 0)                     AS pct_within_target
FROM tickets t
JOIN technicians te ON te.tech_id = t.tech_id
JOIN priorities p   ON p.priority_id = t.priority_id
WHERE t.status = 'Resolved'
GROUP BY te.tech_id
ORDER BY resolved_tickets DESC;
