// Host test of SwipeTracker: run_tests.sh extracts the code unchanged from
// src/btpt.h and src/btpt.cc into swipe_extract.h, then this program replays
// an events_*.txt file through it and checks every detected direction.
#include <linux/input.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "swipe_extract.h"

int main(int argc, char **argv)
{
	if (argc < 2) return 2;
	FILE *f = fopen(argv[1], "r");
	if (!f) return 2;
	static const char *names[] = { "LEFT", "RIGHT", "UP", "DOWN", "TAP" };
	char line[256], label[64] = "";
	int ok = 0, bad = 0;
	SwipeTracker t;
	t.autoThreshold = 50; /* 5% of the J06's 0..1000 range */
	while (fgets(line, sizeof(line), f)) {
		if (line[0] == '#') { sscanf(line, "# %63s", label); continue; }
		int ty, co, va;
		if (sscanf(line, "%d %d %d", &ty, &co, &va) != 3) continue;
		struct input_event e;
		memset(&e, 0, sizeof(e));
		e.type = ty; e.code = co; e.value = va;
		SwipeDirection d = t.feed(e);
		if (d != SWIPE_NONE) {
			int good = strcmp(names[d], label) == 0;
			printf("  %-5s -> %-5s dx=%-5ld dy=%-5ld %s\n", label, names[d],
			       t.lastDx, t.lastDy, good ? "ok" : "ERROR");
			good ? ok++ : bad++;
		}
	}
	fclose(f);
	printf("  => %d ok, %d error(s)\n", ok, bad);
	return (bad || !ok) ? 1 : 0;
}
