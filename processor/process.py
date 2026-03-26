"""
processor/process.py
--------------------
ETL layer: reads raw events from the `events` table, aggregates them
per claim, determines the final status, calculates settlement time,
and upserts the results into the `claims` table.

Run:
  python processor/process.py
"""

import os
import sqlite3
from datetime import datetime

# ── paths ─────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, "..", "database", "claims.db")

# ── status priority (higher index = more "final") ────────────────────────────
# Used to derive the most advanced status from a claim's event history
STATUS_PRIORITY = {
    "CLAIM_CREATED":  0,
    "CLAIM_REVIEW":   1,
    "CLAIM_APPROVED": 2,
    "CLAIM_REJECTED": 2,
    "CLAIM_SETTLED":  3,
}

EVENT_TO_STATUS = {
    "CLAIM_CREATED":  "PENDING",
    "CLAIM_REVIEW":   "PENDING",
    "CLAIM_APPROVED": "APPROVED",
    "CLAIM_REJECTED": "REJECTED",
    "CLAIM_SETTLED":  "SETTLED",
}


# ── helpers ───────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def parse_ts(ts_str: str):
    """Parse an ISO timestamp string into a datetime object."""
    return datetime.strptime(ts_str, "%Y-%m-%dT%H:%M:%S")


# ── ETL logic ─────────────────────────────────────────────────────────────────

def load_events(conn) -> dict:
    """
    Read all rows from `events` and group them by claim_id.
    Returns: { claim_id: [row, ...] }  sorted by timestamp ascending.
    """
    cursor = conn.execute(
        "SELECT claim_id, event_type, timestamp FROM events ORDER BY timestamp ASC"
    )
    rows = cursor.fetchall()

    grouped = {}
    for row in rows:
        cid = row["claim_id"]
        grouped.setdefault(cid, []).append(dict(row))

    print(f"[load_events] Loaded {len(rows)} events across {len(grouped)} claims.")
    return grouped


def derive_claim(claim_id: str, events: list) -> dict:
    """
    Given a list of events for one claim, determine:
      - status       : most advanced status reached
      - created_time : timestamp of CLAIM_CREATED
      - settled_time : timestamp of CLAIM_SETTLED (or None)
    """
    created_time  = None
    settled_time  = None
    current_status = "PENDING"
    current_priority = -1

    for evt in events:
        etype = evt["event_type"]
        ts    = evt["timestamp"]

        if etype == "CLAIM_CREATED":
            created_time = ts

        if etype == "CLAIM_SETTLED":
            settled_time = ts

        priority = STATUS_PRIORITY.get(etype, 0)
        if priority > current_priority:
            current_priority = priority
            current_status   = EVENT_TO_STATUS.get(etype, "PENDING")

    return {
        "claim_id":     claim_id,
        "status":       current_status,
        "created_time": created_time,
        "settled_time": settled_time,
    }


def calculate_settlement_time(claim: dict):
    """
    Return settlement duration in hours (float), or None if not settled.
    """
    if claim["created_time"] and claim["settled_time"]:
        created = parse_ts(claim["created_time"])
        settled = parse_ts(claim["settled_time"])
        delta = settled - created
        return round(delta.total_seconds() / 3600, 2)
    return None


def upsert_claims(conn, processed: list):
    """
    Insert or replace each processed claim into the `claims` table.
    """
    sql = """
        INSERT OR REPLACE INTO claims (claim_id, status, created_time, settled_time)
        VALUES (:claim_id, :status, :created_time, :settled_time)
    """
    conn.executemany(sql, processed)
    conn.commit()
    print(f"[upsert_claims] Upserted {len(processed)} claims.")


# ── analytics preview ─────────────────────────────────────────────────────────

def print_analytics(conn):
    """Print a quick summary table to stdout after processing."""
    rows = conn.execute(
        "SELECT status, COUNT(*) as cnt FROM claims GROUP BY status"
    ).fetchall()

    total = conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]

    settled = conn.execute(
        """
        SELECT AVG(
            (julianday(settled_time) - julianday(created_time)) * 24
        ) as avg_hours
        FROM claims
        WHERE settled_time IS NOT NULL
        """
    ).fetchone()[0]

    print("\n" + "="*40)
    print("  Claims Summary")
    print("="*40)
    print(f"  Total claims : {total}")
    for row in rows:
        print(f"  {row['status']:<12}: {row['cnt']}")
    if settled:
        print(f"  Avg settle   : {round(settled, 2)} hours")
    print("="*40 + "\n")


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    print(f"\n[processor] Using database: {os.path.abspath(DB_PATH)}\n")

    if not os.path.exists(DB_PATH):
        print("ERROR: Database not found. Run the backend first to initialise it.")
        return

    conn = get_db()

    # Step 1 – Extract
    grouped = load_events(conn)

    # Step 2 – Transform
    processed = []
    for claim_id, events in grouped.items():
        claim = derive_claim(claim_id, events)
        hours = calculate_settlement_time(claim)
        if hours is not None:
            print(f"  {claim_id}: status={claim['status']}  settle_time={hours}h")
        else:
            print(f"  {claim_id}: status={claim['status']}  (not settled)")
        processed.append(claim)

    # Step 3 – Load
    upsert_claims(conn, processed)

    # Step 4 – Preview analytics
    print_analytics(conn)

    conn.close()
    print("✓ Processing complete. Launch the dashboard:\n  streamlit run dashboard/app.py\n")


if __name__ == "__main__":
    main()
