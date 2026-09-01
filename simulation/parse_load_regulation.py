#!/usr/bin/env python3
"""
Parse LTspice's binary .raw file from the load-regulation transient sweep
(LM317_load_regulation.asc: .tran 20m, nested .step over w and Iload) and
export the steady-state V(n002) for every (w, Iload) combination to CSV.

Same binary layout as parse_raw.py (time: 8-byte double, other traces:
4-byte float per point; steps delimited by a time reset). Step metadata
(w, Iload) is read directly from the .log file's ".step w=... iload=..."
lines, in run order, rather than assumed from the .step directives --
this is robust to whichever nesting order LTspice actually iterates in.

Run from the simulation/ directory: python3 parse_load_regulation.py
"""
import struct
import csv
import re
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RAW_PATH = os.path.join(HERE, "LM317_load_regulation.raw")
LOG_PATH = os.path.join(HERE, "LM317_load_regulation.log")
CSV_PATH = os.path.join(HERE, "load_regulation_export.csv")

VOUT_VAR = "V(n002)"


def parse_step_metadata(path):
    text = open(path, "r", encoding="utf-8", errors="replace").read()
    steps = []
    for m in re.finditer(r"^\.step w=([\d.]+) iload=([\d.]+)", text, re.MULTILINE):
        steps.append((float(m.group(1)), float(m.group(2))))
    return steps


def parse_raw(path):
    data = open(path, "rb").read()
    marker = "Binary:".encode("utf-16-le")
    idx = data.find(marker)
    header_text = data[:idx + len(marker)].decode("utf-16-le")
    header_end = idx + len(marker) + 2

    n_vars = int(re.search(r"No\. Variables:\s*(\d+)", header_text).group(1))
    n_points = int(re.search(r"No\. Points:\s*(\d+)", header_text).group(1))
    var_lines = re.findall(r"^\t\d+\t(\S+)\t", header_text, re.MULTILINE)
    assert len(var_lines) == n_vars, (len(var_lines), n_vars)
    vout_idx = var_lines.index(VOUT_VAR)

    record_size = 8 + (n_vars - 1) * 4
    body = data[header_end:]
    assert len(body) == n_points * record_size, (len(body), n_points * record_size)

    points = []
    off = 0
    for _ in range(n_points):
        t = struct.unpack_from("<d", body, off)[0]
        off += 8
        vals = struct.unpack_from(f"<{n_vars - 1}f", body, off)
        off += (n_vars - 1) * 4
        points.append((t,) + vals)

    steps, current = [], [points[0]]
    for p in points[1:]:
        if p[0] < current[-1][0]:
            steps.append(current)
            current = [p]
        else:
            current.append(p)
    steps.append(current)
    return steps, vout_idx


def main():
    meta = parse_step_metadata(LOG_PATH)
    steps, vout_idx = parse_raw(RAW_PATH)
    assert len(steps) == len(meta), (len(steps), len(meta))

    rows = []
    for step, (w, iload) in zip(steps, meta):
        vout_final = step[-1][vout_idx]
        rows.append((w, iload, round(vout_final, 6)))

    with open(CSV_PATH, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["w", "Iload_A", "Vout_final_V"])
        wr.writerows(rows)

    print(f"Wrote {len(rows)} rows to {CSV_PATH}")

    ws = sorted(set(r[0] for r in rows))
    for w in ws:
        wr = [r for r in rows if r[0] == w]
        wr.sort(key=lambda r: r[1])
        v0 = wr[0][2]
        print(f"\nw={w}  (Vout @ Iload=0: {v0:.4f} V)")
        print(f"{'Iload(A)':>10} {'Vout(V)':>10} {'droop(mV)':>12} {'droop(%)':>10}")
        for _, iload, vout in wr:
            droop_mv = (v0 - vout) * 1000
            droop_pct = (v0 - vout) / v0 * 100
            print(f"{iload:>10.2f} {vout:>10.4f} {droop_mv:>12.2f} {droop_pct:>10.3f}")


if __name__ == "__main__":
    main()
