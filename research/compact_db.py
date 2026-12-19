#!/usr/bin/env python3
"""100% offline SQLite compaction for duplicate parked telemetry rows.

For every run of consecutive identical `raw` frames in `telemetry`, keeps:
  * the first frame of the run (exact start of parked period / end of prior change)
  * the last frame of the run (exact end before next change)
  * at most one checkpoint frame per `checkpoint_sec` (default 3600 = 1 hour)
Every frame where `raw` changed is ALWAYS preserved.

Usage:
    python3 research/compact_db.py                   # dry-run (safe preview)
    python3 research/compact_db.py --apply           # delete duplicates + VACUUM
    python3 research/compact_db.py path/to.db --apply
"""
import argparse, os, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = (
    os.path.join(os.environ["CARLINKO_DATA"], "carlinko.db")
    if os.environ.get("CARLINKO_DATA")
    else os.path.join(HERE, "..", "data", "carlinko.db")
)


def plan_deletes(rows, checkpoint_sec=3600):
    """Given [(ts, raw), ...] ordered by ts ASC, return list of ts values safe to delete."""
    to_delete = []
    n = len(rows)
    i = 0
    while i < n:
        j = i
        raw = rows[i][1]
        if raw is None:
            i += 1
            continue
        while j + 1 < n and rows[j + 1][1] == raw:
            j += 1
        if j - i >= 2:
            last_kept_ts = rows[i][0]
            for k in range(i + 1, j):
                ts_k = rows[k][0]
                if ts_k - last_kept_ts >= checkpoint_sec:
                    last_kept_ts = ts_k
                else:
                    to_delete.append(ts_k)
        i = j + 1
    return to_delete


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("db", nargs="?", default=DEFAULT_DB)
    ap.add_argument("--apply", action="store_true", help="delete duplicates and VACUUM")
    ap.add_argument("--checkpoint", type=int, default=3600, help="seconds between parked checkpoints")
    args = ap.parse_args()

    if not os.path.exists(args.db):
        print(f"DB not found: {args.db}")
        return 1
    size_before = os.path.getsize(args.db)
    conn = sqlite3.connect(args.db, timeout=15)
    rows = conn.execute("SELECT ts, raw FROM telemetry ORDER BY ts ASC").fetchall()
    dels = plan_deletes(rows, args.checkpoint)
    print(f"DB: {args.db} ({size_before / 1024:.1f} KB)")
    print(f"Rows: {len(rows)} total, {len(dels)} duplicate parked rows removable, {len(rows) - len(dels)} kept")
    if not args.apply:
        print("Dry-run only. Re-run with --apply (stop logger.py first) to compact.")
        conn.close()
        return 0
    if dels:
        conn.executemany("DELETE FROM telemetry WHERE ts = ?", [(t,) for t in dels])
        conn.commit()
    conn.execute("VACUUM")
    conn.close()
    size_after = os.path.getsize(args.db)
    print(f"Compacted: {size_before / 1024:.1f} KB -> {size_after / 1024:.1f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
