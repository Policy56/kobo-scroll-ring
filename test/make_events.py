#!/usr/bin/env python3
"""
Turn captured HID reports (test/fixtures/*.json) into the Linux input events
the Kobo's kernel produces for them (hid-input order, with the kernel's
filtering: an EV_KEY or EV_ABS value is only sent when it changes), followed
by SYN_REPORT. Each gesture starts with a "# EXPECTED" line.

Three files are written, replaying the gestures in different orders so the
tracker's state carried from one gesture to the next is exercised too:
events_recorded.txt, events_interleaved.txt and events_random.txt.

    python3 make_events.py [fixture.json ...]
"""
import glob
import json
import os
import random
import sys

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
BTN_TOOL_PEN, BTN_TOUCH, ABS_X, ABS_Y = 0x140, 0x14a, 0x00, 0x01
HERE = os.path.dirname(os.path.abspath(__file__))


def load(paths):
    gestures = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for g in json.load(f)["gestures"]:
                reports = [bytes(int(h, 16) for h in r.split()) for r in g["reports"]]
                gestures.append((g["expect"], reports))
    return gestures


def linux(seq):
    """Digitizer report ID 1: [id, flags, X lo, X hi, Y lo, Y hi]."""
    keys, absv, lines = {}, {}, []
    for label, reports in seq:
        lines.append("# %s" % label)
        for b in reports:
            in_range, tip = b[1] & 2, b[1] & 1
            x = b[2] | b[3] << 8
            y = b[4] | b[5] << 8
            for code, v in ((BTN_TOOL_PEN, 1 if in_range else 0), (BTN_TOUCH, 1 if tip else 0)):
                if keys.get(code, 0) != v:
                    keys[code] = v
                    lines.append("%d %d %d" % (EV_KEY, code, v))
            for code, v in ((ABS_X, x), (ABS_Y, y)):
                if absv.get(code) != v:
                    absv[code] = v
                    lines.append("%d %d %d" % (EV_ABS, code, v))
            lines.append("%d 0 0" % EV_SYN)
    return lines


def main():
    paths = sys.argv[1:] or sorted(glob.glob(os.path.join(HERE, "fixtures", "*.json")))
    gestures = load(paths)

    by_label = {}
    for g in gestures:
        by_label.setdefault(g[0], []).append(g)
    interleaved = []
    for i in range(max(len(v) for v in by_label.values())):
        for v in by_label.values():
            if i < len(v):
                interleaved.append(v[i])
    rnd = random.Random(1)
    orders = {
        "recorded": gestures,
        "interleaved": interleaved,
        "random": rnd.sample(gestures, len(gestures)) + rnd.sample(gestures, len(gestures)),
    }
    for name, seq in orders.items():
        out = os.path.join(HERE, "events_%s.txt" % name)
        with open(out, "w", newline="\n") as f:
            f.write("\n".join(linux(seq)) + "\n")
        print("%-12s %d gestures" % (name, len(seq)))


if __name__ == "__main__":
    main()
