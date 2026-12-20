# kobo-scroll-ring

[![build](https://github.com/Policy56/kobo-scroll-ring/actions/workflows/build.yml/badge.svg)](https://github.com/Policy56/kobo-scroll-ring/actions/workflows/build.yml)

**Tourner les pages d'une liseuse Kobo avec une bague Bluetooth « TikTok »**
(scroll ring) bon marché, comme la J06.

*[English version](README.md)*

Ces bagues n'envoient pas de touches : elles se font passer pour un écran
tactile et y font glisser un doigt virtuel. Une Kobo d'origine ignore ces
gestes. Elle ne tourne les pages qu'avec les touches fléchées d'un clavier
Bluetooth ou avec la Kobo Remote. Le plugin
[kobo-btpt](https://github.com/tsowell/kobo-btpt) associe des événements
Bluetooth aux pages, mais seulement par valeurs exactes. Il ne distingue donc
pas deux glissements qui passent par les mêmes positions.

kobo-scroll-ring, c'est kobo-btpt avec la **détection des glissements** : il
suit chaque contact du début à la fin et en déduit le sens (gauche, droite,
haut, bas, ou un simple appui). Les configurations de kobo-btpt continuent de
fonctionner.

![Le simulateur sur PC : une fausse page de Kobo qui tourne avec la bague, avec la même détection et la même config que le plugin](docs/simulator.png)

*Le simulateur Windows (`tools/kobo_simulator.py`) permet d'essayer une bague
et sa config avant de toucher à la Kobo.*

## Sommaire

- [Compatibilité](#compatibilité)
- [Installation](#installation)
- [Y a-t-il un risque ?](#y-a-t-il-un-risque-)
- [Configuration](#configuration)
- [Une autre bague ou télécommande](#une-autre-bague-ou-télécommande)
- [En cas de problème](#en-cas-de-problème)
- [Désinstaller](#désinstaller)
- [Compiler](#compiler)
- [La bague J06](#la-bague-j06)
- [Crédits et licence](#crédits-et-licence)

## Compatibilité

| | |
|---|---|
| **Testé** | Bague J06 sur une Kobo Clara (famille 2E / BW / Colour) |
| **Kobo** | Devrait fonctionner sur toutes les Kobo avec Bluetooth (Libra 2, Sage, Elipsa, Clara 2E, Clara BW, Clara Colour, Libra Colour…), comme kobo-btpt |
| **Bagues et télécommandes** | Config J06 incluse, plus les exemples de kobo-btpt (8BitDo Zero 2 et Micro, CheerTok Air, D01, D01 Pro, D02, LIFT, Kinmates T01). Les autres bagues de type tactile devraient fonctionner avec des lignes `SWIPE` : voir [Une autre bague ou télécommande](#une-autre-bague-ou-télécommande) |

Essayé avec un autre appareil ?
[Partage ta config](https://github.com/Policy56/kobo-scroll-ring/issues/new?template=new-device.md),
que ça marche ou non.

## Installation

### Bague J06

1. **Retire la bague de ton téléphone ou de ton PC** (sous Windows :
   *Paramètres > Bluetooth et appareils > J06 > Supprimer l'appareil*). Une
   bague ne se connecte qu'à un appareil à la fois : si un autre la garde, la
   Kobo ne la verra pas.
2. Télécharge `kobo-scroll-ring-J06-<version>.zip` dans la
   [dernière version](https://github.com/Policy56/kobo-scroll-ring/releases/latest)
   et décompresse-le.
3. Branche la Kobo en USB et appuie sur **Connecter** sur la liseuse.
4. Copie les dossiers `.kobo` et `.btpt` à la racine du lecteur `KOBOeReader`
   (fusionne avec le dossier `.kobo` existant). Les dossiers qui commencent par
   un point sont masqués : sous Windows, *Affichage > Afficher > Éléments
   masqués* ; sous macOS, *Cmd+Maj+.* dans le Finder.
5. Éjecte la Kobo. Elle installe la mise à jour puis redémarre.
6. Sur la Kobo : *Paramètres > Connexion Bluetooth*, active le Bluetooth et
   associe **J06**.
7. Ouvre un livre : bouton **Bas** = page suivante, bouton **Haut** = page
   précédente. Les gestes de glissement marchent aussi (gauche = suivante,
   droite = précédente).

### Un autre appareil

Copie `KoboRoot.tgz` de la
[dernière version](https://github.com/Policy56/kobo-scroll-ring/releases/latest)
dans le dossier `.kobo` de la liseuse, éjecte-la, puis ajoute un fichier de
config pour ton appareil dans le dossier `.btpt` (créé à la racine de la Kobo
après l'installation). Voir [Configuration](#configuration).

## Y a-t-il un risque ?

Il n'y a pas de risque réaliste de rendre la Kobo inutilisable :

- `KoboRoot.tgz` est le mécanisme de mise à jour qu'utilise Kobo elle-même.
  Celui-ci ajoute un seul fichier, `/usr/local/Kobo/imageformats/libbtpt.so`,
  et ne remplace rien du système d'origine (il remplace kobo-btpt si tu
  l'avais).
- Le plugin repose sur [NickelHook](https://github.com/pgaskin/NickelHook) :
  s'il ne trouve pas ce dont il a besoin dans ton firmware, il s'arrête
  proprement sans rien faire, et si l'application de lecture plante pendant
  son chargement, il se désactive tout seul au démarrage suivant.
- Si un problème survient en utilisant la bague (écran figé, redémarrage),
  désactive le Bluetooth de la Kobo puis [désinstalle](#désinstaller) le
  plugin par USB.
- En dernier recours, la réinitialisation d'usine réinstalle le système depuis
  la partition de secours de la Kobo.

Avant d'installer, une copie du lecteur `KOBOeReader` ne fait pas de mal, ou au
moins de `.kobo/KoboReader.sqlite` (progression de lecture et annotations).

## Configuration

Chaque appareil a un fichier texte dans `.btpt` sur la Kobo, nommé
**exactement** comme l'appareil dans le menu Bluetooth de la Kobo, sans
extension (`J06`, pas `J06.txt`). Un fichier nommé d'après l'adresse
Bluetooth sans les deux-points (`11223344FFEE`) est prioritaire sur le nom,
pour régler un appareil précis différemment.

Une association par ligne. Les lignes vides et celles qui commencent par `#`
sont ignorées, et une ligne invalide est sautée (et notée dans le journal)
sans désactiver le reste.

```
# Bague J06
nextPage SWIPE LEFT
prevPage SWIPE RIGHT
nextPage SWIPE UP
prevPage SWIPE DOWN
```

| Ligne | Effet |
|---|---|
| `MÉTHODE SWIPE SENS` | Lance MÉTHODE quand un contact se termine après un déplacement `LEFT` (gauche), `RIGHT` (droite), `UP` (haut) ou `DOWN` (bas), ou `TAP` s'il n'a presque pas bougé |
| `MÉTHODE TYPE CODE VALEUR` | Lance MÉTHODE sur cet événement Linux exact (format de kobo-btpt), par exemple `nextPage EV_KEY KEY_VOLUMEDOWN 1` |
| `SWIPE_THRESHOLD N` | Distance minimale d'un glissement, en unités de l'appareil. Par défaut : 5 % de la plage X/Y de l'appareil, ou 10 |

`MÉTHODE` vaut `nextPage` (page suivante), `prevPage` (page précédente),
`nextChapter` ou `prevChapter` (chapitre suivant ou précédent). Types et
codes s'écrivent en nombres (décimal, octal ou hexadécimal) ou avec les noms
de [`linux/input-event-codes.h`](https://www.kernel.org/doc/html/latest/input/event-codes.html).

Après une modification, éteins puis rallume le Bluetooth de la Kobo (ou
redémarre-la).

**Exemples pour la J06** : le sens est inversé ? Échange `LEFT`/`RIGHT` ou
`UP`/`DOWN`. Pour que le bouton OK tourne aussi la page, ajoute
`nextPage SWIPE TAP`.

## Une autre bague ou télécommande

Il faut savoir ce que l'appareil envoie. Sous Windows, les deux outils de
`tools/` le font pour toi (Python 3.8 ou plus, aucune bibliothèque à
installer). Appaire d'abord l'appareil avec le PC, puis depuis le dossier du
dépôt :

| Commande | Rôle |
|---|---|
| `python tools\ring_sniffer.py list` | Liste les appareils HID Bluetooth connectés |
| `python tools\ring_sniffer.py monitor` | Affiche en direct ce qu'envoie chaque bouton, traduit en événements Linux tels que la Kobo les verra |
| `python tools\ring_sniffer.py learn` | Assistant : fais 5 fois ton geste « page suivante », puis 5 fois « page précédente » ; il écrit une config prête à l'emploi dans `sortie/.btpt/<nom>` |
| `python tools\kobo_simulator.py --btpt sortie\.btpt` | Fausse page de Kobo qui tourne avec l'appareil, avec la détection du plugin et ta config (relue dès que tu l'enregistres) |

Seuls les appareils Bluetooth sont écoutés : le clavier du PC n'est jamais
enregistré. Une bague de type tactile « touche » aussi l'écran du PC : les
outils ouvrent une fenêtre plein écran pour absorber ces appuis.

`kobo_simulator.py` lit `examples/` par défaut, et `--btpt E:\.btpt` (la lettre
du lecteur de la Kobo) teste directement le fichier présent sur la Kobo. Sous
Linux, `evtest` affiche les événements.

Quand ça marche, partage la config (pull request dans `examples/`, ou une
[issue](https://github.com/Policy56/kobo-scroll-ring/issues/new?template=new-device.md))
pour que d'autres en profitent.

## En cas de problème

| Problème | À vérifier |
|---|---|
| La Kobo ne trouve pas la bague | Retire-la de tous les téléphones et PC, puis redémarre la bague |
| Associée, mais les pages ne tournent pas | Le nom du fichier doit être exactement celui du menu Bluetooth de la Kobo, sans `.txt` caché (Windows masque les extensions). Ou nomme-le d'après l'adresse. Puis éteins et rallume le Bluetooth |
| Les pages tournent dans le mauvais sens | Échange `LEFT`/`RIGHT` ou `UP`/`DOWN` dans la config |
| Un bouton tourne la page alors qu'il ne devrait pas | Supprime sa ligne (par exemple la ligne `TAP`) |
| Les petits glissements sont ignorés, ou un appui tourne la page | Règle `SWIPE_THRESHOLD` (en unités de l'appareil : la J06 va de 0 à 1000) |

## Désinstaller

Crée un fichier vide nommé `uninstall` dans le dossier `.btpt` et redémarre la
Kobo. Le plugin se supprime ; tu peux ensuite effacer le dossier `.btpt`.

## Compiler

Chaque envoi sur GitHub est compilé et testé par
[GitHub Actions](https://github.com/Policy56/kobo-scroll-ring/actions) ; une
étiquette `v*` publie une version. Pour compiler toi-même, il faut la chaîne
d'outils [NickelTC](https://github.com/pgaskin/NickelTC), fournie en image
Docker :

```sh
git clone --recursive https://github.com/Policy56/kobo-scroll-ring
cd kobo-scroll-ring
docker run --rm -v "$PWD:/src" ghcr.io/pgaskin/nickeltc:1 bash /src/scripts/build.sh
```

Le résultat arrive dans `dist/` : `KoboRoot.tgz`, le zip J06 et
`SHA256SUMS.txt`.

Sous Windows, on peut importer l'image une fois pour toutes comme
distribution WSL nommée `nickeltc`, puis compiler depuis PowerShell avec
`scripts\build_wsl.ps1` :

```powershell
docker create --name nickeltc ghcr.io/pgaskin/nickeltc:1 sh
docker export nickeltc -o nickeltc.tar
wsl --import nickeltc C:\WSL\nickeltc nickeltc.tar
powershell -ExecutionPolicy Bypass -File scripts\build_wsl.ps1
```

**Tests** (Linux ou WSL, avec `g++` et `python3`) : `sh test/run_tests.sh`
rejoue de vraies captures de la J06 (`test/fixtures/j06.json`) dans le code
C++ du plugin, extrait des sources, et dans sa version Python utilisée par le
simulateur. Les deux doivent trouver le bon sens pour chaque geste.

## La bague J06

Ce qu'envoie cette bague, pour qui travaille sur des appareils semblables :

- Bluetooth LE HID, nommée `J06`. Elle se déclare comme un clavier Apple en
  aluminium (identifiants USB `05AC:022C`) mais n'utilise qu'une collection
  « digitizer » : rapport n° 1 avec In Range, Tip Switch, Contact ID et X/Y de
  0 à 1000.
- Ses autres services (`AE30`, `AE40`) sont propriétaires, sans doute pour les
  mises à jour du fabricant. Le firmware est fermé : le modifier pour qu'elle
  envoie des flèches n'est pas réaliste.

| Action | Envoie | Sens |
|---|---|---|
| Geste « suivant » | X 400 → 100 | gauche |
| Geste « précédent » | X 200 → 400 | droite |
| Bouton Bas | Y 800 → 0 | haut |
| Bouton Haut | Y 200 → 999 | bas |
| Bouton OK | un appui à Y 450, relâché à Y 0 | tap |

Les rapports capturés sont dans [`test/fixtures/j06.json`](test/fixtures/j06.json).

## Crédits et licence

- [kobo-btpt](https://github.com/tsowell/kobo-btpt) de Thomas Sowell : le
  plugin que ce projet étend.
- [NickelHook](https://github.com/pgaskin/NickelHook) et
  [NickelTC](https://github.com/pgaskin/NickelTC) de Patrick Gaskin.

Licence MIT, voir [LICENSE](LICENSE). Sans lien avec Kobo ni Rakuten.
