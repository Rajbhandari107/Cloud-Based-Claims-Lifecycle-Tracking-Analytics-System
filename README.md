# 🛡️ Cloud-Based Claims Lifecycle Tracking & Analytics System

A lightweight, event-driven system to simulate, store, process, and visualise
insurance claim lifecycle data — all running locally with Python.

---

## Architecture

```
┌─────────────────┐     HTTP POST      ┌──────────────────┐
│  producer/      │ ─────────────────► │  backend/        │
│  generator.py   │   /event (JSON)    │  app.py (Flask)  │
└─────────────────┘                    └────────┬─────────┘
                                                │ writes
                                                ▼
                                       ┌──────────────────┐
                                       │  database/       │
                                       │  claims.db       │
                                       │  (SQLite)        │
                                       └────────┬─────────┘
                                                │ reads / writes
                                   ┌────────────┴────────────┐
                                   │                         │
                           ┌───────▼──────┐       ┌──────────▼──────┐
                           │  processor/  │       │  dashboard/     │
                           │  process.py  │       │  app.py         │
                           │  (ETL)       │       │  (Streamlit)    │
                           └──────────────┘       └─────────────────┘
```

### Components

| Component | File | Responsibility |
|-----------|------|----------------|
| **Producer** | `producer/generator.py` | Simulates claim events, sends to API |
| **Backend** | `backend/app.py` | Flask API, receives & stores events |
| **Database** | `database/claims.db` | SQLite, two tables: events + claims |
| **Processor** | `processor/process.py` | ETL: aggregates events → claims table |
| **Dashboard** | `dashboard/app.py` | Streamlit UI with KPIs and charts |

### Event Flow

Each claim goes through these lifecycle events (in order):

```
CLAIM_CREATED → CLAIM_REVIEW → CLAIM_APPROVED  → CLAIM_SETTLED
                                    └─ or ─►  CLAIM_REJECTED
```

---

## Setup

### 1. Clone / unzip the project

```bash
cd claims-analytics-system
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

## Running the System

Open **4 terminal windows** (or tabs) and run each step in order.

### Terminal 1 — Start the Backend API

```bash
python backend/app.py
```

The Flask server starts on `http://localhost:5000`.
It automatically creates `database/claims.db` and initialises the schema.

Verify it is up:
```bash
curl http://localhost:5000/health
```

---

### Terminal 2 — Generate Sample Events

```bash
python producer/generator.py
```

Defaults: 15 claims, 0.3s delay between requests.

Options:
```bash
python producer/generator.py --claims 30 --delay 0.1
```

---

### Terminal 3 — Run the ETL Processor

```bash
python processor/process.py
```

This reads raw events, aggregates them per claim, and populates the `claims` table.
Re-run it at any time to refresh processed data.

---

### Terminal 4 — Launch the Dashboard

```bash
streamlit run dashboard/app.py
```

Open your browser at `http://localhost:8501`.

---

## 5-Minute Demo Script

```
1. pip install -r requirements.txt
2. python backend/app.py           # keep running
3. python producer/generator.py    # generates data
4. python processor/process.py     # processes ETL
5. streamlit run dashboard/app.py  # open browser
```

That's it — the dashboard shows live claim analytics.

---

## Database Schema

```sql
-- Raw event log
CREATE TABLE events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id    TEXT NOT NULL,
    event_type  TEXT NOT NULL,
    timestamp   TEXT NOT NULL
);

-- Processed claim view
CREATE TABLE claims (
    claim_id        TEXT PRIMARY KEY,
    status          TEXT NOT NULL,
    created_time    TEXT,
    settled_time    TEXT
);
```

---

## Analytics Computed

| Metric | Description |
|--------|-------------|
| **Total Claims** | COUNT(*) from claims table |
| **Pending Claims** | Claims with status = PENDING |
| **Avg Settlement Time** | Mean of (settled_time − created_time) in hours |
| **Approval Ratio** | (APPROVED + SETTLED) / (APPROVED + REJECTED + SETTLED) × 100 |

---

## Project Structure

```
claims-analytics-system/
│
├── producer/
│   └── generator.py       # Simulates & sends claim events
│
├── backend/
│   └── app.py             # Flask API — receives and stores events
│
├── processor/
│   └── process.py         # ETL — aggregates events into claims
│
├── database/
│   └── schema.sql         # SQL schema definition
│   └── claims.db          # Created at runtime (not committed)
│
├── dashboard/
│   └── app.py             # Streamlit analytics dashboard
│
├── requirements.txt
└── README.md
```

---

## Tech Stack

- **Python 3.10+**
- **Flask** — REST API backend
- **SQLite** — embedded database (no setup required)
- **Streamlit** — interactive dashboard
- **Requests** — HTTP client for the producer
- **Pandas** — data manipulation in the dashboard
