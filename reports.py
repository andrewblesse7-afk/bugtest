"""Use the same SQL predicates for the table, count, chart and export."""

from database import connect
from presentation import result_table


def predicates(search="", start=None, end=None, status="All", failure="All", over=None, source="All"):
    clauses, values = [], []
    if source != "All":
        clauses.append("is_demo = ?")
        values.append(source == "Demo Data")
    if search:
        clauses.append("(instr(lower(name),lower(?)) OR instr(lower(url),lower(?)))")
        values.extend([search, search])
    if start:
        clauses.append("checked_at >= ?")
        values.append(start)
    if end:
        clauses.append("checked_at < ?")
        values.append(end)
    if status == "No HTTP Response":
        clauses.append("actual_status IS NULL")
    elif str(status).endswith("xx"):
        first = int(status[0]) * 100
        clauses.append("actual_status BETWEEN ? AND ?")
        values.extend([first, first + 99])
    elif status != "All":
        clauses.append("actual_status = ?")
        values.append(int(status))
    if failure != "All":
        clauses.append("EXISTS (SELECT 1 FROM json_each(failure_type) WHERE value = ?)")
        values.append(failure)
    if over is not None:
        clauses.append("response_time_ms > ?")
        values.append(over)
    return " WHERE " + " AND ".join(clauses or ["1"]), values


def count_results(filters):
    where, args = predicates(**filters)
    with connect() as db:
        return db.execute("SELECT COUNT(*) FROM check_results" + where, args).fetchone()[0]


def fetch_results(filters, oldest=False, page=None):
    where, args = predicates(**filters)
    order = " ORDER BY checked_at, id" if oldest else " ORDER BY checked_at DESC, id DESC"
    sql = "SELECT * FROM check_results" + where + order
    if page is not None:
        sql += " LIMIT 20 OFFSET ?"
        args.append((page - 1) * 20)
    with connect() as db:
        return [dict(row) for row in db.execute(sql, args)]


def trend_data(filters, count):
    where, args = predicates(**filters)
    if count > 200:
        sql = "SELECT substr(checked_at,1,10) AS time, avg(response_time_ms) AS ms FROM check_results"
        order = " GROUP BY time ORDER BY time"
    else:
        sql = "SELECT checked_at AS time, response_time_ms AS ms FROM check_results"
        order = " ORDER BY time,id"
    with connect() as db:
        rows = db.execute(sql + where + " AND actual_status IS NOT NULL" + order, args)
        return [dict(row) for row in rows]


def export_csv(filters, oldest=False):
    frame = result_table(fetch_results(filters, oldest))
    # Prevent user-entered names or URLs from becoming spreadsheet formulas.
    for col in ("API Name", "URL"):
        frame[col] = frame[col].map(escape_cell)
    return frame.to_csv(index=False).encode("utf-8-sig")


def escape_cell(value):
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value
