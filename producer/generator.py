"""
producer/generator.py
---------------------
Simulates insurance claim lifecycle events and sends them to the
Flask backend via HTTP POST.

Each claim progresses through a realistic sequence:
  CLAIM_CREATED → CLAIM_REVIEW → CLAIM_APPROVED/REJECTED → CLAIM_SETTLED

Run:
  python producer/generator.py
  python producer/generator.py --claims 20 --delay 0.2
"""

import argparse
import random
import time
from datetime import datetime, timedelta

import requests

# ── config ────────────────────────────────────────────────────────────────────
API_URL       = "http://localhost:5000/event"
DEFAULT_CLAIMS = 15       # number of claims to simulate
DEFAULT_DELAY  = 0.3      # seconds between HTTP requests

# Probability that an approved claim eventually gets settled
SETTLE_PROB = 0.75

# ── helpers ───────────────────────────────────────────────────────────────────

def make_claim_id(index: int) -> str:
    return f"CLM-{index:04d}"


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def send_event(claim_id: str, event_type: str, timestamp: datetime, delay: float):
    """POST a single event to the backend API."""
    payload = {
        "claim_id":   claim_id,
        "event_type": event_type,
        "timestamp":  iso(timestamp),
    }
    try:
        resp = requests.post(API_URL, json=payload, timeout=5)
        status = resp.status_code
        print(f"  → {event_type:<18}  claim={claim_id}  ts={iso(timestamp)}  HTTP {status}")
    except requests.exceptions.ConnectionError:
        print(f"  ✗ Could not connect to {API_URL}. Is the backend running?")
    time.sleep(delay)


def simulate_claim(index: int, base_time: datetime, delay: float):
    """
    Simulate a full or partial lifecycle for one claim.

    Timeline (minutes added per stage):
      +0   CLAIM_CREATED
      +10  CLAIM_REVIEW
      +30  CLAIM_APPROVED  (70 %)  or  CLAIM_REJECTED  (30 %)
      +60  CLAIM_SETTLED   (only if approved, probability = SETTLE_PROB)
    """
    claim_id = make_claim_id(index)
    t = base_time

    # Stage 1: created
    send_event(claim_id, "CLAIM_CREATED", t, delay)
    t += timedelta(minutes=random.randint(5, 15))

    # Stage 2: review
    send_event(claim_id, "CLAIM_REVIEW", t, delay)
    t += timedelta(minutes=random.randint(20, 45))

    # Stage 3: decision
    approved = random.random() < 0.70
    decision = "CLAIM_APPROVED" if approved else "CLAIM_REJECTED"
    send_event(claim_id, decision, t, delay)

    # Stage 4: settlement (only for approved claims)
    if approved and random.random() < SETTLE_PROB:
        t += timedelta(minutes=random.randint(30, 90))
        send_event(claim_id, "CLAIM_SETTLED", t, delay)


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Claims lifecycle event generator")
    parser.add_argument("--claims", type=int, default=DEFAULT_CLAIMS,
                        help="Number of claims to simulate (default: 15)")
    parser.add_argument("--delay",  type=float, default=DEFAULT_DELAY,
                        help="Delay in seconds between requests (default: 0.3)")
    args = parser.parse_args()

    print(f"\n{'='*60}")
    print(f"  Claims Event Producer")
    print(f"  Simulating {args.claims} claims → {API_URL}")
    print(f"{'='*60}\n")

    # Spread claim start times over the past 7 days for realistic data
    now = datetime.utcnow()
    for i in range(1, args.claims + 1):
        # Random start time within the last 7 days
        start_offset = timedelta(
            days=random.randint(0, 6),
            hours=random.randint(0, 23),
            minutes=random.randint(0, 59),
        )
        base_time = now - start_offset
        print(f"[Claim {i}/{args.claims}] {make_claim_id(i)}")
        simulate_claim(i, base_time, args.delay)
        print()

    print("✓ All events sent. Run the processor next:\n  python processor/process.py\n")


if __name__ == "__main__":
    main()
