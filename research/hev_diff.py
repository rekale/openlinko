#!/usr/bin/env python3
"""100% offline telemetry byte-diff tool for HEV / Tiggo Cross CSH discovery.

Reads ONLY the local SQLite database (zero network calls) and shows every byte offset
that changed between captured snapshots — handy for confirming b[28] (HV SoC), b[53]
(fuel L/100km), b[62:64] (regen/motor kW), and unmapped bytes (b[22], b[25], b[31], b[72]).

Usage:
    CARLINKO_DATA=./data python3 research/hev_diff.py
    python3 research/hev_diff.py path/to/carlinko.db
"""
import os, sys, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = (
    os.path.join(os.environ["CARLINKO_DATA"], "carlinko.db")
    if os.environ.get("CARLINKO_DATA")
    else os.path.join(HERE, "..", "data", "carlinko.db")
)

KNOWN = {
    2: "doors", 3: "unlocked", 4: "trunk_open", 5: "hv_state",
    8: "windows", 9: "sunroof", 12: "volt12_hi", 13: "volt12_lo",
    14: "speed_hi", 15: "speed_lo", 18: "odo_b0", 19: "odo_b1", 20: "odo_b2",
    21: "fuel_pct", 23: "ac_on", 24: "ac_temp_c", 28: "hv_battery_pct",
    29: "range_hi", 30: "range_lo", 42: "defrost_front",
    44: "tpms_fl_p", 45: "tpms_fr_p", 46: "tpms_rl_p", 47: "tpms_rr_p",
    48: "tpms_fl_t", 49: "tpms_fr_t", 50: "tpms_rl_t", 51: "tpms_rr_t",
    53: "fuel_l_100", 54: "cons_hi", 55: "cons_lo",
    56: "charge_mode", 57: "charge_state", 58: "chg_rem_hi", 59: "chg_rem_lo",
    62: "power_hi", 63: "power_lo", 68: "wltc_hi", 69: "wltc_lo",
    70: "headline_rng_hi", 71: "headline_rng_lo",
    75: "tyre_st_fl", 76: "tyre_st_fr", 77: "tyre_st_rl", 78: "tyre_st_rr",
}


def main():
    db = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB
    if not os.path.exists(db):
        print(f"DB not found: {db}")
        return 1
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = conn.execute(
        "SELECT ts, dt, raw FROM telemetry WHERE online=1 AND raw IS NOT NULL ORDER BY ts ASC"
    ).fetchall()
    conn.close()
    print(f"Loaded {len(rows)} frame(s) from {db}")
    if len(rows) < 2:
        print("Need at least 2 snapshots to diff. Tap Reload in OpenLinko during normal car use.")
        if rows:
            b = bytes.fromhex(rows[0][2])
            nz = ", ".join(f"b[{i}]=0x{x:02x}({x})" for i, x in enumerate(b) if x != 0)
            print(f"Frame 1 ({rows[0][1]}, {len(b)}B) non-zero: {nz}")
        return 0

    prev_ts, prev_dt, prev_raw = rows[0]
    prev_b = bytes.fromhex(prev_raw)
    for idx, (ts, dt, raw) in enumerate(rows[1:], start=2):
        b = bytes.fromhex(raw)
        n = min(len(prev_b), len(b))
        diffs = []
        for i in range(n):
            if prev_b[i] != b[i]:
                tag = KNOWN.get(i, "UNKNOWN")
                diffs.append(f"  b[{i:2d}] ({tag:>15s}): {prev_b[i]:3d}(0x{prev_b[i]:02x}) -> {b[i]:3d}(0x{b[i]:02x})")
        if diffs:
            print(f"\n[{idx-1} -> {idx}] {prev_dt}  -->  {dt}")
            print("\n".join(diffs))
        prev_ts, prev_dt, prev_b = ts, dt, b
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
