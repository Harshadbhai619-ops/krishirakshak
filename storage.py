"""SQLite event log + snapshot management."""

import os
import sqlite3
import threading
from datetime import datetime, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT    NOT NULL,
    label       TEXT    NOT NULL,
    confidence  REAL    NOT NULL,
    image       TEXT,
    alarm_fired INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts DESC);
"""


class EventStore:
    def __init__(self, db_path="events.db", snapshot_dir="static/captures", max_snapshots=500):
        self.db_path = db_path
        self.snapshot_dir = snapshot_dir
        self.max_snapshots = max_snapshots
        self._lock = threading.Lock()
        os.makedirs(snapshot_dir, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def add_event(self, label, confidence, image_rel, alarm_fired):
        ts = datetime.now().isoformat(timespec="seconds")
        with self._lock, self._conn() as c:
            cur = c.execute(
                "INSERT INTO events (ts, label, confidence, image, alarm_fired) VALUES (?,?,?,?,?)",
                (ts, label, float(confidence), image_rel, int(alarm_fired)),
            )
            return {
                "id": cur.lastrowid,
                "ts": ts,
                "label": label,
                "confidence": round(float(confidence), 3),
                "image": image_rel,
                "alarm_fired": int(alarm_fired),
            }

    def recent(self, limit=30):
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def stats(self):
        since = (datetime.now() - timedelta(hours=24)).isoformat(timespec="seconds")
        today = datetime.now().strftime("%Y-%m-%d")
        with self._conn() as c:
            total = c.execute("SELECT COUNT(*) n FROM events").fetchone()["n"]
            today_n = c.execute(
                "SELECT COUNT(*) n FROM events WHERE ts LIKE ?", (today + "%",)
            ).fetchone()["n"]
            by_label = c.execute(
                "SELECT label, COUNT(*) n FROM events WHERE ts >= ? "
                "GROUP BY label ORDER BY n DESC", (since,)
            ).fetchall()
            last = c.execute("SELECT ts, label FROM events ORDER BY id DESC LIMIT 1").fetchone()
        return {
            "total": total,
            "today": today_n,
            "by_label_24h": [dict(r) for r in by_label],
            "last_event": dict(last) if last else None,
        }

    def clear(self):
        with self._lock, self._conn() as c:
            c.execute("DELETE FROM events")
        for f in os.listdir(self.snapshot_dir):
            if f.endswith(".jpg"):
                try:
                    os.remove(os.path.join(self.snapshot_dir, f))
                except OSError:
                    pass

    def prune_snapshots(self):
        files = sorted(
            (f for f in os.listdir(self.snapshot_dir) if f.endswith(".jpg")),
            key=lambda f: os.path.getmtime(os.path.join(self.snapshot_dir, f)),
        )
        for f in files[: max(0, len(files) - self.max_snapshots)]:
            try:
                os.remove(os.path.join(self.snapshot_dir, f))
            except OSError:
                pass
