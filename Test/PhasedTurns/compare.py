"""Compare fresh headerless C2C_TURN_TIMINGS logs. Times exclude player input."""
import csv
import math
import statistics
import sys


def read(path, mode):
    rows = {}
    with open(path, newline="") as stream:
        for n, row in enumerate(csv.reader(stream, delimiter="\t"), 1):
            turn, enabled, duration, deals, routes = row
            if int(enabled) != mode or int(turn) in rows:
                raise ValueError("Wrong mode or duplicate turn at %s line %d" % (path, n))
            rows[int(turn)] = (float(duration), int(deals), int(routes))
    return rows


def stats(values):
    ordered = sorted(values)
    return statistics.median(ordered), ordered[math.ceil(0.95 * len(ordered)) - 1]


def main(before, after, warmup=1):
    a, b = read(before, 0), read(after, 1)
    turns = sorted(set(a) & set(b))[warmup:]
    if not turns:
        raise ValueError("No common turns after warmup")
    print("Matched %d rounds, %d to %d. Dropped first %d common rounds." %
          (len(turns), turns[0], turns[-1], warmup))
    for index, name in enumerate(("milliseconds", "deal scans", "player route rebuilds")):
        old, new = (stats([data[t][index] for t in turns]) for data in (a, b))
        print("%s OFF median %.3f P95 %.3f | ON median %.3f P95 %.3f" %
              (name, old[0], old[1], new[0], new[1]))


if __name__ == "__main__":
    main(*sys.argv[1:3])
