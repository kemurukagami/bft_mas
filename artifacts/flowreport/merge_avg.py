"""Merge one-batch CSV files into one, in a fixed order (throwaway). Usage: python merge_avg.py OUT.csv 'GLOB' KEY,KEY..."""
import csv
import glob
import sys

out, pattern, keys = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
rows, header = [], None
for path in sorted(glob.glob(pattern)):
    with open(path) as fh:
        reader = csv.DictReader(fh)
        if header is None:
            header = reader.fieldnames
        assert reader.fieldnames == header, path
        rows += [r for r in reader if r.get(keys[0]) and r[keys[0]] != keys[0]]


def key(r):
    return tuple(int(r[k]) if r[k].lstrip("-").isdigit() else r[k] for k in keys)


rows.sort(key=key)
with open(out, "w", newline="") as fh:
    w = csv.DictWriter(fh, header)
    w.writeheader()
    w.writerows(rows)
print(out, len(rows), "rows")
