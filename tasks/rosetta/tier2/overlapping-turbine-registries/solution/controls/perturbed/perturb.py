#!/usr/bin/env python3
"""Perturbed control: take the reference estimates and move only the `total`
estimate just past its hidden error limit, leaving its interval covering the
population value. Must fail exactly the total estimate check."""
import sys, csv
BUMP = 1.018   # push total estimate ~1.8% above the reference (clears the limit)
def main():
    src, out = sys.argv[1], sys.argv[2]
    rows = list(csv.reader(open(src, newline="")))
    hdr, data = rows[0], rows[1:]
    new = [hdr]
    for r in data:
        q = r[0]
        if q == "total":
            est = float(r[1])
            e2 = est * BUMP
            lo = min(est * 0.997, e2); hi = max(est * 1.023, e2)
            new.append([q, f"{e2:.3f}", f"{lo:.3f}", f"{hi:.3f}"])
        else:
            new.append(r)
    with open(out, "w", newline="") as f:
        csv.writer(f).writerows(new)
if __name__ == "__main__":
    main()
