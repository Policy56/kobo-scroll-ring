include NickelHook/NickelHook.mk

override LIBRARY  := libbtpt.so
override SOURCES  += src/btpt.cc src/eventcodes.cc
override CFLAGS   += -Wall -Wextra -Werror
override CXXFLAGS += -Wall -Wextra -Werror -Wno-missing-field-initializers
override LDFLAGS  += -lQt5Core
override PKGCONF  += Qt5Widgets

# NickelTC ships kernel headers older than <linux/input-event-codes.h>, so the
# event code names are taken from the build host's copy of that header.
override CPPFLAGS += -Isrc/compat

override MOCS += src/btpt.h

override GENERATED += src/eventcodes_init.h src/compat/linux/input-event-codes.h

src/eventcodes.cc: src/eventcodes_init.h src/compat/linux/input-event-codes.h

src/compat/linux/input-event-codes.h: /usr/include/linux/input-event-codes.h
	mkdir -p $(dir $@)
	cp $< $@

src/eventcodes_init.h:
	sed '/^ *#define *[A-Za-z]/!d; s/^ *#define \([A-Za-z0-9_]*\).*/MAP(\1);/;' \
		< /usr/include/linux/input-event-codes.h > $@

include NickelHook/NickelHook.mk
