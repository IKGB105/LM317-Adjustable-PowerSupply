#!/usr/bin/env python3
"""
Parse LTspice's binary .raw file directly (no external dependencies) and
export the steady-state V(n002) for every .step sweep point to CSV.

LTspice .raw format for a real (non-complex) stepped transient:
  - Header: UTF-16LE text, up to and including the "Binary:" marker.
  - Body: one record per time point. First value (time) is an 8-byte
    double; every other trace is a 4-byte float. Records for different
    .step runs are concatenated; a step boundary is detected wherever
    time decreases (each step restarts its own transient from t=0).

Run from the simulation/ directory: python3 parse_raw.py
"""
import struct
import csv
import re
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RAW_PATH = os.path.join(HERE, "LM317_12_9.raw")
CSV_PATH = os.path.join(HERE, "vout_sweep_export.csv")

# w values from the .step sweep, in order (from LM317_12_9.log)
W_VALUES = [0.01, 0.06, 0.11, 0.16, 0.21, 0.26, 0.31, 0.36, 0.41, 0.46,
            0.51, 0.56, 0.61, 0.66, 0.71, 0.76, 0.81, 0.86, 0.91, 0.96, 0.999]
RPOT = 1500.0
VOUT_VAR = "V(n002)"


def parse_raw(path):
    data = open(path, "rb").read()
    marker = "Binary:".encode("utf-16-le")
    idx = data.find(marker)
    header_text = data[:idx + len(marker)].decode("utf-16-le")
    header_end = idx + len(marker) + 2  # skip trailing CRLF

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

    # Split into steps: a step boundary is where time decreases.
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
    steps, vout_idx = parse_raw(RAW_PATH)
    assert len(steps) == len(W_VALUES), (len(steps), len(W_VALUES))

    rows = []
    for step, w in zip(steps, W_VALUES):
        vout_final = step[-1][vout_idx]  # var_lines[0] is "time", matching tuple index 0
        rows.append((w, round(RPOT * w, 2), round(RPOT * (1 - w), 2), round(vout_final, 6)))

    with open(CSV_PATH, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["w", "R2_ohm", "R3_ohm", "Vout_final_V"])
        wr.writerows(rows)

    print(f"{'w':>6} {'R2':>8} {'R3':>8} {'Vout':>10}")
    for w, r2, r3, vout in rows:
        print(f"{w:>6.3f} {r2:>8.1f} {r3:>8.1f} {vout:>10.4f}")
    print(f"\nWrote {len(rows)} rows to {CSV_PATH}")


if __name__ == "__main__":
    main()
