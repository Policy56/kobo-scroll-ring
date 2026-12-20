#!/usr/bin/env python3
"""
Replay events_*.txt through the Python SwipeTracker (tools/swipe_tracker.py)
used by the Kobo simulator. run_tests.sh replays the same files through the
C++ tracker, so both must agree with the expected directions.

    python3 test_swipe.py events_recorded.txt [...]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from swipe_tracker import SwipeTracker  # noqa: E402


def run(path, auto_threshold=50):
    t = SwipeTracker()
    t.auto_threshold = auto_threshold  # 5% of the J06's 0..1000 range
    label, ok, bad = None, 0, 0
    with open(path) as f:
        for line in f:
            if line.startswith("#"):
                label = line[1:].strip()
                continue
            ty, co, va = map(int, line.split())
            d = t.feed(ty, co, va)
            if d:
                good = d == label
                print("  %-5s -> %-5s dx=%-5d dy=%-5d %s"
                      % (label, d, t.last_dx, t.last_dy, "ok" if good else "ERROR"))
                ok, bad = ok + good, bad + (not good)
    print("  => %d ok, %d error(s)" % (ok, bad))
    return bad == 0 and ok > 0


if __name__ == "__main__":
    results = []
    for p in sys.argv[1:]:
        print("== %s (Python)" % os.path.basename(p))
        results.append(run(p))
    sys.exit(0 if results and all(results) else 1)
