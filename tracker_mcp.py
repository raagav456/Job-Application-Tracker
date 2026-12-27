# tracker_mcp.py
# Job application tracker exposed as an MCP server (tools + resource).
# Storage: PostgreSQL (e.g. Neon free tier). Connection string comes from DATABASE_URL.

import os

import psycopg
from psycopg.rows import dict_row
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

mcp = FastMCP(
    "job-tracker",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", "8000")),
)


def get_conn():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id SERIAL PRIMARY KEY,
                company TEXT NOT NULL,
                location TEXT,
                applied BOOLEAN NOT NULL DEFAULT FALSE,
                status TEXT,
                stage TEXT
            )
        """)


def to_yes_no(row: dict) -> dict:
    row["applied"] = "Yes" if row["applied"] else "No"
    return row


# ---------- Tools (actions Claude can take) ----------

@mcp.tool()
def add_application(company: str, location: str = "", applied: bool = False,
                    status: str = "", stage: str = "") -> str:
    """Add a job to the tracker. Use when the user mentions a company they applied to or are considering.
    applied: True if the user has submitted an application, False otherwise."""
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO applications (company, location, applied, status, stage)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (company, location, applied, status, stage),
        )
        new_id = cur.fetchone()["id"]
    return (f"Added #{new_id}: {company} ({location or 'no location'}), "
            f"applied: {'Yes' if applied else 'No'}")


@mcp.tool()
def update_application(id: int, applied: bool | None = None,
                       status: str | None = None, stage: str | None = None) -> str:
    """Update the applied flag, status, or stage of an existing application by its id."""
    fields, values = [], []
    if applied is not None:
        fields.append("applied = %s")
        values.append(applied)
    if status is not None:
        fields.append("status = %s")
        values.append(status)
    if stage is not None:
        fields.append("stage = %s")
        values.append(stage)
    if not fields:
        return "Nothing to update."

    values.append(id)
    with get_conn() as conn:
        cur = conn.execute(
            f"UPDATE applications SET {', '.join(fields)} WHERE id = %s", values
        )
        updated = cur.rowcount
    return f"Updated #{id}." if updated else f"No application with id {id}."


@mcp.tool()
def list_applications(applied: bool | None = None, status: str = "") -> list[dict]:
    """List applications. Optionally filter by applied (True/False) or by status text."""
    sql = "SELECT id, company, location, applied, status, stage FROM applications WHERE TRUE"
    params = []
    if applied is not None:
        sql += " AND applied = %s"
        params.append(applied)
    if status:
        sql += " AND status = %s"
        params.append(status)
    sql += " ORDER BY id DESC"

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [to_yes_no(dict(r)) for r in rows]


# ---------- Resource (read-only data Claude can load) ----------

@mcp.resource("tracker://summary")
def tracker_summary() -> str:
    """Counts of applications by Applied flag and by Status."""
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM applications").fetchone()["n"]
        applied = conn.execute(
            "SELECT COUNT(*) AS n FROM applications WHERE applied = TRUE"
        ).fetchone()["n"]
        by_status = conn.execute(
            """SELECT COALESCE(NULLIF(status, ''), 'No status') AS status, COUNT(*) AS n
               FROM applications GROUP BY 1 ORDER BY n DESC"""
        ).fetchall()

    lines = [
        f"Total companies tracked: {total}",
        f"Applied: {applied}",
        f"Not applied yet: {total - applied}",
        "",
        "By status:",
    ]
    lines += [f"- {r['status']}: {r['n']}" for r in by_status]
    return "\n".join(lines)


if __name__ == "__main__":
    init_db()
    if os.environ.get("MCP_TRANSPORT") == "http":
        mcp.run(transport="streamable-http")   # for the Inspector
    else:
        mcp.run()                              # stdio, for Claude Desktop