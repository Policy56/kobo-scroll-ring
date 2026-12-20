#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ring_sniffer.py - Identifie une bague / télécommande Bluetooth sous Windows et
génère son fichier de configuration pour kobo-scroll-ring
(https://github.com/Policy56/kobo-scroll-ring), version de kobo-btpt qui
reconnaît aussi le sens des glissements.

Aucune dépendance : Python 3.8+ sous Windows, bibliothèque standard uniquement.

    python ring_sniffer.py list      liste les périphériques HID Bluetooth connectés
    python ring_sniffer.py monitor   affiche en direct ce que la bague envoie,
                                     traduit en codes Linux (comme evtest)
    python ring_sniffer.py learn     assistant : enregistre vos gestes "page suivante"
                                     et "page précédente" puis écrit le fichier .btpt
    python ring_sniffer.py analyse --capture sortie/capture_XXXX.json
                                     réanalyse une capture sans la bague

Seuls les périphériques Bluetooth sont écoutés (sauf option --all) : les frappes
du clavier du PC ne sont ni affichées ni enregistrées.
"""

import argparse
import ctypes
import ctypes.wintypes as wt
import datetime
import json
import os
import re
import sys
import time
from collections import Counter

if sys.platform != "win32":
    sys.exit("Ce script fonctionne uniquement sous Windows.")

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32")
hid = ctypes.WinDLL("hid")
cfgmgr32 = ctypes.WinDLL("cfgmgr32")

# --------------------------------------------------------------------------
# Codes Linux (linux/input-event-codes.h)
# --------------------------------------------------------------------------
EV_SYN, EV_KEY, EV_REL, EV_ABS, EV_MSC = 0, 1, 2, 3, 4
EV_NAMES = {0: "EV_SYN", 1: "EV_KEY", 2: "EV_REL", 3: "EV_ABS", 4: "EV_MSC"}

KEY = {
    "KEY_ESC": 1, "KEY_1": 2, "KEY_2": 3, "KEY_3": 4, "KEY_4": 5, "KEY_5": 6,
    "KEY_6": 7, "KEY_7": 8, "KEY_8": 9, "KEY_9": 10, "KEY_0": 11,
    "KEY_MINUS": 12, "KEY_EQUAL": 13, "KEY_BACKSPACE": 14, "KEY_TAB": 15,
    "KEY_Q": 16, "KEY_W": 17, "KEY_E": 18, "KEY_R": 19, "KEY_T": 20,
    "KEY_Y": 21, "KEY_U": 22, "KEY_I": 23, "KEY_O": 24, "KEY_P": 25,
    "KEY_LEFTBRACE": 26, "KEY_RIGHTBRACE": 27, "KEY_ENTER": 28,
    "KEY_LEFTCTRL": 29, "KEY_A": 30, "KEY_S": 31, "KEY_D": 32, "KEY_F": 33,
    "KEY_G": 34, "KEY_H": 35, "KEY_J": 36, "KEY_K": 37, "KEY_L": 38,
    "KEY_SEMICOLON": 39, "KEY_APOSTROPHE": 40, "KEY_GRAVE": 41,
    "KEY_LEFTSHIFT": 42, "KEY_BACKSLASH": 43, "KEY_Z": 44, "KEY_X": 45,
    "KEY_C": 46, "KEY_V": 47, "KEY_B": 48, "KEY_N": 49, "KEY_M": 50,
    "KEY_COMMA": 51, "KEY_DOT": 52, "KEY_SLASH": 53, "KEY_RIGHTSHIFT": 54,
    "KEY_KPASTERISK": 55, "KEY_LEFTALT": 56, "KEY_SPACE": 57,
    "KEY_CAPSLOCK": 58, "KEY_F1": 59, "KEY_F2": 60, "KEY_F3": 61,
    "KEY_F4": 62, "KEY_F5": 63, "KEY_F6": 64, "KEY_F7": 65, "KEY_F8": 66,
    "KEY_F9": 67, "KEY_F10": 68, "KEY_NUMLOCK": 69, "KEY_SCROLLLOCK": 70,
    "KEY_KP7": 71, "KEY_KP8": 72, "KEY_KP9": 73, "KEY_KPMINUS": 74,
    "KEY_KP4": 75, "KEY_KP5": 76, "KEY_KP6": 77, "KEY_KPPLUS": 78,
    "KEY_KP1": 79, "KEY_KP2": 80, "KEY_KP3": 81, "KEY_KP0": 82,
    "KEY_KPDOT": 83, "KEY_102ND": 86, "KEY_F11": 87, "KEY_F12": 88,
    "KEY_KPENTER": 96, "KEY_RIGHTCTRL": 97, "KEY_KPSLASH": 98,
    "KEY_SYSRQ": 99, "KEY_RIGHTALT": 100, "KEY_HOME": 102, "KEY_UP": 103,
    "KEY_PAGEUP": 104, "KEY_LEFT": 105, "KEY_RIGHT": 106, "KEY_END": 107,
    "KEY_DOWN": 108, "KEY_PAGEDOWN": 109, "KEY_INSERT": 110,
    "KEY_DELETE": 111, "KEY_MUTE": 113, "KEY_VOLUMEDOWN": 114,
    "KEY_VOLUMEUP": 115, "KEY_POWER": 116, "KEY_KPEQUAL": 117,
    "KEY_PAUSE": 119, "KEY_LEFTMETA": 125, "KEY_RIGHTMETA": 126,
    "KEY_COMPOSE": 127, "KEY_STOP": 128, "KEY_AGAIN": 129, "KEY_PROPS": 130,
    "KEY_UNDO": 131, "KEY_COPY": 133, "KEY_OPEN": 134, "KEY_PASTE": 135,
    "KEY_FIND": 136, "KEY_CUT": 137, "KEY_HELP": 138, "KEY_MENU": 139,
    "KEY_CALC": 140, "KEY_SLEEP": 142, "KEY_WAKEUP": 143, "KEY_FILE": 144,
    "KEY_WWW": 150, "KEY_MAIL": 155, "KEY_BOOKMARKS": 156,
    "KEY_COMPUTER": 157, "KEY_BACK": 158, "KEY_FORWARD": 159,
    "KEY_EJECTCD": 161, "KEY_NEXTSONG": 163, "KEY_PLAYPAUSE": 164,
    "KEY_PREVIOUSSONG": 165, "KEY_STOPCD": 166, "KEY_RECORD": 167,
    "KEY_REWIND": 168, "KEY_PHONE": 169, "KEY_CONFIG": 171,
    "KEY_HOMEPAGE": 172, "KEY_REFRESH": 173, "KEY_EXIT": 174,
    "KEY_EDIT": 176, "KEY_SCROLLUP": 177, "KEY_SCROLLDOWN": 178,
    "KEY_NEW": 181, "KEY_REDO": 182, "KEY_F13": 183, "KEY_F14": 184,
    "KEY_F15": 185, "KEY_F16": 186, "KEY_F17": 187, "KEY_F18": 188,
    "KEY_F19": 189, "KEY_F20": 190, "KEY_F21": 191, "KEY_F22": 192,
    "KEY_F23": 193, "KEY_F24": 194, "KEY_PLAYCD": 200, "KEY_PAUSECD": 201,
    "KEY_CLOSE": 206, "KEY_PLAY": 207, "KEY_FASTFORWARD": 208,
    "KEY_PRINT": 210, "KEY_CAMERA": 212, "KEY_EMAIL": 215, "KEY_SEARCH": 217,
    "KEY_CANCEL": 223, "KEY_BRIGHTNESSDOWN": 224, "KEY_BRIGHTNESSUP": 225,
    "KEY_MEDIA": 226, "KEY_SAVE": 234, "KEY_SELECT": 0x161,
    "KEY_INFO": 0x166, "KEY_PROGRAM": 0x16a, "KEY_SUBTITLE": 0x172,
    "KEY_TV": 0x179, "KEY_RED": 0x18e, "KEY_GREEN": 0x18f,
    "KEY_YELLOW": 0x190, "KEY_BLUE": 0x191, "KEY_CHANNELUP": 0x192,
    "KEY_CHANNELDOWN": 0x193, "KEY_LAST": 0x195, "KEY_NEXT": 0x197,
    "KEY_PREVIOUS": 0x19c, "KEY_ZOOMIN": 0x1a2, "KEY_ZOOMOUT": 0x1a3,
    "KEY_ZOOMRESET": 0x1a4, "KEY_VOICECOMMAND": 0x246,
    "BTN_0": 0x100, "BTN_1": 0x101, "BTN_2": 0x102, "BTN_3": 0x103,
    "BTN_4": 0x104, "BTN_5": 0x105, "BTN_6": 0x106, "BTN_7": 0x107,
    "BTN_8": 0x108, "BTN_9": 0x109,
    "BTN_LEFT": 0x110, "BTN_RIGHT": 0x111, "BTN_MIDDLE": 0x112,
    "BTN_SIDE": 0x113, "BTN_EXTRA": 0x114, "BTN_FORWARD": 0x115,
    "BTN_BACK": 0x116, "BTN_TASK": 0x117,
    "BTN_TRIGGER": 0x120, "BTN_THUMB": 0x121, "BTN_THUMB2": 0x122,
    "BTN_TOP": 0x123, "BTN_TOP2": 0x124, "BTN_PINKIE": 0x125,
    "BTN_BASE": 0x126, "BTN_BASE2": 0x127, "BTN_BASE3": 0x128,
    "BTN_BASE4": 0x129, "BTN_BASE5": 0x12a, "BTN_BASE6": 0x12b,
    "BTN_SOUTH": 0x130, "BTN_EAST": 0x131, "BTN_C": 0x132,
    "BTN_NORTH": 0x133, "BTN_WEST": 0x134, "BTN_Z": 0x135, "BTN_TL": 0x136,
    "BTN_TR": 0x137, "BTN_TL2": 0x138, "BTN_TR2": 0x139,
    "BTN_SELECT": 0x13a, "BTN_START": 0x13b, "BTN_MODE": 0x13c,
    "BTN_THUMBL": 0x13d, "BTN_THUMBR": 0x13e,
    "BTN_TOOL_PEN": 0x140, "BTN_TOOL_RUBBER": 0x141, "BTN_TOOL_FINGER": 0x145,
    "BTN_TOOL_MOUSE": 0x146, "BTN_TOUCH": 0x14a, "BTN_STYLUS": 0x14b,
    "BTN_STYLUS2": 0x14c, "BTN_TOOL_DOUBLETAP": 0x14d,
    "BTN_DPAD_UP": 0x220, "BTN_DPAD_DOWN": 0x221, "BTN_DPAD_LEFT": 0x222,
    "BTN_DPAD_RIGHT": 0x223,
}
REL = {"REL_X": 0, "REL_Y": 1, "REL_Z": 2, "REL_RX": 3, "REL_RY": 4,
       "REL_RZ": 5, "REL_HWHEEL": 6, "REL_DIAL": 7, "REL_WHEEL": 8,
       "REL_MISC": 9}
ABS = {"ABS_X": 0, "ABS_Y": 1, "ABS_Z": 2, "ABS_RX": 3, "ABS_RY": 4,
       "ABS_RZ": 5, "ABS_THROTTLE": 6, "ABS_RUDDER": 7, "ABS_WHEEL": 8,
       "ABS_HAT0X": 0x10, "ABS_HAT0Y": 0x11, "ABS_PRESSURE": 0x18,
       "ABS_TILT_X": 0x1a, "ABS_TILT_Y": 0x1b, "ABS_VOLUME": 0x20}
CODE_NAMES = {
    EV_KEY: {v: k for k, v in reversed(list(KEY.items()))},
    EV_REL: {v: k for k, v in REL.items()},
    EV_ABS: {v: k for k, v in ABS.items()},
}
K = KEY


def code_name(etype, code):
    return CODE_NAMES.get(etype, {}).get(code, "0x%x" % code)


def ev_str(etype, code, value):
    return "%s %s %d" % (EV_NAMES.get(etype, str(etype)), code_name(etype, code), value)


# Page HID "Consumer" (0x0C) -> code Linux (d'après drivers/hid/hid-input.c)
CONSUMER = {
    0x30: K["KEY_POWER"], 0x32: K["KEY_SLEEP"], 0x34: K["KEY_SLEEP"],
    0x40: K["KEY_MENU"], 0x41: K["KEY_SELECT"], 0x42: K["KEY_UP"],
    0x43: K["KEY_DOWN"], 0x44: K["KEY_LEFT"], 0x45: K["KEY_RIGHT"],
    0x46: K["KEY_ESC"], 0x47: K["KEY_KPPLUS"], 0x48: K["KEY_KPMINUS"],
    0x60: K["KEY_INFO"], 0x61: K["KEY_SUBTITLE"], 0x65: K["KEY_CAMERA"],
    0x69: K["KEY_RED"], 0x6a: K["KEY_GREEN"], 0x6b: K["KEY_BLUE"],
    0x6c: K["KEY_YELLOW"], 0x6f: K["KEY_BRIGHTNESSUP"],
    0x70: K["KEY_BRIGHTNESSDOWN"], 0x83: K["KEY_LAST"], 0x84: K["KEY_ENTER"],
    0x89: K["KEY_TV"], 0x8a: K["KEY_WWW"], 0x8c: K["KEY_PHONE"],
    0x8d: K["KEY_PROGRAM"], 0x94: K["KEY_EXIT"], 0x95: K["KEY_HELP"],
    0x9c: K["KEY_CHANNELUP"], 0x9d: K["KEY_CHANNELDOWN"],
    0xb0: K["KEY_PLAY"], 0xb1: K["KEY_PAUSECD"], 0xb2: K["KEY_RECORD"],
    0xb3: K["KEY_FASTFORWARD"], 0xb4: K["KEY_REWIND"],
    0xb5: K["KEY_NEXTSONG"], 0xb6: K["KEY_PREVIOUSSONG"],
    0xb7: K["KEY_STOPCD"], 0xb8: K["KEY_EJECTCD"], 0xcd: K["KEY_PLAYPAUSE"],
    0xcf: K["KEY_VOICECOMMAND"], 0xe2: K["KEY_MUTE"],
    0xe9: K["KEY_VOLUMEUP"], 0xea: K["KEY_VOLUMEDOWN"],
    0x183: K["KEY_CONFIG"], 0x18a: K["KEY_MAIL"], 0x192: K["KEY_CALC"],
    0x194: K["KEY_FILE"], 0x196: K["KEY_WWW"], 0x1a3: K["KEY_NEXT"],
    0x1a4: K["KEY_PREVIOUS"], 0x1a6: K["KEY_HELP"], 0x201: K["KEY_NEW"],
    0x202: K["KEY_OPEN"], 0x203: K["KEY_CLOSE"], 0x204: K["KEY_EXIT"],
    0x207: K["KEY_SAVE"], 0x208: K["KEY_PRINT"], 0x209: K["KEY_PROPS"],
    0x21a: K["KEY_UNDO"], 0x21b: K["KEY_COPY"], 0x21c: K["KEY_CUT"],
    0x21d: K["KEY_PASTE"], 0x21f: K["KEY_FIND"], 0x221: K["KEY_SEARCH"],
    0x223: K["KEY_HOMEPAGE"], 0x224: K["KEY_BACK"], 0x225: K["KEY_FORWARD"],
    0x226: K["KEY_STOP"], 0x227: K["KEY_REFRESH"], 0x22a: K["KEY_BOOKMARKS"],
    0x22d: K["KEY_ZOOMIN"], 0x22e: K["KEY_ZOOMOUT"], 0x22f: K["KEY_ZOOMRESET"],
    0x233: K["KEY_SCROLLUP"], 0x234: K["KEY_SCROLLDOWN"], 0x23d: K["KEY_EDIT"],
    0x25f: K["KEY_CANCEL"], 0x269: K["KEY_INSERT"], 0x26a: K["KEY_DELETE"],
    0x279: K["KEY_REDO"],
}

# Page HID "Keyboard" (0x07) -> code Linux (table hid_keyboard[] du noyau)
HID_KBD = {
    0x04: 30, 0x05: 48, 0x06: 46, 0x07: 32, 0x08: 18, 0x09: 33, 0x0a: 34,
    0x0b: 35, 0x0c: 23, 0x0d: 36, 0x0e: 37, 0x0f: 38, 0x10: 50, 0x11: 49,
    0x12: 24, 0x13: 25, 0x14: 16, 0x15: 19, 0x16: 31, 0x17: 20, 0x18: 22,
    0x19: 47, 0x1a: 17, 0x1b: 45, 0x1c: 21, 0x1d: 44, 0x1e: 2, 0x1f: 3,
    0x20: 4, 0x21: 5, 0x22: 6, 0x23: 7, 0x24: 8, 0x25: 9, 0x26: 10,
    0x27: 11, 0x28: 28, 0x29: 1, 0x2a: 14, 0x2b: 15, 0x2c: 57, 0x2d: 12,
    0x2e: 13, 0x2f: 26, 0x30: 27, 0x31: 43, 0x32: 43, 0x33: 39, 0x34: 40,
    0x35: 41, 0x36: 51, 0x37: 52, 0x38: 53, 0x39: 58, 0x3a: 59, 0x3b: 60,
    0x3c: 61, 0x3d: 62, 0x3e: 63, 0x3f: 64, 0x40: 65, 0x41: 66, 0x42: 67,
    0x43: 68, 0x44: 87, 0x45: 88, 0x46: 99, 0x47: 70, 0x48: 119, 0x49: 110,
    0x4a: 102, 0x4b: 104, 0x4c: 111, 0x4d: 107, 0x4e: 109, 0x4f: 106,
    0x50: 105, 0x51: 108, 0x52: 103, 0x53: 69, 0x54: 98, 0x55: 55, 0x56: 74,
    0x57: 78, 0x58: 96, 0x59: 79, 0x5a: 80, 0x5b: 81, 0x5c: 75, 0x5d: 76,
    0x5e: 77, 0x5f: 71, 0x60: 72, 0x61: 73, 0x62: 82, 0x63: 83, 0x64: 86,
    0x65: 127, 0x66: 116, 0x67: 117, 0x68: 183, 0x69: 184, 0x6a: 185,
    0x6b: 186, 0x6c: 187, 0x6d: 188, 0x6e: 189, 0x6f: 190, 0x70: 191,
    0x71: 192, 0x72: 193, 0x73: 194, 0x7f: 113, 0x80: 115, 0x81: 114,
    0xe0: 29, 0xe1: 42, 0xe2: 56, 0xe3: 125, 0xe4: 97, 0xe5: 54, 0xe6: 100,
    0xe7: 126,
}

# Scancodes Windows (jeu 1) préfixés E0 -> code Linux
E0_SCAN = {
    0x1c: 96, 0x1d: 97, 0x35: 98, 0x37: 99, 0x38: 100, 0x47: 102, 0x48: 103,
    0x49: 104, 0x4b: 105, 0x4d: 106, 0x4f: 107, 0x50: 108, 0x51: 109,
    0x52: 110, 0x53: 111, 0x5b: 125, 0x5c: 126, 0x5d: 127, 0x20: 113,
    0x2e: 114, 0x30: 115, 0x22: 164, 0x24: 166, 0x19: 163, 0x10: 165,
    0x32: 172, 0x6a: 158, 0x69: 159, 0x65: 217, 0x66: 156, 0x67: 173,
    0x68: 128, 0x6c: 155, 0x6d: 226, 0x21: 140, 0x6b: 157, 0x5e: 116,
    0x5f: 142, 0x63: 143,
}
# Touches virtuelles Windows -> code Linux (repli quand le scancode est absent)
VK_MAP = {
    0x08: 14, 0x09: 15, 0x0d: 28, 0x1b: 1, 0x20: 57, 0x21: 104, 0x22: 109,
    0x23: 107, 0x24: 102, 0x25: 105, 0x26: 103, 0x27: 106, 0x28: 108,
    0x2d: 110, 0x2e: 111, 0xa6: 158, 0xa7: 159, 0xa8: 173, 0xa9: 128,
    0xaa: 217, 0xab: 156, 0xac: 172, 0xad: 113, 0xae: 114, 0xaf: 115,
    0xb0: 163, 0xb1: 165, 0xb2: 166, 0xb3: 164, 0xb4: 155, 0xb5: 226,
}

USAGE_PAGE_NAMES = {0x01: "Generic Desktop", 0x07: "Clavier", 0x09: "Boutons",
                    0x0B: "Téléphonie", 0x0C: "Multimédia (Consumer)",
                    0x0D: "Digitizer (tactile)", 0x0F: "Retour de force",
                    0x06: "Contrôles génériques", 0x08: "LED"}
COLLECTION_NAMES = {(0x01, 0x01): "Pointeur", (0x01, 0x02): "Souris",
                    (0x01, 0x04): "Joystick", (0x01, 0x05): "Manette",
                    (0x01, 0x06): "Clavier", (0x01, 0x07): "Pavé numérique",
                    (0x01, 0x80): "Contrôle système",
                    (0x0C, 0x01): "Multimédia",
                    (0x0D, 0x01): "Digitizer", (0x0D, 0x02): "Stylet",
                    (0x0D, 0x04): "Écran tactile", (0x0D, 0x05): "Pavé tactile",
                    (0x0D, 0x0E): "Config. tactile"}
GD_USAGES = {0x30: "X", 0x31: "Y", 0x32: "Z", 0x33: "Rx", 0x34: "Ry",
             0x35: "Rz", 0x36: "Slider", 0x37: "Dial", 0x38: "Wheel",
             0x39: "Hat"}
DG_USAGES = {0x30: "Pression", 0x32: "In Range", 0x42: "Tip Switch (contact)",
             0x44: "Barrel", 0x47: "Confidence", 0x48: "Largeur",
             0x49: "Hauteur", 0x51: "Contact ID", 0x54: "Nb contacts",
             0x55: "Nb contacts max", 0x56: "Scan Time"}


def collection_name(page, usage):
    if page >= 0xFF00:
        return "Constructeur (0x%04X)" % page
    return COLLECTION_NAMES.get((page, usage), "page 0x%02X usage 0x%02X" % (page, usage))


def usage_name(page, usage):
    if page == 0x01:
        return GD_USAGES.get(usage, "GD 0x%02X" % usage)
    if page == 0x0D:
        return DG_USAGES.get(usage, "Digitizer 0x%02X" % usage)
    if page == 0x09:
        return "Bouton %d" % usage
    if page == 0x0C and usage in CONSUMER:
        return code_name(EV_KEY, CONSUMER[usage])
    if page == 0x0C and usage == 0x238:
        return "AC Pan (molette horiz.)"
    return "%s 0x%X" % (USAGE_PAGE_NAMES.get(page, "page 0x%X" % page), usage)


# --------------------------------------------------------------------------
# Structures Win32
# --------------------------------------------------------------------------
HANDLE = wt.HANDLE
UINT = wt.UINT
LRESULT = ctypes.c_ssize_t

RIM_TYPEMOUSE, RIM_TYPEKEYBOARD, RIM_TYPEHID = 0, 1, 2
RID_INPUT = 0x10000003
RIDI_PREPARSEDDATA = 0x20000005
RIDI_DEVICENAME = 0x20000007
RIDI_DEVICEINFO = 0x2000000B
RIDEV_PAGEONLY = 0x00000020
RIDEV_INPUTSINK = 0x00000100
WM_INPUT = 0x00FF
WM_SETFONT = 0x0030
PM_REMOVE = 0x0001
QS_ALLINPUT = 0x04FF
HidP_Input = 0
HIDP_STATUS_SUCCESS = 0x00110000
MOUSE_MOVE_ABSOLUTE = 0x01


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [("usUsagePage", wt.USHORT), ("usUsage", wt.USHORT),
                ("dwFlags", wt.DWORD), ("hwndTarget", wt.HWND)]


class RAWINPUTDEVICELIST(ctypes.Structure):
    _fields_ = [("hDevice", HANDLE), ("dwType", wt.DWORD)]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [("dwType", wt.DWORD), ("dwSize", wt.DWORD),
                ("hDevice", HANDLE), ("wParam", wt.WPARAM)]


class _MOUSEBTN(ctypes.Structure):
    _fields_ = [("usButtonFlags", wt.USHORT), ("usButtonData", wt.USHORT)]


class _MOUSEU(ctypes.Union):
    _fields_ = [("ulButtons", wt.ULONG), ("s", _MOUSEBTN)]


class RAWMOUSE(ctypes.Structure):
    _fields_ = [("usFlags", wt.USHORT), ("u", _MOUSEU),
                ("ulRawButtons", wt.ULONG), ("lLastX", wt.LONG),
                ("lLastY", wt.LONG), ("ulExtraInformation", wt.ULONG)]


class RAWKEYBOARD(ctypes.Structure):
    _fields_ = [("MakeCode", wt.USHORT), ("Flags", wt.USHORT),
                ("Reserved", wt.USHORT), ("VKey", wt.USHORT),
                ("Message", wt.UINT), ("ExtraInformation", wt.ULONG)]


class RAWHIDHDR(ctypes.Structure):
    _fields_ = [("dwSizeHid", wt.DWORD), ("dwCount", wt.DWORD)]


class RID_DEVICE_INFO_MOUSE(ctypes.Structure):
    _fields_ = [("dwId", wt.DWORD), ("dwNumberOfButtons", wt.DWORD),
                ("dwSampleRate", wt.DWORD), ("fHasHorizontalWheel", wt.BOOL)]


class RID_DEVICE_INFO_KEYBOARD(ctypes.Structure):
    _fields_ = [("dwType", wt.DWORD), ("dwSubType", wt.DWORD),
                ("dwKeyboardMode", wt.DWORD), ("dwNumberOfFunctionKeys", wt.DWORD),
                ("dwNumberOfIndicators", wt.DWORD), ("dwNumberOfKeysTotal", wt.DWORD)]


class RID_DEVICE_INFO_HID(ctypes.Structure):
    _fields_ = [("dwVendorId", wt.DWORD), ("dwProductId", wt.DWORD),
                ("dwVersionNumber", wt.DWORD), ("usUsagePage", wt.USHORT),
                ("usUsage", wt.USHORT)]


class _RIDU(ctypes.Union):
    _fields_ = [("mouse", RID_DEVICE_INFO_MOUSE),
                ("keyboard", RID_DEVICE_INFO_KEYBOARD),
                ("hid", RID_DEVICE_INFO_HID)]


class RID_DEVICE_INFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("dwType", wt.DWORD), ("u", _RIDU)]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Size", wt.ULONG), ("VendorID", wt.USHORT),
                ("ProductID", wt.USHORT), ("VersionNumber", wt.USHORT)]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [("Usage", wt.USHORT), ("UsagePage", wt.USHORT),
                ("InputReportByteLength", wt.USHORT),
                ("OutputReportByteLength", wt.USHORT),
                ("FeatureReportByteLength", wt.USHORT),
                ("Reserved", wt.USHORT * 17),
                ("NumberLinkCollectionNodes", wt.USHORT),
                ("NumberInputButtonCaps", wt.USHORT),
                ("NumberInputValueCaps", wt.USHORT),
                ("NumberInputDataIndices", wt.USHORT),
                ("NumberOutputButtonCaps", wt.USHORT),
                ("NumberOutputValueCaps", wt.USHORT),
                ("NumberOutputDataIndices", wt.USHORT),
                ("NumberFeatureButtonCaps", wt.USHORT),
                ("NumberFeatureValueCaps", wt.USHORT),
                ("NumberFeatureDataIndices", wt.USHORT)]


class _CAPRANGE(ctypes.Structure):
    _fields_ = [("UsageMin", wt.USHORT), ("UsageMax", wt.USHORT),
                ("StringMin", wt.USHORT), ("StringMax", wt.USHORT),
                ("DesignatorMin", wt.USHORT), ("DesignatorMax", wt.USHORT),
                ("DataIndexMin", wt.USHORT), ("DataIndexMax", wt.USHORT)]


class _CAPNOTRANGE(ctypes.Structure):
    _fields_ = [("Usage", wt.USHORT), ("Reserved1", wt.USHORT),
                ("StringIndex", wt.USHORT), ("Reserved2", wt.USHORT),
                ("DesignatorIndex", wt.USHORT), ("Reserved3", wt.USHORT),
                ("DataIndex", wt.USHORT), ("Reserved4", wt.USHORT)]


class _CAPU(ctypes.Union):
    _fields_ = [("Range", _CAPRANGE), ("NotRange", _CAPNOTRANGE)]


class HIDP_BUTTON_CAPS(ctypes.Structure):
    _fields_ = [("UsagePage", wt.USHORT), ("ReportID", ctypes.c_ubyte),
                ("IsAlias", ctypes.c_ubyte), ("BitField", wt.USHORT),
                ("LinkCollection", wt.USHORT), ("LinkUsage", wt.USHORT),
                ("LinkUsagePage", wt.USHORT), ("IsRange", ctypes.c_ubyte),
                ("IsStringRange", ctypes.c_ubyte),
                ("IsDesignatorRange", ctypes.c_ubyte),
                ("IsAbsolute", ctypes.c_ubyte), ("ReportCount", wt.USHORT),
                ("Reserved2", wt.USHORT), ("Reserved", wt.ULONG * 9),
                ("u", _CAPU)]


class HIDP_VALUE_CAPS(ctypes.Structure):
    _fields_ = [("UsagePage", wt.USHORT), ("ReportID", ctypes.c_ubyte),
                ("IsAlias", ctypes.c_ubyte), ("BitField", wt.USHORT),
                ("LinkCollection", wt.USHORT), ("LinkUsage", wt.USHORT),
                ("LinkUsagePage", wt.USHORT), ("IsRange", ctypes.c_ubyte),
                ("IsStringRange", ctypes.c_ubyte),
                ("IsDesignatorRange", ctypes.c_ubyte),
                ("IsAbsolute", ctypes.c_ubyte), ("HasNull", ctypes.c_ubyte),
                ("Reserved", ctypes.c_ubyte), ("BitSize", wt.USHORT),
                ("ReportCount", wt.USHORT), ("Reserved2", wt.USHORT * 5),
                ("UnitsExp", wt.ULONG), ("Units", wt.ULONG),
                ("LogicalMin", wt.LONG), ("LogicalMax", wt.LONG),
                ("PhysicalMin", wt.LONG), ("PhysicalMax", wt.LONG),
                ("u", _CAPU)]


class USAGE_AND_PAGE(ctypes.Structure):
    _fields_ = [("Usage", wt.USHORT), ("UsagePage", wt.USHORT)]


assert ctypes.sizeof(HIDP_BUTTON_CAPS) == 72 and ctypes.sizeof(HIDP_VALUE_CAPS) == 72

P = ctypes.POINTER
user32.GetRawInputDeviceList.argtypes = [P(RAWINPUTDEVICELIST), P(UINT), UINT]
user32.GetRawInputDeviceList.restype = UINT
user32.GetRawInputDeviceInfoW.argtypes = [HANDLE, UINT, ctypes.c_void_p, P(UINT)]
user32.GetRawInputDeviceInfoW.restype = UINT
user32.RegisterRawInputDevices.argtypes = [P(RAWINPUTDEVICE), UINT, UINT]
user32.RegisterRawInputDevices.restype = wt.BOOL
user32.GetRawInputData.argtypes = [HANDLE, UINT, ctypes.c_void_p, P(UINT), UINT]
user32.GetRawInputData.restype = UINT
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, wt.HWND, wt.HMENU,
                                   wt.HINSTANCE, wt.LPVOID]
user32.CreateWindowExW.restype = wt.HWND
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
user32.SendMessageW.argtypes = [wt.HWND, UINT, wt.WPARAM, wt.LPARAM]
user32.SendMessageW.restype = LRESULT
user32.IsWindow.argtypes = [wt.HWND]
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.DestroyWindow.argtypes = [wt.HWND]
user32.PeekMessageW.argtypes = [P(wt.MSG), wt.HWND, UINT, UINT, UINT]
user32.PeekMessageW.restype = wt.BOOL
user32.TranslateMessage.argtypes = [P(wt.MSG)]
user32.DispatchMessageW.argtypes = [P(wt.MSG)]
user32.DispatchMessageW.restype = LRESULT
user32.MsgWaitForMultipleObjects.argtypes = [wt.DWORD, ctypes.c_void_p, wt.BOOL,
                                             wt.DWORD, wt.DWORD]
user32.MsgWaitForMultipleObjects.restype = wt.DWORD
gdi32.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wt.DWORD] * 8 + [wt.LPCWSTR]
gdi32.CreateFontW.restype = wt.HFONT
kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p,
                                 wt.DWORD, wt.DWORD, HANDLE]
kernel32.CreateFileW.restype = HANDLE
kernel32.CloseHandle.argtypes = [HANDLE]
hid.HidD_GetProductString.argtypes = [HANDLE, ctypes.c_void_p, wt.ULONG]
hid.HidD_GetProductString.restype = wt.BOOLEAN
hid.HidD_GetAttributes.argtypes = [HANDLE, P(HIDD_ATTRIBUTES)]
hid.HidD_GetAttributes.restype = wt.BOOLEAN
hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, P(HIDP_CAPS)]
hid.HidP_GetCaps.restype = ctypes.c_long
hid.HidP_GetButtonCaps.argtypes = [ctypes.c_int, P(HIDP_BUTTON_CAPS), P(wt.USHORT), ctypes.c_void_p]
hid.HidP_GetButtonCaps.restype = ctypes.c_long
hid.HidP_GetValueCaps.argtypes = [ctypes.c_int, P(HIDP_VALUE_CAPS), P(wt.USHORT), ctypes.c_void_p]
hid.HidP_GetValueCaps.restype = ctypes.c_long
hid.HidP_MaxUsageListLength.argtypes = [ctypes.c_int, wt.USHORT, ctypes.c_void_p]
hid.HidP_MaxUsageListLength.restype = wt.ULONG
hid.HidP_GetUsagesEx.argtypes = [ctypes.c_int, wt.USHORT, P(USAGE_AND_PAGE), P(wt.ULONG),
                                 ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
hid.HidP_GetUsagesEx.restype = ctypes.c_long
hid.HidP_GetUsageValue.argtypes = [ctypes.c_int, wt.USHORT, wt.USHORT, wt.USHORT, P(wt.ULONG),
                                   ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
hid.HidP_GetUsageValue.restype = ctypes.c_long
cfgmgr32.CM_Locate_DevNodeW.argtypes = [P(wt.DWORD), wt.LPCWSTR, wt.ULONG]
cfgmgr32.CM_Locate_DevNodeW.restype = wt.ULONG
cfgmgr32.CM_Get_Parent.argtypes = [P(wt.DWORD), wt.DWORD, wt.ULONG]
cfgmgr32.CM_Get_Parent.restype = wt.ULONG
cfgmgr32.CM_Get_Device_IDW.argtypes = [wt.DWORD, wt.LPWSTR, wt.ULONG, wt.ULONG]
cfgmgr32.CM_Get_Device_IDW.restype = wt.ULONG
cfgmgr32.CM_Get_DevNode_Registry_PropertyW.argtypes = [wt.DWORD, wt.ULONG, P(wt.ULONG),
                                                       ctypes.c_void_p, P(wt.ULONG), wt.ULONG]
cfgmgr32.CM_Get_DevNode_Registry_PropertyW.restype = wt.ULONG

BT_MARKERS = ("00001124-0000-1000-8000-00805F9B34FB",  # Bluetooth classique (HID)
              "00001812-0000-1000-8000-00805F9B34FB")  # Bluetooth LE (HOGP)


def hidp_ok(status):
    return (status & 0xFFFFFFFF) == HIDP_STATUS_SUCCESS


# --------------------------------------------------------------------------
# Recherche du nom et de l'adresse Bluetooth via le gestionnaire de périphériques
# --------------------------------------------------------------------------
CM_DRP_DEVICEDESC, CM_DRP_FRIENDLYNAME = 0x01, 0x0D


def _cm_locate(instance_id):
    dn = wt.DWORD()
    for flags in (0, 1):  # normal puis "phantom"
        if cfgmgr32.CM_Locate_DevNodeW(ctypes.byref(dn), instance_id, flags) == 0:
            return dn.value
    return None


def _cm_id(dn):
    buf = ctypes.create_unicode_buffer(512)
    if cfgmgr32.CM_Get_Device_IDW(dn, buf, 512, 0) == 0:
        return buf.value
    return ""


def _cm_prop(dn, prop):
    buf = ctypes.create_unicode_buffer(512)
    ln = wt.ULONG(ctypes.sizeof(buf))
    if cfgmgr32.CM_Get_DevNode_Registry_PropertyW(dn, prop, None, buf, ctypes.byref(ln), 0) == 0:
        return buf.value
    return ""


def bluetooth_identity(path):
    """Renvoie (nom, adresse) Bluetooth à partir du chemin HID Windows."""
    m = re.match(r"^\\\\\?\\(HID)#([^#]+)#([^#]+)#", path, re.I)
    if not m:
        return "", ""
    dn = _cm_locate("%s\\%s\\%s" % (m.group(1), m.group(2), m.group(3)))
    name, addr = "", ""
    for _ in range(6):
        if dn is None:
            break
        p = wt.DWORD()
        if cfgmgr32.CM_Get_Parent(ctypes.byref(p), dn, 0) != 0:
            break
        dn = p.value
        did = _cm_id(dn)
        up = did.upper()
        mm = re.search(r"DEV_([0-9A-F]{12})(?![0-9A-F])", up)
        if mm and up.startswith("BTHLE\\"):
            addr = addr or mm.group(1)
            name = name or _cm_prop(dn, CM_DRP_FRIENDLYNAME) or _cm_prop(dn, CM_DRP_DEVICEDESC)
            break
        mm = re.match(r"^(BTHENUM)\\\{[^}]+\}[^\\]*\\(.+)&([0-9A-F]{12})_C[0-9A-F]+$", up)
        if mm:
            addr = addr or mm.group(3)
            dev = _cm_locate("BTHENUM\\DEV_%s\\%s&BLUETOOTHDEVICE_%s" % (mm.group(3), mm.group(2), mm.group(3)))
            if dev is not None:
                name = name or _cm_prop(dev, CM_DRP_FRIENDLYNAME) or _cm_prop(dev, CM_DRP_DEVICEDESC)
            break
        mm = re.search(r"[&_\\]([0-9A-F]{12})(?:_|$)", up)
        if mm and up.startswith("BTH"):
            addr = addr or mm.group(1)
    return name, addr


def fmt_addr(addr):
    return ":".join(addr[i:i + 2] for i in range(0, 12, 2)) if len(addr) == 12 else "?"


# --------------------------------------------------------------------------
# Périphériques Raw Input
# --------------------------------------------------------------------------
class Collection:
    """Une collection HID de premier niveau (= une entrée Raw Input)."""

    def __init__(self, handle, rtype, path):
        self.handle = handle
        self.rtype = rtype
        self.path = path
        self.page, self.usage = 0, 0
        self.vid = self.pid = 0
        self.product = ""
        self.ppd = None
        self.bcaps, self.vcaps = [], []
        self.max_usages = 0
        self.prev_buttons = {}
        self.group_key = None
        self.is_bt = any(mk in path.upper() for mk in BT_MARKERS)

    @property
    def label(self):
        return collection_name(self.page, self.usage)


def _raw_info(handle, cmd, size_hint=0):
    size = UINT(0)
    user32.GetRawInputDeviceInfoW(handle, cmd, None, ctypes.byref(size))
    if size.value == 0:
        return None, 0
    n = size.value * (2 if cmd == RIDI_DEVICENAME else 1)
    buf = ctypes.create_string_buffer(n + 2)
    res = user32.GetRawInputDeviceInfoW(handle, cmd, buf, ctypes.byref(size))
    if res == UINT(-1).value:
        return None, 0
    return buf, res


def _load_collection(handle, rtype):
    buf, n = _raw_info(handle, RIDI_DEVICENAME)
    if buf is None:
        return None
    path = ctypes.wstring_at(ctypes.addressof(buf))
    if path.startswith("\\??\\"):
        path = "\\\\?\\" + path[4:]
    col = Collection(handle, rtype, path)

    info = RID_DEVICE_INFO()
    info.cbSize = ctypes.sizeof(info)
    size = UINT(ctypes.sizeof(info))
    user32.GetRawInputDeviceInfoW(handle, RIDI_DEVICEINFO, ctypes.byref(info), ctypes.byref(size))
    if rtype == RIM_TYPEHID:
        col.page, col.usage = info.u.hid.usUsagePage, info.u.hid.usUsage
        col.vid, col.pid = info.u.hid.dwVendorId, info.u.hid.dwProductId
    elif rtype == RIM_TYPEMOUSE:
        col.page, col.usage = 0x01, 0x02
    else:
        col.page, col.usage = 0x01, 0x06

    h = kernel32.CreateFileW(path, 0, 3, None, 3, 0, None)
    if h and h != HANDLE(-1).value:
        sbuf = ctypes.create_unicode_buffer(256)
        if hid.HidD_GetProductString(h, sbuf, ctypes.sizeof(sbuf)):
            col.product = sbuf.value.strip()
        attr = HIDD_ATTRIBUTES()
        attr.Size = ctypes.sizeof(attr)
        if hid.HidD_GetAttributes(h, ctypes.byref(attr)):
            col.vid, col.pid = attr.VendorID, attr.ProductID
        kernel32.CloseHandle(h)

    pbuf, n = _raw_info(handle, RIDI_PREPARSEDDATA)
    if pbuf is not None and n:
        col.ppd = pbuf
        ppd = ctypes.cast(pbuf, ctypes.c_void_p)
        caps = HIDP_CAPS()
        if hidp_ok(hid.HidP_GetCaps(ppd, ctypes.byref(caps))):
            if rtype == RIM_TYPEHID:
                col.page, col.usage = caps.UsagePage, caps.Usage
            nb = wt.USHORT(caps.NumberInputButtonCaps)
            if nb.value:
                arr = (HIDP_BUTTON_CAPS * nb.value)()
                if hidp_ok(hid.HidP_GetButtonCaps(HidP_Input, arr, ctypes.byref(nb), ppd)):
                    col.bcaps = list(arr)[:nb.value]
            nv = wt.USHORT(caps.NumberInputValueCaps)
            if nv.value:
                arr = (HIDP_VALUE_CAPS * nv.value)()
                if hidp_ok(hid.HidP_GetValueCaps(HidP_Input, arr, ctypes.byref(nv), ppd)):
                    col.vcaps = list(arr)[:nv.value]
            col.max_usages = hid.HidP_MaxUsageListLength(HidP_Input, 0, ppd)

    m = re.match(r"^\\\\\?\\HID#([^#]+)#([^#]+)#", path, re.I)
    if m:
        hwid = re.sub(r"&COL[0-9A-F]+", "", m.group(1).upper())
        inst = m.group(2).upper().rsplit("&", 1)[0]
        col.group_key = hwid + "|" + inst
    else:
        col.group_key = path.upper()
    return col


class Device:
    """Un appareil physique (regroupe ses collections HID)."""

    def __init__(self, key):
        self.key = key
        self.collections = []
        self.name = ""
        self.address = ""
        self.vid = self.pid = 0
        self.is_bt = False
        self.linux = LinuxState()

    @property
    def display_name(self):
        return self.name or "(sans nom)"


def enumerate_devices(include_all=False, known=None):
    """Renvoie {handle: Collection} et {group_key: Device}."""
    known = known or {}
    count = UINT(0)
    user32.GetRawInputDeviceList(None, ctypes.byref(count), ctypes.sizeof(RAWINPUTDEVICELIST))
    arr = (RAWINPUTDEVICELIST * max(count.value, 1))()
    n = user32.GetRawInputDeviceList(arr, ctypes.byref(count), ctypes.sizeof(RAWINPUTDEVICELIST))
    if n == UINT(-1).value:
        n = 0
    cols = {}
    for i in range(n):
        h = arr[i].hDevice
        if h in known:
            cols[h] = known[h]
            continue
        col = _load_collection(h, arr[i].dwType)
        if col is None:
            continue
        if not col.is_bt and not include_all:
            continue
        cols[h] = col
    return cols


def group_devices(cols, previous=None):
    previous = previous or {}
    devs = {}
    for col in cols.values():
        dev = devs.get(col.group_key)
        if dev is None:
            dev = previous.get(col.group_key) or Device(col.group_key)
            dev.collections = []
            devs[col.group_key] = dev
        dev.collections.append(col)
        dev.is_bt = dev.is_bt or col.is_bt
        if col.vid:
            dev.vid, dev.pid = col.vid, col.pid
    for dev in devs.values():
        dev.collections.sort(key=lambda c: c.path)
        if not dev.name or not dev.address:
            for col in dev.collections:
                if col.is_bt:
                    name, addr = bluetooth_identity(col.path)
                    dev.name = dev.name or name
                    dev.address = dev.address or addr
                if not dev.name and col.product:
                    dev.name = col.product
                if dev.name and dev.address:
                    break
    return devs


# --------------------------------------------------------------------------
# Traduction HID -> événements Linux
# --------------------------------------------------------------------------
def map_button(page, usage, app):
    if page == 0x09:
        n = usage - 1
        if app in ((0x01, 0x01), (0x01, 0x02)):
            return EV_KEY, 0x110 + n
        if app == (0x01, 0x04):
            return EV_KEY, (0x120 + n) if n <= 0xf else 0x2c0 + n - 0x10
        if app == (0x01, 0x05):
            return EV_KEY, (0x130 + n) if n <= 0xf else 0x2c0 + n - 0x10
        return EV_KEY, 0x100 + n
    if page == 0x0C:
        code = CONSUMER.get(usage)
        return (EV_KEY, code) if code else None
    if page == 0x07:
        code = HID_KBD.get(usage)
        return (EV_KEY, code) if code else None
    if page == 0x0D:
        if usage == 0x42:
            return EV_KEY, K["BTN_TOUCH"]
        if usage == 0x32:
            return EV_KEY, K["BTN_TOOL_FINGER"] if app[1] in (0x04, 0x05) else K["BTN_TOOL_PEN"]
        if usage == 0x44:
            return EV_KEY, K["BTN_STYLUS"]
        if usage == 0x45:
            return EV_KEY, K["BTN_TOOL_RUBBER"]
        if usage == 0x5A:
            return EV_KEY, K["BTN_STYLUS2"]
        return None
    if page == 0x01:
        m = {0x81: K["KEY_POWER"], 0x82: K["KEY_SLEEP"], 0x83: K["KEY_WAKEUP"],
             0x90: K["BTN_DPAD_UP"], 0x91: K["BTN_DPAD_DOWN"],
             0x92: K["BTN_DPAD_RIGHT"], 0x93: K["BTN_DPAD_LEFT"]}
        code = m.get(usage)
        return (EV_KEY, code) if code else None
    return None


def map_value(page, usage, is_abs):
    if page == 0x01:
        if is_abs:
            m = {0x30: 0, 0x31: 1, 0x32: 2, 0x33: 3, 0x34: 4, 0x35: 5, 0x36: 6, 0x37: 7, 0x38: 8}
            return (EV_ABS, m[usage]) if usage in m else None
        m = {0x30: 0, 0x31: 1, 0x32: 2, 0x33: 3, 0x34: 4, 0x35: 5, 0x37: 7, 0x38: 8}
        return (EV_REL, m[usage]) if usage in m else None
    if page == 0x0C and usage == 0x238:
        return EV_REL, REL["REL_HWHEEL"]
    if page == 0x0C and usage == 0xE0:
        return EV_ABS, ABS["ABS_VOLUME"]
    if page == 0x0D:
        m = {0x30: ABS["ABS_PRESSURE"], 0x3D: ABS["ABS_TILT_X"], 0x3E: ABS["ABS_TILT_Y"]}
        return (EV_ABS, m[usage]) if usage in m else None
    return None


def parse_hid_report(col, report):
    """Décode un rapport HID brut. Renvoie [(type, code, valeur)] et une liste
    lisible des usages HID vus (pour le journal)."""
    events, raw = [], []
    if col.ppd is None:
        return events, raw
    ppd = ctypes.cast(col.ppd, ctypes.c_void_p)
    rbuf = ctypes.create_string_buffer(bytes(report), len(report))
    rid = report[0] if report else 0
    app = (col.page, col.usage)

    if col.max_usages:
        arr = (USAGE_AND_PAGE * col.max_usages)()
        ln = wt.ULONG(col.max_usages)
        st = hid.HidP_GetUsagesEx(HidP_Input, 0, arr, ctypes.byref(ln), ppd, rbuf, len(report))
        if hidp_ok(st):
            pressed = set((arr[i].UsagePage, arr[i].Usage) for i in range(ln.value))
            key = rid if any(c.ReportID for c in col.bcaps) else 0
            prev = col.prev_buttons.get(key, set())
            for pu in sorted(pressed - prev):
                raw.append("%s=1" % usage_name(*pu))
                m = map_button(pu[0], pu[1], app)
                if m:
                    events.append((m[0], m[1], 1))
            for pu in sorted(prev - pressed):
                raw.append("%s=0" % usage_name(*pu))
                m = map_button(pu[0], pu[1], app)
                if m:
                    events.append((m[0], m[1], 0))
            col.prev_buttons[key] = pressed

    seen = set()
    for cap in col.vcaps:
        if cap.ReportID and cap.ReportID != rid:
            continue
        if cap.IsRange:
            usages = range(cap.u.Range.UsageMin, cap.u.Range.UsageMax + 1)
        else:
            usages = [cap.u.NotRange.Usage]
        for usage in usages:
            val = wt.ULONG(0)
            st = hid.HidP_GetUsageValue(HidP_Input, cap.UsagePage, cap.LinkCollection, usage,
                                        ctypes.byref(val), ppd, rbuf, len(report))
            if not hidp_ok(st):
                continue
            v = val.value
            if cap.LogicalMin < 0 and cap.BitSize and v & (1 << (cap.BitSize - 1)):
                v -= 1 << cap.BitSize
            raw.append("%s=%d" % (usage_name(cap.UsagePage, usage), v))
            if (cap.UsagePage, usage) in seen:
                continue  # multi-contact : Linux n'émule le pointeur qu'avec le 1er contact
            seen.add((cap.UsagePage, usage))
            m = map_value(cap.UsagePage, usage, bool(cap.IsAbsolute))
            if m:
                if m[0] == EV_REL and v == 0:
                    continue
                events.append((m[0], m[1], v))
    return events, raw


def parse_mouse(col, rm):
    ev = []
    bf = rm.u.s.usButtonFlags
    bd = ctypes.c_short(rm.u.s.usButtonData).value
    pairs = [(0x001, K["BTN_LEFT"], 1), (0x002, K["BTN_LEFT"], 0),
             (0x004, K["BTN_RIGHT"], 1), (0x008, K["BTN_RIGHT"], 0),
             (0x010, K["BTN_MIDDLE"], 1), (0x020, K["BTN_MIDDLE"], 0),
             (0x040, K["BTN_SIDE"], 1), (0x080, K["BTN_SIDE"], 0),
             (0x100, K["BTN_EXTRA"], 1), (0x200, K["BTN_EXTRA"], 0)]
    for flag, code, val in pairs:
        if bf & flag:
            ev.append((EV_KEY, code, val))
    approx = False
    if rm.usFlags & MOUSE_MOVE_ABSOLUTE:
        # Windows normalise en 0..65535 : on revient approximativement aux
        # valeurs logiques du périphérique (celles que verra Linux).
        approx = True
        for usage, lval, code in ((0x30, rm.lLastX, 0), (0x31, rm.lLastY, 1)):
            lo, hi = 0, 65535
            for cap in col.vcaps:
                u = cap.u.NotRange.Usage if not cap.IsRange else cap.u.Range.UsageMin
                if cap.UsagePage == 0x01 and u == usage:
                    lo, hi = cap.LogicalMin, cap.LogicalMax
            ev.append((EV_ABS, code, int(round(lo + lval * (hi - lo) / 65535.0))))
    else:
        if rm.lLastX:
            ev.append((EV_REL, REL["REL_X"], rm.lLastX))
        if rm.lLastY:
            ev.append((EV_REL, REL["REL_Y"], rm.lLastY))
    if bf & 0x400 and bd:
        ev.append((EV_REL, REL["REL_WHEEL"], int(round(bd / 120.0)) or (1 if bd > 0 else -1)))
    if bf & 0x800 and bd:
        ev.append((EV_REL, REL["REL_HWHEEL"], int(round(bd / 120.0)) or (1 if bd > 0 else -1)))
    raw = "souris flags=0x%x boutons=0x%x data=%d x=%d y=%d%s" % (
        rm.usFlags, bf, bd, rm.lLastX, rm.lLastY, " (absolu, approx.)" if approx else "")
    return ev, raw


def parse_keyboard(rk):
    up = rk.Flags & 1
    e0 = rk.Flags & 2
    code = None
    if rk.MakeCode:
        code = E0_SCAN.get(rk.MakeCode) if e0 else (rk.MakeCode if 1 <= rk.MakeCode <= 88 else None)
    if code is None:
        code = VK_MAP.get(rk.VKey)
    raw = "clavier scancode=%s0x%02x vk=0x%02x %s" % ("E0 " if e0 else "", rk.MakeCode,
                                                     rk.VKey, "relâché" if up else "appuyé")
    if code is None:
        return [], raw
    return [(EV_KEY, code, 0 if up else 1)], raw


class LinuxState:
    """Simule le filtrage du noyau Linux : une touche n'est émise que si son
    état change, un axe absolu que si sa valeur change, un axe relatif que s'il
    est non nul."""

    def __init__(self):
        self.keys, self.abs = {}, {}

    def filter(self, events):
        out = []
        for t, c, v in events:
            if t == EV_KEY:
                v = 1 if v else 0
                if self.keys.get(c, 0) == v:
                    continue
                self.keys[c] = v
            elif t == EV_ABS:
                if self.abs.get(c) == v:
                    continue
                self.abs[c] = v
            elif t == EV_REL and v == 0:
                continue
            out.append((t, c, v))
        return out


# --------------------------------------------------------------------------
# Capture
# --------------------------------------------------------------------------
class Capture:
    def __init__(self, include_all=False, verbose=False, zone=True, title=""):
        self.include_all = include_all
        self.verbose = verbose
        self.cols = {}
        self.devs = {}
        self.registered = set()
        self.hwnd = None
        self.font = None
        self.zone = zone
        self.title = title
        self.listeners = []
        self.shown = False
        self.last_scan = 0.0
        self.t0 = time.perf_counter()

    # -- fenêtre ---------------------------------------------------------
    def create_window(self):
        # Fenêtre "STATIC" : elle sert de cible Raw Input et, en mode zone, de
        # surface plein écran qui absorbe les clics / glissements que la bague
        # envoie au PC (sinon elle cliquerait n'importe où sur le bureau).
        style = 0x00CF0000 | 0x00000001  # WS_OVERLAPPEDWINDOW | SS_CENTER (invisible au départ)
        cw = -2147483648
        self.hwnd = user32.CreateWindowExW(0, "STATIC", self.title or "Bague -> Kobo",
                                           style, cw, cw, cw, cw, None, None, None, None)
        if not self.hwnd:
            raise OSError("Impossible de créer la fenêtre (erreur %d)" % ctypes.get_last_error())
        self.shown = False
        if self.zone:
            self.font = gdi32.CreateFontW(-34, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
            user32.SendMessageW(self.hwnd, WM_SETFONT, self.font, 1)

    def show(self, text, reveal=True):
        print(text)
        if self.zone and self.hwnd:
            user32.SetWindowTextW(self.hwnd, "\r\n\r\n" + text.replace("\n", "\r\n"))
            if reveal and not self.shown:
                user32.ShowWindow(self.hwnd, 3)  # SW_MAXIMIZE
                user32.SetForegroundWindow(self.hwnd)
                self.shown = True

    def window_alive(self):
        return bool(self.hwnd) and bool(user32.IsWindow(self.hwnd))

    # -- périphériques ----------------------------------------------------
    def rescan(self, force=False):
        now = time.perf_counter()
        if not force and now - self.last_scan < 1.5:
            return False
        self.last_scan = now
        cols = enumerate_devices(self.include_all, self.cols)
        changed = set(cols) != set(self.cols)
        self.cols = cols
        if changed or force:
            self.devs = group_devices(cols, self.devs)
            self.register()
        return changed

    def register(self):
        wanted = set()
        for col in self.cols.values():
            if col.page in (0x0C, 0x0D) or col.page >= 0xFF00:
                wanted.add((col.page, 0, RIDEV_PAGEONLY))
            elif col.page or col.usage:
                wanted.add((col.page, col.usage, 0))
        new = wanted - self.registered
        if not new:
            return
        arr = (RAWINPUTDEVICE * len(new))()
        for i, (page, usage, flags) in enumerate(sorted(new)):
            arr[i].usUsagePage = page
            arr[i].usUsage = usage
            arr[i].dwFlags = flags | RIDEV_INPUTSINK
            arr[i].hwndTarget = self.hwnd
        if user32.RegisterRawInputDevices(arr, len(new), ctypes.sizeof(RAWINPUTDEVICE)):
            self.registered |= new
        else:
            print("  (avertissement : enregistrement Raw Input refusé, erreur %d)" % ctypes.get_last_error())

    # -- lecture des messages ---------------------------------------------
    def on_input(self, hraw):
        size = UINT(0)
        hdr_size = ctypes.sizeof(RAWINPUTHEADER)
        user32.GetRawInputData(hraw, RID_INPUT, None, ctypes.byref(size), hdr_size)
        if not size.value:
            return
        buf = ctypes.create_string_buffer(size.value)
        r = user32.GetRawInputData(hraw, RID_INPUT, buf, ctypes.byref(size), hdr_size)
        if r == UINT(-1).value or r < hdr_size:
            return
        hdr = RAWINPUTHEADER.from_buffer_copy(buf, 0)
        col = self.cols.get(hdr.hDevice)
        if col is None:
            return  # pas un périphérique Bluetooth suivi : ignoré
        dev = self.devs.get(col.group_key)
        if dev is None:
            return
        t = time.perf_counter()
        items = []
        if hdr.dwType == RIM_TYPEHID:
            hh = RAWHIDHDR.from_buffer_copy(buf, hdr_size)
            data = buf.raw[hdr_size + 8: hdr_size + 8 + hh.dwSizeHid * hh.dwCount]
            for i in range(hh.dwCount):
                rep = data[i * hh.dwSizeHid:(i + 1) * hh.dwSizeHid]
                ev, raw = parse_hid_report(col, rep)
                items.append((ev, "HID %s : %s  [%s]" % (col.label, rep.hex(" "), ", ".join(raw))))
        elif hdr.dwType == RIM_TYPEMOUSE:
            ev, raw = parse_mouse(col, RAWMOUSE.from_buffer_copy(buf, hdr_size))
            items.append((ev, raw))
        elif hdr.dwType == RIM_TYPEKEYBOARD:
            ev, raw = parse_keyboard(RAWKEYBOARD.from_buffer_copy(buf, hdr_size))
            items.append((ev, raw))
        for ev, raw in items:
            emitted = dev.linux.filter(ev)
            for fn in self.listeners:
                fn(t, dev, col, ev, emitted, raw)

    def pump(self, until, idle=None):
        msg = wt.MSG()
        while not until():
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
                if msg.message == WM_INPUT:
                    self.on_input(ctypes.c_void_p(msg.lParam))
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            if self.zone and self.shown and not self.window_alive():
                raise KeyboardInterrupt
            self.rescan()
            if idle:
                idle(time.perf_counter())
            user32.MsgWaitForMultipleObjects(0, None, False, 20, QS_ALLINPUT)


# --------------------------------------------------------------------------
# Affichage des périphériques
# --------------------------------------------------------------------------
def describe_device(dev, idx=None):
    lines = []
    head = "[%d] " % idx if idx is not None else ""
    lines.append('%s"%s"   adresse BT : %s   VID 0x%04X  PID 0x%04X%s' % (
        head, dev.display_name, fmt_addr(dev.address), dev.vid, dev.pid,
        "" if dev.is_bt else "   (pas Bluetooth)"))
    for col in dev.collections:
        lines.append("    - %s  (page 0x%02X / usage 0x%02X)" % (col.label, col.page, col.usage))
        btns = []
        for c in col.bcaps:
            if c.IsRange:
                lo, hi = c.u.Range.UsageMin, c.u.Range.UsageMax
                if c.UsagePage == 0x09:
                    btns.append("boutons %d-%d" % (lo, hi))
                else:
                    btns.append("%s 0x%X-0x%X" % (USAGE_PAGE_NAMES.get(c.UsagePage, "page 0x%X" % c.UsagePage), lo, hi))
            else:
                btns.append(usage_name(c.UsagePage, c.u.NotRange.Usage))
        if btns:
            lines.append("        boutons : " + ", ".join(btns))
        vals = []
        for c in col.vcaps:
            u = c.u.Range.UsageMin if c.IsRange else c.u.NotRange.Usage
            vals.append("%s (%s, %d..%d)" % (usage_name(c.UsagePage, u),
                                             "absolu" if c.IsAbsolute else "relatif",
                                             c.LogicalMin, c.LogicalMax))
        if vals:
            lines.append("        valeurs : " + ", ".join(vals))
    return "\n".join(lines)


def cmd_list(args):
    cols = enumerate_devices(args.all)
    devs = group_devices(cols)
    if not devs:
        print("Aucun périphérique HID Bluetooth connecté.")
        print("Appairez la bague : Paramètres Windows > Bluetooth et appareils > Ajouter un appareil > Bluetooth,")
        print("puis relancez cette commande.")
        return 1
    print("Périphériques HID %sconnectés :\n" % ("" if args.all else "Bluetooth "))
    for i, dev in enumerate(devs.values(), 1):
        print(describe_device(dev, i))
        print()
    return 0


# --------------------------------------------------------------------------
# Moniteur
# --------------------------------------------------------------------------
class GestureSplitter:
    def __init__(self, gap):
        self.gap = gap
        self.current = None
        self.last = 0.0
        self.done = []

    def add(self, t, dev, raw_events, emitted, raw):
        if self.current is None or t - self.last > self.gap:
            self.flush(force=True)
            self.current = {"dev": dev, "t0": t, "raw": [], "events": [], "log": []}
        self.last = t
        g = self.current
        g["raw"].extend(raw_events)
        g["events"].extend(emitted)
        g["log"].append(("%.3f" % (t - g["t0"]), raw, [ev_str(*e) for e in emitted]))

    def flush(self, now=None, force=False):
        if self.current is None:
            return None
        if force or (now is not None and now - self.last > self.gap):
            g = self.current
            g["duration"] = self.last - g["t0"]
            self.current = None
            if g["raw"]:
                self.done.append(g)
                return g
        return None


def summarize(events):
    """Résumé d'un geste : départ -> arrivée pour X/Y, sommes relatives."""
    parts = []
    for code, nm in ((0, "X"), (1, "Y")):
        vals = [v for t, c, v in events if t == EV_ABS and c == code]
        if vals:
            parts.append("%s %d -> %d" % (nm, vals[0], vals[-1]))
    for code, nm in ((0, "dX"), (1, "dY"), (8, "molette")):
        vals = [v for t, c, v in events if t == EV_REL and c == code]
        if vals:
            parts.append("%s total %+d" % (nm, sum(vals)))
    keys = [ev_str(*e) for e in events if e[0] == EV_KEY and e[2] == 1]
    if keys:
        parts.append("appuis : " + ", ".join(k.split(" ")[1] for k in keys))
    return " | ".join(parts) if parts else "(aucun événement traduisible)"


def cmd_monitor(args):
    cap = Capture(args.all, args.verbose, zone=not args.no_zone,
                  title="Bague -> Kobo : moniteur")
    cap.create_window()
    cap.rescan(force=True)
    splitter = GestureSplitter(args.gap)
    log = []

    def on_event(t, dev, col, ev, emitted, raw):
        splitter.add(t, dev, ev, emitted, raw)
        stamp = t - cap.t0
        if args.verbose or not emitted:
            print("  %8.3f  %s" % (stamp, raw))
        for e in emitted:
            print("  %8.3f  [%s] Event: type %d (%s), code %d (%s), value %d" % (
                stamp, col.label, e[0], EV_NAMES.get(e[0], "?"), e[1], code_name(e[0], e[1]), e[2]))
        log.append({"t": round(stamp, 4), "device": dev.display_name, "collection": col.label,
                    "raw": raw, "linux": [list(e) for e in emitted]})

    def idle(now):
        g = splitter.flush(now)
        if g:
            print("  ----- geste n°%d : %d ms, %s" % (len(splitter.done), int(g["duration"] * 1000),
                                                    summarize(g["events"])))

    cap.listeners.append(on_event)
    if cap.devs:
        cap.show("Écoute de :\n" + "\n".join(describe_device(d) for d in cap.devs.values()) +
                 "\n\nUtilisez la bague. Fermez cette fenêtre ou Ctrl+C pour arrêter.")
    else:
        cap.show("En attente d'un périphérique Bluetooth...\n"
                 "Appairez/allumez la bague (Paramètres > Bluetooth).", reveal=False)
    known = set(cap.devs)
    try:
        def until():
            nonlocal known
            if set(cap.devs) != known:
                known = set(cap.devs)
                txt = "\n".join(describe_device(d) for d in cap.devs.values())
                cap.show("Périphérique détecté :\n" + txt +
                         "\n\nUtilisez la bague. Fermez cette fenêtre ou Ctrl+C pour arrêter.")
            return False
        end = time.perf_counter() + args.duree if args.duree else None
        cap.pump(lambda: until() or (end is not None and time.perf_counter() > end), idle)
    except KeyboardInterrupt:
        pass
    if log:
        os.makedirs(args.out, exist_ok=True)
        path = os.path.join(args.out, "moniteur_%s.json" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"devices": [device_json(d) for d in cap.devs.values()], "events": log}, f,
                      ensure_ascii=False, indent=1)
        print("\nJournal enregistré : %s" % os.path.abspath(path))
    return 0


def device_json(dev):
    return {
        "name": dev.name, "address": fmt_addr(dev.address), "vid": "0x%04X" % dev.vid,
        "pid": "0x%04X" % dev.pid, "bluetooth": dev.is_bt,
        "collections": [{"label": c.label, "page": c.page, "usage": c.usage,
                         "type": ["souris", "clavier", "hid"][c.rtype],
                         "path": c.path,
                         "buttons": [{"page": b.UsagePage, "report_id": b.ReportID,
                                      "range": [b.u.Range.UsageMin, b.u.Range.UsageMax] if b.IsRange
                                      else [b.u.NotRange.Usage]} for b in c.bcaps],
                         "values": [{"page": v.UsagePage, "report_id": v.ReportID,
                                     "usage": v.u.Range.UsageMin if v.IsRange else v.u.NotRange.Usage,
                                     "absolute": bool(v.IsAbsolute), "bits": v.BitSize,
                                     "logical": [v.LogicalMin, v.LogicalMax],
                                     "link_collection": v.LinkCollection} for v in c.vcaps]}
                        for c in dev.collections],
    }


# --------------------------------------------------------------------------
# Apprentissage
# --------------------------------------------------------------------------
def intra_gesture(raw_events):
    """Événements d'un geste tels que Linux les émettrait, en partant d'un état
    "relâché". Renvoie la liste [(type, code, valeur, premier_de_cet_axe)] et
    les dernières valeurs de chaque axe absolu."""
    keys, last, seq = {}, {}, []
    for t, c, v in raw_events:
        if t == EV_KEY:
            v = 1 if v else 0
            if keys.get(c, 0) == v:
                continue
            keys[c] = v
            seq.append((t, c, v, False))
        elif t == EV_ABS:
            if last.get(c) == v:
                continue
            first = c not in last
            last[c] = v
            seq.append((t, c, v, first))
        elif t == EV_REL and v != 0:
            seq.append((t, c, v, False))
    return seq, last


def find_trigger(mine, others, all_gestures):
    """Cherche un événement (type, code, valeur) qui apparaît exactement une
    fois dans chaque geste `mine` et jamais dans `others`."""
    last_values = {}
    for g in all_gestures:
        _, last = intra_gesture(g["raw"])
        for c, v in last.items():
            last_values.setdefault(c, set()).add(v)
    for c in last_values:
        last_values[c].add(0)

    per = [intra_gesture(g["raw"])[0] for g in mine]
    counts = [Counter((t, c, v) for t, c, v, _ in seq) for seq in per]
    firsts = set()
    for seq in per:
        firsts |= {(t, c, v) for t, c, v, f in seq if f}
    other_set = set()
    for g in others:
        other_set |= {(t, c, v) for t, c, v, _ in intra_gesture(g["raw"])[0]}

    common = None
    for cnt in counts:
        ok = {k for k, n in cnt.items() if n == 1}
        common = ok if common is None else common & ok
    common = (common or set()) - other_set
    risky = {k for k in common if k[0] == EV_ABS and k in firsts and k[2] in last_values.get(k[1], set())}
    common -= risky

    def score(k):
        t, c, v = k
        if t == EV_KEY:
            return (0 if v == 1 else 1, c)
        if t == EV_ABS:
            # position moyenne dans le geste : on préfère le milieu du glissement
            pos = []
            for seq in per:
                idx = [i for i, e in enumerate(seq) if e[:3] == k]
                if idx:
                    pos.append(abs(idx[0] / max(len(seq) - 1, 1) - 0.5))
            return (2 + (1 if k in firsts else 0), sum(pos) / max(len(pos), 1), c)
        return (5, c)

    ranked = sorted(common, key=score)
    return ranked


def wait_gestures(cap, splitter, dev_filter, count, prompt, label):
    got = []
    state = {"n": 0}

    def refresh():
        cap.show("%s\n\n%s : %d / %d" % (prompt, label, state["n"], count))

    refresh()

    def idle(now):
        g = splitter.flush(now)
        if g and (dev_filter is None or g["dev"] is dev_filter[0]):
            got.append(g)
            state["n"] = len(got)
            print("   geste %d : %d ms, %s" % (len(got), int(g["duration"] * 1000), summarize(g["events"])))
            refresh()

    cap.pump(lambda: len(got) >= count, idle)
    return got


def safe_filename(name):
    return bool(name) and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name) and not name.endswith((" ", "."))


def cmd_learn(args):
    cap = Capture(args.all, args.verbose, zone=not args.no_zone,
                  title="Bague -> Kobo : apprentissage")
    cap.create_window()
    cap.rescan(force=True)
    splitter = GestureSplitter(args.gap)
    cap.listeners.append(lambda t, dev, col, ev, emitted, raw: splitter.add(t, dev, ev, emitted, raw))

    try:
        if not cap.devs:
            cap.show("Aucune bague Bluetooth détectée.\n\n"
                     "Appairez-la : Paramètres Windows > Bluetooth et appareils\n"
                     "> Ajouter un appareil > Bluetooth.\nJ'attends qu'elle apparaisse...", reveal=False)
            cap.pump(lambda: bool(cap.devs))
        time.sleep(0.5)
        cap.rescan(force=True)

        dev_filter = None
        if len(cap.devs) > 1:
            cap.show("Plusieurs périphériques Bluetooth sont connectés.\n\n"
                     "Utilisez UNE fois la bague (n'importe quel geste)\npour que je la reconnaisse.")
            first = wait_gestures(cap, splitter, None, 1, "Utilisez une fois la bague.", "Détection")
            dev_filter = [first[0]["dev"]]
            splitter.done.clear()
        dev = dev_filter[0] if dev_filter else list(cap.devs.values())[0]
        print("\nBague utilisée :\n" + describe_device(dev) + "\n")

        n = args.count
        nxt = wait_gestures(
            cap, splitter, dev_filter, n,
            'Bague : "%s"\n\nÉTAPE 1/2 : faites le geste ou le bouton\nque vous voulez pour PAGE SUIVANTE,\n'
            "%d fois, en attendant ~1 seconde entre chaque." % (dev.display_name, n),
            "PAGE SUIVANTE")
        prv = wait_gestures(
            cap, splitter, dev_filter, n,
            'Bague : "%s"\n\nÉTAPE 2/2 : faites le geste ou le bouton\nque vous voulez pour PAGE PRÉCÉDENTE,\n'
            "%d fois, en attendant ~1 seconde entre chaque." % (dev.display_name, n),
            "PAGE PRÉCÉDENTE")
    except KeyboardInterrupt:
        print("\nInterrompu.")
        return 1

    dev_info = {"name": dev.name, "address": dev.address, "xy_range": xy_range_of(dev)}
    os.makedirs(args.out, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    capture_path = os.path.join(args.out, "capture_%s.json" % stamp)
    with open(capture_path, "w", encoding="utf-8") as f:
        json.dump({
            "device": device_json(dev),
            "xy_range": dev_info["xy_range"],
            "gap_s": args.gap,
            "next": [{"duration_ms": int(g["duration"] * 1000), "raw_linux": g["raw"], "log": g["log"]} for g in nxt],
            "prev": [{"duration_ms": int(g["duration"] * 1000), "raw_linux": g["raw"], "log": g["log"]} for g in prv],
        }, f, ensure_ascii=False, indent=1)

    result = analyse_and_write(dev_info, nxt, prv, args.out)
    print("\nCapture complète enregistrée : %s" % os.path.abspath(capture_path))
    cap.show(result + "\n\n(Vous pouvez fermer cette fenêtre.)")
    try:
        cap.pump(lambda: False)
    except KeyboardInterrupt:
        pass
    return 0


CONTACT_KEYS = (K["BTN_TOUCH"], K["BTN_TOOL_PEN"], K["BTN_TOOL_FINGER"], K["BTN_LEFT"])
SWIPE_NAMES = ("LEFT", "RIGHT", "UP", "DOWN", "TAP")


def xy_range_of(dev):
    """Plus grande plage logique des axes X/Y absolus (sert au seuil)."""
    rng = 0
    for col in dev.collections:
        for c in col.vcaps:
            u = c.u.Range.UsageMin if c.IsRange else c.u.NotRange.Usage
            if c.UsagePage == 0x01 and u in (0x30, 0x31) and c.IsAbsolute:
                rng = max(rng, c.LogicalMax - c.LogicalMin)
    return rng


def swipe_of(raw_events, threshold):
    """Sens d'un geste, comme le calcule le plugin : position au début
    du contact -> position au relâchement (+ mouvements relatifs)."""
    cur = {0: None, 1: None}
    start = None
    rel = [0, 0]
    held = set()
    result = None
    for t, c, v in raw_events:
        if t == EV_ABS and c in (0, 1):
            cur[c] = v
            if start is not None and start[c] is None:
                start[c] = v
        elif t == EV_REL and c in (0, 1) and held:
            rel[c] += v
        elif t == EV_KEY and c in CONTACT_KEYS:
            if v and not held:
                start = {0: cur[0], 1: cur[1]}
                rel = [0, 0]
            if v:
                held.add(c)
            else:
                held.discard(c)
                if not held and start is not None:
                    dx = ((cur[0] or 0) - (start[0] if start[0] is not None else (cur[0] or 0))) + rel[0]
                    dy = ((cur[1] or 0) - (start[1] if start[1] is not None else (cur[1] or 0))) + rel[1]
                    if abs(dx) < threshold and abs(dy) < threshold:
                        result = "TAP"
                    elif abs(dx) >= abs(dy):
                        result = "LEFT" if dx < 0 else "RIGHT"
                    else:
                        result = "UP" if dy < 0 else "DOWN"
                    start = None
    return result


def analyse_and_write(dev_info, nxt, prv, out):
    """Cherche la meilleure configuration et écrit le fichier .btpt.
    Renvoie le texte de résultat."""
    all_g = nxt + prv
    t_next = find_trigger(nxt, prv, all_g)
    t_prev = find_trigger(prv, nxt, all_g)
    rng = dev_info.get("xy_range") or 0
    threshold = rng // 20 if rng > 20 else 10
    s_next = [swipe_of(g["raw"], threshold) for g in nxt]
    s_prev = [swipe_of(g["raw"], threshold) for g in prv]

    print("\n=== Exemple de geste PAGE SUIVANTE (événements Linux) ===")
    for e in intra_gesture(nxt[0]["raw"])[0]:
        print("   " + ev_str(*e[:3]))
    print("=== Exemple de geste PAGE PRÉCÉDENTE ===")
    for e in intra_gesture(prv[0]["raw"])[0]:
        print("   " + ev_str(*e[:3]))
    print("\nSens des glissements : suivante = %s | précédente = %s" % (s_next, s_prev))

    swipe_ok = (len(set(s_next)) == 1 and len(set(s_prev)) == 1 and None not in s_next + s_prev
                and s_next[0] != s_prev[0])
    if t_next and t_prev:
        lines = ["nextPage " + ev_str(*t_next[0]), "prevPage " + ev_str(*t_prev[0])]
        kind = ("Configuration par événements exacts : elle marche avec kobo-btpt\n"
                "d'origine comme avec la version modifiée.")
    elif swipe_ok:
        lines = ["nextPage SWIPE %s" % s_next[0], "prevPage SWIPE %s" % s_prev[0]]
        kind = ("Les deux gestes passent par les mêmes positions : configuration par\n"
                "SENS DU GLISSEMENT, qui nécessite kobo-scroll-ring.")
    else:
        msg = ("Je n'ai trouvé ni événement unique ni sens de glissement distinct.\n"
               "Relancez avec : python ring_sniffer.py monitor  et envoyez-moi le journal.")
        print("\n" + msg)
        return msg

    name, address = dev_info.get("name", ""), dev_info.get("address", "")
    fname = name if safe_filename(name) else address.replace(":", "")
    fname = fname or "NOM_DE_LA_BAGUE"
    out_dir = os.path.join(out, ".btpt")
    os.makedirs(out_dir, exist_ok=True)
    cfg_path = os.path.join(out_dir, fname)
    with open(cfg_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    result = ("Configuration trouvée !\n\n" + "\n".join(lines) + "\n\n" + kind +
              "\n\nFichier : %s" % os.path.abspath(cfg_path))
    print("\n" + result)
    addr = address.replace(":", "")
    if addr and fname != addr:
        print("(Si la Kobo affiche un autre nom, renommez le fichier en %s : l'adresse Bluetooth"
              " fonctionne aussi.)" % addr)
    return result


def cmd_analyse(args):
    if not args.capture:
        print("Indiquez le fichier : python ring_sniffer.py analyse --capture sortie\\capture_XXXX.json")
        return 1
    with open(args.capture, encoding="utf-8") as f:
        cap = json.load(f)
    d = cap["device"]
    rng = cap.get("xy_range")
    if rng is None:
        rng = 0
        for col in d.get("collections", []):
            for v in col.get("values", []):
                if v["page"] == 1 and v["usage"] in (0x30, 0x31) and v["absolute"]:
                    rng = max(rng, v["logical"][1] - v["logical"][0])
    dev_info = {"name": d.get("name", ""), "address": d.get("address", "").replace("?", ""), "xy_range": rng}
    conv = lambda gs: [{"raw": [tuple(e) for e in g["raw_linux"]]} for g in gs]
    analyse_and_write(dev_info, conv(cap["next"]), conv(cap["prev"]), args.out)
    return 0


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Identifie une bague Bluetooth et génère sa config kobo-scroll-ring.")
    ap.add_argument("mode", nargs="?", default="learn", choices=["list", "monitor", "learn", "analyse"])
    ap.add_argument("--all", action="store_true", help="inclure aussi les périphériques non Bluetooth (USB...)")
    ap.add_argument("--count", type=int, default=5, help="nombre de gestes à enregistrer par sens (défaut 5)")
    ap.add_argument("--gap", type=float, default=0.45,
                    help="silence (s) qui sépare deux gestes (défaut 0.45)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sortie"),
                    help="dossier de sortie")
    ap.add_argument("--no-zone", action="store_true",
                    help="ne pas ouvrir la fenêtre plein écran qui absorbe les clics de la bague")
    ap.add_argument("--capture", help="analyse : fichier capture_*.json à réanalyser")
    ap.add_argument("--duree", type=float, default=0, help="moniteur : arrêter après N secondes")
    ap.add_argument("-v", "--verbose", action="store_true", help="afficher les rapports HID bruts")
    args = ap.parse_args()
    args.out = os.path.normpath(args.out)
    return {"list": cmd_list, "monitor": cmd_monitor, "learn": cmd_learn, "analyse": cmd_analyse}[args.mode](args)


if __name__ == "__main__":
    sys.exit(main())
