"""Rule-based detection (the baseline the ML layer will later be compared against).

Rule 1: high-volume record access.
    A user who opens many DIFFERENT patient records in a short window looks
    like mass access (the pattern in the HSE attack: valid credentials used
    to read far more than a normal job needs).

Design decisions:
- It reads access_logs, so detection is built on the same evidence an auditor
  would see, not on separate counters that could drift from it.
- Distinct patients, not raw views: refreshing one record is normal use,
  opening many different records quickly is not.
- Only successful views count. Denied attempts are a different signal.
- One open alert per user per window, so a single burst does not flood the page.
- Thresholds are plain constants at the top, so they are easy to explain and
  tune. They are the same for every role (a known limitation).
"""
from datetime import datetime, timedelta, timezone

RULE_HIGH_VOLUME = "high_volume_access"
HIGH_VOLUME_THRESHOLD = 8   # distinct patient records ...
WINDOW_MINUTES = 5          # ... within this many minutes


def _iso(moment):
    # Same format as utc_now(), so timestamps compare correctly as text.
    return moment.isoformat(timespec="seconds")


def count_recent_distinct_views(db, user_id, now):
    since = _iso(now - timedelta(minutes=WINDOW_MINUTES))
    return db.execute(
        "SELECT COUNT(DISTINCT patient_id) FROM access_logs"
        " WHERE user_id = ? AND action = 'view' AND success = 1"
        " AND patient_id IS NOT NULL AND timestamp >= ?",
        (user_id, since),
    ).fetchone()[0]


def check_high_volume_access(db, user_id, now=None):
    """Raise an alert if the rule fires. Returns the new alert id, or None."""
    now = now or datetime.now(timezone.utc)
    count = count_recent_distinct_views(db, user_id, now)
    if count < HIGH_VOLUME_THRESHOLD:
        return None

    since = _iso(now - timedelta(minutes=WINDOW_MINUTES))
    already_open = db.execute(
        "SELECT id FROM alerts WHERE user_id = ? AND rule = ?"
        " AND status = 'open' AND created_at >= ?",
        (user_id, RULE_HIGH_VOLUME, since),
    ).fetchone()
    if already_open is not None:
        return None

    detail = (
        f"{count} distinct patient records viewed within {WINDOW_MINUTES} minutes "
        f"(threshold {HIGH_VOLUME_THRESHOLD})"
    )
    cursor = db.execute(
        "INSERT INTO alerts (created_at, user_id, rule, detail, status)"
        " VALUES (?, ?, ?, ?, 'open')",
        (_iso(now), user_id, RULE_HIGH_VOLUME, detail),
    )
    db.commit()
    return cursor.lastrowid