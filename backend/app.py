"""
backend/app.py
--------------
Flask REST API that receives claim lifecycle events from the producer,
persists them to SQLite, and initialises the database schema on startup.

Endpoints:
  POST /event   – accept a single claim event (JSON body)
  GET  /health  – simple liveness check
"""

import json
import os
import sqlite3
from datetime import datetime

from flask import Flask, jsonify, request

# ── paths ────────────────────────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
DB_PATH    = os.path.join(BASE_DIR, "..", "database", "claims.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "..", "database", "schema.sql")

app = Flask(__name__)


# ── database helpers ─────────────────────────────────────────────────────────

def get_db():
    """Return a SQLite connection with row_factory set for dict-like access."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Read schema.sql and create tables if they do not already exist."""
    with open(SCHEMA_PATH, "r") as f:
        schema = f.read()
    with get_db() as conn:
        conn.executescript(schema)
    print(f"[init_db] Database ready at: {os.path.abspath(DB_PATH)}")


# ── routes ───────────────────────────────────────────────────────────────────

@app.route("/health", methods=["GET"])
def health():
    """Simple liveness probe – useful to verify the server is running."""
    return jsonify({"status": "ok", "time": datetime.utcnow().isoformat()})


@app.route("/event", methods=["POST"])
def receive_event():
    """
    Accept a claim lifecycle event.

    Expected JSON body:
    {
        "claim_id":   "CLM-0001",
        "event_type": "CLAIM_CREATED",
        "timestamp":  "2024-01-15T10:30:00"
    }
    """
    data = request.get_json(silent=True)

    # ── validation ───────────────────────────────────────────────────────────
    if not data:
        return jsonify({"error": "Request body must be valid JSON"}), 400

    required_fields = ("claim_id", "event_type", "timestamp")
    missing = [f for f in required_fields if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {missing}"}), 400

    valid_event_types = {
        "CLAIM_CREATED",
        "CLAIM_REVIEW",
        "CLAIM_APPROVED",
        "CLAIM_REJECTED",
        "CLAIM_SETTLED",
    }
    if data["event_type"] not in valid_event_types:
        return jsonify({"error": f"Unknown event_type: {data['event_type']}"}), 400

    # ── persist ──────────────────────────────────────────────────────────────
    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO events (claim_id, event_type, timestamp) VALUES (?, ?, ?)",
                (data["claim_id"], data["event_type"], data["timestamp"]),
            )
        print(f"[event] Stored: {data['event_type']} for {data['claim_id']}")
        return jsonify({"status": "stored", "event": data}), 201

    except Exception as exc:
        print(f"[event] DB error: {exc}")
        return jsonify({"error": str(exc)}), 500


# ── entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Ensure the database directory exists
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    init_db()
    print("[server] Starting Flask on http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
