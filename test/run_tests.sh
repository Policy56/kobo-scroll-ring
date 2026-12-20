#!/bin/sh
# Host tests of the swipe detection (no Kobo needed): replays real J06
# captures through the plugin's C++ SwipeTracker and through its Python port
# used by the Kobo simulator. Needs a Linux g++ and python3.
#
#   sh test/run_tests.sh
set -e
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
TMP="${TMPDIR:-/tmp}"

"$PY" make_events.py

# The tracker is compiled exactly as it is in the plugin: extracted from the
# sources instead of copied, so the test cannot drift from the real code.
{
  echo '#include <time.h>'
  sed -n '/^enum SwipeDirection/,/^class Device/p' ../src/btpt.h | sed '$d'
  sed -n '/^static unsigned contactBit/,/^static bool openConfig/p' ../src/btpt.cc | sed '$d'
} > swipe_extract.h
g++ -std=gnu++11 -Wall -Wextra -Werror -o "$TMP/test_swipe" test_swipe.cc

fail=0
for f in events_*.txt; do
  echo "== $f (C++)"
  "$TMP/test_swipe" "$f" || fail=1
done
"$PY" test_swipe.py events_*.txt || fail=1

if [ "$fail" -ne 0 ]; then
  echo "FAILED"
  exit 1
fi
echo "All tests passed."
