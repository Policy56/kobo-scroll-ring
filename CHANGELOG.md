# Changelog

## v1.0.0 (2026-12-20)

First release, based on [kobo-btpt](https://github.com/tsowell/kobo-btpt)
(main branch after v0.0.2).

### Added

- Swipe detection: `METHOD SWIPE LEFT|RIGHT|UP|DOWN|TAP` config lines, with
  `SWIPE_THRESHOLD N` (default: 5% of the device's X/Y range). The release
  frame of a contact is ignored, so rings that move the "finger" while lifting
  it still give a tap.
- Config files accept blank lines and `#` comments; an invalid line is skipped
  and logged instead of disabling the whole file.
- Every input device of a Bluetooth device is handled, and a file named after
  the bare name also matches kernel-suffixed names (`J06 Consumer Control`...).
- J06 scroll ring config.
- Windows tools: `ring_sniffer.py` (identify a device and write its config)
  and `kobo_simulator.py` (try a device and its config on a fake Kobo page).
- Host tests replaying real J06 captures through the C++ and Python trackers,
  and GitHub Actions builds and releases.

### Fixed

- All pending input events are read at once, and file descriptors are closed
  when a device goes away.
- The method name passed to the reading view no longer points to a destroyed
  temporary string.
