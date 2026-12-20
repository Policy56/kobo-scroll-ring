#!/usr/bin/env python3
"""
Make the release files from a built dist/KoboRoot.tgz:

  kobo-scroll-ring-J06-<version>.zip  ready to copy to the root of a Kobo
                                      (.kobo/KoboRoot.tgz + .btpt/J06)
  SHA256SUMS.txt
  release-notes.md                    used by the GitHub release

    python3 scripts/package.py [dist_dir] [version]
"""
import hashlib
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "https://github.com/Policy56/kobo-scroll-ring"

INSTALL = """kobo-scroll-ring {version} - J06 scroll ring
{repo}

EN - Copy the two folders .kobo and .btpt to the root of the Kobo
     (the KOBOeReader drive), eject it, let it update and restart, then
     pair the ring in Settings > Bluetooth connection.
     Down button = next page, Up button = previous page.
     Unpair the ring from your PC/phone first: it connects to one device
     at a time.

FR - Copiez les deux dossiers .kobo et .btpt a la racine de la Kobo
     (lecteur KOBOeReader), ejectez-la, laissez-la se mettre a jour et
     redemarrer, puis associez la bague dans Parametres > Connexion
     Bluetooth. Bouton Bas = page suivante, Haut = page precedente.
     Retirez d'abord la bague du PC ou du telephone : elle ne se connecte
     qu'a un appareil a la fois.

Uninstall / desinstaller: create an empty file named "uninstall" in .btpt
and restart the Kobo.
"""

NOTES = """Swipe-aware Bluetooth page turner for Kobo e-readers: makes "TikTok"
scroll rings such as the **J06** turn pages.

### Install

- **J06 ring**: download `{zip}`, unzip it and copy the `.kobo` and `.btpt`
  folders to the root of the Kobo (the `KOBOeReader` drive). Eject, let the
  Kobo update and restart, then pair the ring in *Settings > Bluetooth
  connection*.
- **Any other ring or remote**: copy `KoboRoot.tgz` into the `.kobo` folder
  and write a config for your device in `.btpt` (see the
  [README]({repo}#configuration); `tools/ring_sniffer.py` can write it for you).

Replaces kobo-btpt if it is installed: existing `.btpt` configs keep working.
Installation guide in French: [README.fr.md]({repo}/blob/main/README.fr.md).

### SHA-256

```
{sums}
```
"""


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def main():
    dist = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dist")
    version = sys.argv[2] if len(sys.argv) > 2 else "dev"
    tgz = os.path.join(dist, "KoboRoot.tgz")
    if not os.path.isfile(tgz):
        sys.exit("missing %s: build first" % tgz)

    zip_name = "kobo-scroll-ring-J06-%s.zip" % version
    zip_path = os.path.join(dist, zip_name)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(tgz, ".kobo/KoboRoot.tgz")
        z.write(os.path.join(ROOT, "examples", "J06"), ".btpt/J06")
        z.writestr("README.txt", INSTALL.format(version=version, repo=REPO))

    files = [tgz, zip_path]
    sums = "\n".join("%s  %s" % (sha256(p), os.path.basename(p)) for p in files)
    with open(os.path.join(dist, "SHA256SUMS.txt"), "w", newline="\n") as f:
        f.write(sums + "\n")
    with open(os.path.join(dist, "release-notes.md"), "w", newline="\n") as f:
        f.write(NOTES.format(zip=zip_name, repo=REPO, sums=sums))
    print(sums)


if __name__ == "__main__":
    main()
