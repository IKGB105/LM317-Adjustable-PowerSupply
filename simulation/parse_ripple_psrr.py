#!/usr/bin/env python3
"""
Parse LTspice's binary .raw file from the ripple/PSRR AC analysis
(LM317_ripple_psrr.asc: .ac dec 20 10 1meg, .step param w list 0.01 0.51 0.999)
and export |Vout/Vin| and PSRR (dB) vs. frequency for each w to CSV.

LTspice .raw format for AC ("complex") data: every variable, including
frequency, is stored as a pair of 8-byte doubles (real, imaginary) per
point. Records for different .step runs are concatenated; a step
boundary is detected wherever frequency decreases.

Run from the simulation/ directory: python3 parse_ripple_psrr.py
"""
import struct
import csv
import re
import os
import cmath

HERE = os.path.dirname(os.path.abspath(__file__))
RAW_PATH = os.path.join(HERE, "LM317_ripple_psrr.raw")
CSV_PATH = os.path.join(HERE, "ripple_psrr_export.csv")

W_VALUES = [0.01, 0.51, 0.999]
VIN_VAR = "V(n001)"
VOUT_VAR = "V(n002)"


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
    vin_idx = var_lines.index(VIN_VAR)
    vout_idx = var_lines.index(VOUT_VAR)

    record_size = n_vars * 16  # complex: 8-byte real + 8-byte imag per var
    body = data[header_end:]
    assert len(body) == n_points * record_size, (len(body), n_points * record_size)

    points = []
    off = 0
    for _ in range(n_points):
        vals = []
        for _v in range(n_vars):
            re_, im_ = struct.unpack_from("<dd", body, off)
            off += 16
            vals.append(complex(re_, im_))
        points.append(vals)

    # Split into steps: boundary where frequency (real part) decreases.
    steps, current = [], [points[0]]
    for p in points[1:]:
        if p[0].real < current[-1][0].real:
            steps.append(current)
            current = [p]
        else:
            current.append(p)
    steps.append(current)
    return steps, vin_idx, vout_idx


def main():
    steps, vin_idx, vout_idx = parse_raw(RAW_PATH)
    assert len(steps) == len(W_VALUES), (len(steps), len(W_VALUES))

    rows = []
    for step, w in zip(steps, W_VALUES):
        for p in step:
            f = p[0].real
            vin = p[vin_idx]
            vout = p[vout_idx]
            ratio = vout / vin
            mag_db = 20 * cmath.log10(abs(ratio)).real
            psrr_db = -mag_db  # rejection, positive = better
            rows.append((w, f, abs(ratio), mag_db, psrr_db))

    with open(CSV_PATH, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["w", "freq_Hz", "abs_Vout_Vin", "gain_dB", "PSRR_dB"])
        wr.writerows(rows)

    print(f"Wrote {len(rows)} rows to {CSV_PATH}")

    # Highlight PSRR at 120 Hz (full-wave mains ripple) for each w.
    print(f"\n{'w':>6} {'freq(Hz)':>10} {'PSRR(dB)':>10}")
    for w in W_VALUES:
        step_rows = [r for r in rows if r[0] == w]
        closest = min(step_rows, key=lambda r: abs(r[1] - 120))
        print(f"{closest[0]:>6.3f} {closest[1]:>10.2f} {closest[4]:>10.2f}")


if __name__ == "__main__":
    main()
