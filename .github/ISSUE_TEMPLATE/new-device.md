---
name: New ring or remote
about: Share a working config, or get help with a device that does not work yet
title: "Device: <Bluetooth name>"
labels: device
---

**Device**: name shown in the Kobo Bluetooth menu, and where it was bought
(link) if you know.

**Kobo model and firmware** (Settings > Device information):

**What happens**: does the Kobo pair with it? Do pages turn?

**Config file** (`.btpt/<name>`):

```
paste it here
```

**What the device sends**: on Windows, run `python tools\ring_sniffer.py monitor`,
press each button once and paste the output (remove the Bluetooth address
if you prefer). On Linux, `evtest` gives the same information.

```
paste it here
```
