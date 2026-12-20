# kobo-scroll-ring

[![build](https://github.com/Policy56/kobo-scroll-ring/actions/workflows/build.yml/badge.svg)](https://github.com/Policy56/kobo-scroll-ring/actions/workflows/build.yml)

**Turn the pages of a Kobo e-reader with a cheap Bluetooth "TikTok" scroll
ring**, such as the J06.

*[Version française](README.fr.md)*

These rings don't send keys. They pretend to be a touch screen and swipe a
virtual finger across it. A stock Kobo ignores that: it only turns pages with
arrow keys (Bluetooth keyboards, the Kobo Remote). The
[kobo-btpt](https://github.com/tsowell/kobo-btpt) plugin can map Bluetooth
events to page turns, but only by exact values, so it can't tell two swipes
apart when they cross the same positions.

kobo-scroll-ring is kobo-btpt with **swipe detection**: it follows each contact
from start to end and works out its direction (left, right, up, down, or a
tap). Existing kobo-btpt configs keep working.

![The PC simulator: a fake Kobo page that turns with the ring, using the same detection and config as the plugin](docs/simulator.png)

*The Windows simulator (`tools/kobo_simulator.py`) lets you try a ring and its
config before touching the Kobo.*

## Contents

- [Compatibility](#compatibility)
- [Install](#install)
- [Is it safe?](#is-it-safe)
- [Configuration](#configuration)
- [Another ring or remote](#another-ring-or-remote)
- [Troubleshooting](#troubleshooting)
- [Uninstall](#uninstall)
- [Building from source](#building-from-source)
- [The J06 ring](#the-j06-ring)
- [Credits and license](#credits-and-license)

## Compatibility

| | |
|---|---|
| **Tested** | J06 scroll ring on a Kobo Clara (2E / BW / Colour family) |
| **Kobo** | Should work on every Kobo with Bluetooth (Libra 2, Sage, Elipsa, Clara 2E, Clara BW, Clara Colour, Libra Colour...), like kobo-btpt |
| **Rings and remotes** | J06 config included, plus the kobo-btpt examples (8BitDo Zero 2 and Micro, CheerTok Air, D01, D01 Pro, D02, LIFT, Kinmates T01). Other touch-style rings should work with `SWIPE` lines: see [Another ring or remote](#another-ring-or-remote) |

Tried it with another device? Please [share your config](https://github.com/Policy56/kobo-scroll-ring/issues/new?template=new-device.md),
working or not.

## Install

### J06 ring

1. **Unpair the ring from your phone or PC.** A Bluetooth ring connects to one
   device at a time; if another one keeps it, the Kobo won't see it.
2. Download `kobo-scroll-ring-J06-<version>.zip` from the
   [latest release](https://github.com/Policy56/kobo-scroll-ring/releases/latest) and unzip it.
3. Connect the Kobo by USB and tap **Connect** on its screen.
4. Copy the `.kobo` and `.btpt` folders to the root of the `KOBOeReader` drive
   (merge with the existing `.kobo` folder). Folders starting with a dot are
   hidden: on Windows, *View > Show > Hidden items*; on macOS, *Cmd+Shift+.*
   in Finder.
5. Eject the Kobo. It installs the update and restarts.
6. On the Kobo: *Settings > Bluetooth connection*, turn Bluetooth on and pair
   **J06**.
7. Open a book: **Down** button = next page, **Up** button = previous page.
   The ring's swipe gestures work too (left = next, right = previous).

### Any other device

Copy `KoboRoot.tgz` from the [latest release](https://github.com/Policy56/kobo-scroll-ring/releases/latest) into the
`.kobo` folder of the Kobo, eject it, then add a config file for your device in
the `.btpt` folder (created at the root of the Kobo after the install). See
[Configuration](#configuration).

## Is it safe?

There is no realistic way to brick the Kobo with it:

- `KoboRoot.tgz` is the update mechanism Kobo uses itself. This one adds a
  single file, `/usr/local/Kobo/imageformats/libbtpt.so`, and replaces nothing
  of the stock system (it replaces kobo-btpt if you had it).
- The plugin is built on [NickelHook](https://github.com/pgaskin/NickelHook):
  if your firmware lacks something it needs, it stops cleanly without doing
  anything, and if the reading app crashes while the plugin loads, the plugin
  disables itself at the next start.
- If something goes wrong when you use the ring (frozen screen, restart), turn
  Bluetooth off on the Kobo, then [uninstall](#uninstall) the plugin over USB.
- As a last resort, a factory reset reinstalls the system from the Kobo's
  recovery partition.

Before installing, it doesn't hurt to back up the `KOBOeReader` drive, or at
least `.kobo/KoboReader.sqlite` (reading progress and annotations).

## Configuration

Each device gets a text file in `.btpt` on the Kobo, named **exactly** like the
device in the Kobo's Bluetooth menu, with no extension (`J06`, not `J06.txt`).
A file named after the Bluetooth address without colons (`11223344FFEE`) takes
precedence over the name, to set up one device differently.

One mapping per line. Blank lines and lines starting with `#` are ignored, and
an invalid line is skipped (and logged) without disabling the rest.

```
# J06 scroll ring
nextPage SWIPE LEFT
prevPage SWIPE RIGHT
nextPage SWIPE UP
prevPage SWIPE DOWN
```

| Line | Meaning |
|---|---|
| `METHOD SWIPE DIRECTION` | Run METHOD when a contact ends after moving `LEFT`, `RIGHT`, `UP` or `DOWN`, or `TAP` when it hardly moved |
| `METHOD TYPE CODE VALUE` | Run METHOD on this exact Linux input event (the kobo-btpt format), for example `nextPage EV_KEY KEY_VOLUMEDOWN 1` |
| `SWIPE_THRESHOLD N` | Minimum distance of a swipe, in device units. Default: 5% of the device's X/Y range, or 10 |

`METHOD` is `nextPage`, `prevPage`, `nextChapter` or `prevChapter`. Event
types and codes can be numbers (decimal, octal or hex) or names from
[`linux/input-event-codes.h`](https://www.kernel.org/doc/html/latest/input/event-codes.html).

After editing a file, turn Bluetooth off and on again on the Kobo (or restart
it).

<details>
<summary>How swipes are detected</summary>

A contact starts when one of `BTN_TOUCH`, `BTN_TOOL_PEN`, `BTN_TOOL_FINGER` or
`BTN_LEFT` goes down and ends when all of them are up. Its position comes from
`ABS_X`/`ABS_Y` (or `ABS_MT_POSITION_X`/`Y`) and from `REL_X`/`REL_Y`. The
direction is the larger of the X and Y moves between the first frame of the
contact and the last frame while it is still held: the release frame itself is
ignored, because some rings move the "finger" while lifting it (the J06 jumps
to Y=0 when its OK button is released, which would otherwise turn a tap into a
swipe up).

All the input devices of a Bluetooth device are watched, and a file named
after the bare name also matches the names the kernel gives to its parts
(`J06 Consumer Control`, `J06 Mouse`...).

</details>

## Another ring or remote

You need to know what the device sends. On Windows, the two tools in `tools/`
do it for you (Python 3.8+, standard library only; their interface is in
French). Pair the device with the PC first, then from the repository folder:

| Command | What it does |
|---|---|
| `python tools\ring_sniffer.py list` | Lists the connected Bluetooth HID devices |
| `python tools\ring_sniffer.py monitor` | Shows live what each button sends, translated into Linux events as the Kobo will see them |
| `python tools\ring_sniffer.py learn` | Wizard: do your "next page" gesture 5 times, then "previous page" 5 times; it writes a ready-to-use config to `sortie/.btpt/<name>` |
| `python tools\kobo_simulator.py --btpt sortie\.btpt` | Fake Kobo page that turns with the device, using the plugin's detection and your config (reloaded when you save it) |

Only Bluetooth devices are listened to: the PC's own keyboard is never
recorded. A touch-style ring also taps on the PC screen, so the tools open a
full-screen window to catch those taps.

`kobo_simulator.py` reads `examples/` by default, and `--btpt E:\.btpt` (the
Kobo's drive letter) tests the very file on the Kobo. On Linux, `evtest`
shows the events.

When it works, please send the config (pull request in `examples/`, or an
[issue](https://github.com/Policy56/kobo-scroll-ring/issues/new?template=new-device.md)), so others can use it.

## Troubleshooting

| Problem | What to check |
|---|---|
| The Kobo doesn't find the ring | Unpair it from every phone and PC; restart the ring |
| Paired, but pages don't turn | The file name must match the name in the Kobo's Bluetooth menu exactly, with no hidden `.txt` (Windows hides extensions). Or name it after the address. Then turn Bluetooth off and on |
| Pages turn the wrong way | Swap `LEFT`/`RIGHT` or `UP`/`DOWN` in the config |
| A button also turns the page when it shouldn't | Remove its line (for example the `TAP` line) |
| Short swipes are ignored, or taps turn pages | Set `SWIPE_THRESHOLD` (in device units: the J06 uses 0 to 1000) |

## Uninstall

Create an empty file named `uninstall` in the `.btpt` folder and restart the
Kobo. The plugin removes itself; delete the `.btpt` folder afterwards if you
like.

## Building from source

Every push is built and tested by [GitHub Actions](https://github.com/Policy56/kobo-scroll-ring/actions); pushing a
`v*` tag publishes a release. To build yourself, you need the
[NickelTC](https://github.com/pgaskin/NickelTC) toolchain, which comes as a
Docker image:

```sh
git clone --recursive https://github.com/Policy56/kobo-scroll-ring
cd kobo-scroll-ring
docker run --rm -v "$PWD:/src" ghcr.io/pgaskin/nickeltc:1 bash /src/scripts/build.sh
```

The output goes to `dist/`: `KoboRoot.tgz`, the J06 zip and `SHA256SUMS.txt`.

On Windows without Docker Desktop running all the time, the image can be
imported once as a WSL distribution named `nickeltc`, then
`scripts\build_wsl.ps1` builds from PowerShell:

```powershell
docker create --name nickeltc ghcr.io/pgaskin/nickeltc:1 sh
docker export nickeltc -o nickeltc.tar
wsl --import nickeltc C:\WSL\nickeltc nickeltc.tar
powershell -ExecutionPolicy Bypass -File scripts\build_wsl.ps1
```

**Tests** (Linux or WSL, with `g++` and `python3`): `sh test/run_tests.sh`
replays real J06 captures (`test/fixtures/j06.json`) through the plugin's C++
tracker, extracted from the sources, and through its Python port used by the
simulator. Both must find the expected direction for every gesture.

| Path | Contents |
|---|---|
| `src/` | The plugin (C++/Qt 5.2, NickelHook) |
| `NickelHook/` | Git submodule |
| `examples/` | Device configs, named like the devices |
| `tools/` | Windows tools: `ring_sniffer.py`, `kobo_simulator.py`, `swipe_tracker.py` |
| `test/` | Host tests and J06 captures |
| `scripts/` | Build and packaging |

## The J06 ring

What this ring sends, for anyone working on similar devices:

- Bluetooth LE HID, named `J06`. It claims to be an Apple aluminium keyboard
  (USB IDs `05AC:022C`) but only uses a digitizer collection: report ID 1 with
  In Range, Tip Switch, Contact ID and X/Y from 0 to 1000.
- Its other services (`AE30`, `AE40`) are proprietary, probably for the
  vendor's firmware updates. The firmware is closed: changing it to send
  arrow keys is not realistic.

| Action | Sends | Direction |
|---|---|---|
| Swipe gesture "next" | X 400 → 100 | left |
| Swipe gesture "previous" | X 200 → 400 | right |
| Down button | Y 800 → 0 | up |
| Up button | Y 200 → 999 | down |
| OK button | a touch at Y 450, released at Y 0 | tap |

The captured reports are in [`test/fixtures/j06.json`](test/fixtures/j06.json).

## Credits and license

- [kobo-btpt](https://github.com/tsowell/kobo-btpt) by Thomas Sowell: the
  plugin this project extends.
- [NickelHook](https://github.com/pgaskin/NickelHook) and
  [NickelTC](https://github.com/pgaskin/NickelTC) by Patrick Gaskin.

MIT license, see [LICENSE](LICENSE). Not affiliated with Kobo or Rakuten.
