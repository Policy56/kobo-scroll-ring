#!/usr/bin/env python3
"""
Python port of the plugin's SwipeTracker (src/btpt.cc), with no Windows
dependency so that it can be tested anywhere (see test/run_tests.sh).

kobo_simulator.py uses it, so the simulator turns pages exactly like the
Kobo will. Keep it in step with SwipeTracker::feed() in src/btpt.cc: the
tests replay the same event streams through both.
"""

EV_SYN, EV_KEY, EV_REL, EV_ABS = 0, 1, 2, 3
SYN_REPORT = 0
ABS_X, ABS_Y = 0x00, 0x01
REL_X, REL_Y = 0x00, 0x01
ABS_MT_POSITION_X, ABS_MT_POSITION_Y = 0x35, 0x36
BTN_LEFT, BTN_TOOL_PEN, BTN_TOOL_FINGER, BTN_TOUCH = 0x110, 0x140, 0x145, 0x14a

# Keys that mean "a finger/pen is touching" (contactBit() in btpt.cc)
CONTACT_BITS = {BTN_TOUCH: 1, BTN_TOOL_PEN: 2, BTN_TOOL_FINGER: 4, BTN_LEFT: 8}
DIRECTIONS = ("LEFT", "RIGHT", "UP", "DOWN", "TAP")


class SwipeTracker:
    """Feed Linux input events one by one; feed() returns "LEFT", "RIGHT",
    "UP", "DOWN" or "TAP" at the end of a contact, else None."""

    def __init__(self):
        self.threshold = 0          # SWIPE_THRESHOLD from the config (0 = auto)
        self.auto_threshold = 10    # 5% of the device's X/Y range
        self.contacts = 0
        self.start_pending = self.end_pending = False
        self.have_abs_x = self.have_abs_y = False
        self.cur_x = self.cur_y = 0
        self.held_x = self.held_y = 0
        self.start_x = self.start_y = 0
        self.rel_x = self.rel_y = 0
        self.last_dx = self.last_dy = 0

    def feed(self, etype, code, value):
        if etype == EV_KEY:
            bit = CONTACT_BITS.get(code, 0)
            if not bit or value == 2:
                return None
            before = self.contacts
            if value:
                self.contacts |= bit
            else:
                self.contacts &= ~bit
            if not before and self.contacts:
                self.start_pending = True
                self.end_pending = False
                self.rel_x = self.rel_y = 0
            elif before and not self.contacts:
                self.end_pending = True
        elif etype == EV_ABS:
            if code == ABS_X:
                self.cur_x, self.have_abs_x = value, True
            elif code == ABS_Y:
                self.cur_y, self.have_abs_y = value, True
            elif code == ABS_MT_POSITION_X and not self.have_abs_x:
                self.cur_x = value
            elif code == ABS_MT_POSITION_Y and not self.have_abs_y:
                self.cur_y = value
        elif etype == EV_REL:
            # Only motion while the contact is held
            if self.contacts or self.start_pending:
                if code == REL_X:
                    self.rel_x += value
                elif code == REL_Y:
                    self.rel_y += value
        elif etype == EV_SYN and code == SYN_REPORT:
            started_now = False
            if self.start_pending:
                self.start_x, self.start_y = self.cur_x, self.cur_y
                self.start_pending = False
                started_now = True
            if self.end_pending:
                self.end_pending = False
                # End = last position while still held: the release frame
                # is ignored (the J06 jumps to Y=0 when OK is released).
                end_x = self.start_x if started_now else self.held_x
                end_y = self.start_y if started_now else self.held_y
                self.held_x, self.held_y = self.cur_x, self.cur_y
                self.last_dx = end_x - self.start_x + self.rel_x
                self.last_dy = end_y - self.start_y + self.rel_y
                t = self.threshold if self.threshold > 0 else self.auto_threshold
                ax, ay = abs(self.last_dx), abs(self.last_dy)
                if ax < t and ay < t:
                    return "TAP"
                if ax >= ay:
                    return "LEFT" if self.last_dx < 0 else "RIGHT"
                return "UP" if self.last_dy < 0 else "DOWN"
            self.held_x, self.held_y = self.cur_x, self.cur_y
        return None
