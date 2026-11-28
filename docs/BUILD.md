# Guide de build et de vérification

État en phase 6 : vérifications, génération de l'identité visuelle,
construction et tests des sept paquets `aurion-*`, construction de l'image live
amorçable (BIOS, UEFI, Secure Boot) et tests de démarrage dans QEMU.

## Hôte de référence

- Ubuntu 26.04 LTS, amd64, natif ou conteneur `ubuntu:26.04` (un autre hôte
  Debian/Ubuntu fonctionne pour les vérifications, avec un avertissement ; le
  build de l'ISO exige 26.04, root et un conteneur `--privileged`).
- 5 Gio libres minimum pour le dépôt, **30 Gio recommandés** pour les builds
  d'ISO (≈ 15 Gio utilisés), 4 Gio de RAM (8 Gio pour les tests en VM).

## Commandes disponibles

| Commande | Effet |
|---|---|
| `make help` | Liste les cibles |
| `make env` / `./scripts/check-env.sh [--strict]` | Audit OS, architecture, disque, RAM, Git |
| `make deps` | Vérifie les profils `core` et `lint` |
| `make deps-all` | Vérifie tous les profils |
| `make lint` / `./scripts/lint.sh` | ShellCheck, `bash -n`, yamllint, JSON, Python, QML (`/usr/lib/qt6/bin/qmllint`, si installé), `aurion.conf` |
| `make test` | Suite de tests `tests/` |
| `make check` | `env` + `deps` + `lint` + `test` (identique au job principal de la CI) |
| `make packages` / `./scripts/build-packages.sh [PAQUET…]` | Construit les paquets `aurion-*` dans `out/debs/`, avec lintian |
| `make test-packages` / `./scripts/test-packages.sh --yes [--full]` | **Destructif** : tests d'installation, mise à jour, suppression et purge (système 26.04 jetable, root) |
| `make iso` / `sudo ./scripts/build-iso.sh` | Construit `out/aurion-<version>-amd64.iso` à partir de `out/debs/` et de l'archive Ubuntu (root, 26.04) |
| `make test-iso` / `python3 scripts/test-iso.py --iso … --mode uefi\|secureboot\|bios` | Démarre l'ISO dans QEMU et vérifie la session live Plasma Wayland |
| `make test-install` / `python3 scripts/test-install.py --iso … --mode uefi\|secureboot\|bios` | Installe l'ISO sur un disque virtuel avec l'installateur réel, démarre le système installé et le vérifie |

## Profils de dépendances

Définis dans `scripts/deps/<profil>.list` (format `commande|paquet|description`,
`-` en première colonne = vérification du paquet seul).

| Profil | Usage | Nécessaire dès |
|---|---|---|
| `core` | git, bash, python3, jq | phase 1 |
| `lint` | shellcheck, yamllint | phase 1 |
| `packaging` | dpkg-dev, devscripts, debhelper, lintian, fakeroot | paquets `aurion-*` |
| `desktop` | cmake, g++, ninja, clang-format, Qt 6 / QML / KF 6 / libplasma (dev), kpackagetool6 | composants Qt/QML |
| `iso` | debootstrap, squashfs-tools, xorriso, GRUB BIOS/EFI signé, shim, mtools, dosfstools | construction de l'ISO |
| `vm` | qemu-system-x86, qemu-utils, ovmf | tests de démarrage en VM |

Vérifier un ou plusieurs profils :

```bash
./scripts/check-deps.sh --profile packaging --profile desktop
```

Installer ce qui manque (utilise `sudo` si nécessaire) :

```bash
./scripts/check-deps.sh --profile all --install
```

Vérifier que les manifestes sont valides pour la version d'Ubuntu de l'hôte
(tous les paquets existent dans ses sources APT, rien n'est installé) :

```bash
./scripts/check-deps.sh --profile all --available
```

Codes de sortie de `check-deps.sh` : `0` tout est présent, `1` il manque des
éléments (la commande `apt-get` correspondante est affichée), `2` erreur
d'utilisation.

## Paquets Debian

Prérequis : profil `packaging` (sur l'hôte 26.04) :

```bash
./scripts/check-deps.sh --profile core --profile packaging --install
```

Construire tous les paquets (sans root ; les erreurs et avertissements lintian
font échouer le build) :

```bash
./scripts/build-packages.sh
```

Construire un seul paquet, ou lister les paquets sources :

```bash
./scripts/build-packages.sh aurion-base-files
```

```bash
./scripts/build-packages.sh --list
```

Chaque paquet source `<module>/<paquet>/debian/` est copié dans
`build/pkg/<paquet>/` avec `aurion.conf`, puis construit avec
`dpkg-buildpackage -b --no-sign`. Le journal se trouve dans
`build/pkg/<paquet>.build.log`.

Tests de cycle de vie, **uniquement** dans un environnement Ubuntu 26.04
jetable (conteneur, chroot, VM), en root, car ils modifient le système :

```bash
./scripts/test-packages.sh --yes
```

Avec `--full`, `aurion-desktop` est réellement installé (environ 1 600
paquets) au lieu d'une simulation APT.

Resynchroniser le méta-paquet avec `kubuntu-desktop` après un écart signalé :

```bash
python3 system/aurion-desktop/kubuntu-seeds.py --check
```

```bash
python3 system/aurion-desktop/kubuntu-seeds.py --write
```

## Identité visuelle

Régénérer les déclinaisons du logo (versionnées) après une modification de
`branding/logo/aurion-symbol.svg` ou de la palette :

```bash
python3 branding/tools/make-logo.py
```

Produire les autres ressources dans un dossier, pour les examiner (les paquets
les produisent eux-mêmes au build) :

```bash
python3 branding/tools/generate-themes.py --out build/themes
```

```bash
python3 branding/tools/make-wallpapers.py --out build/wallpapers
```

```bash
python3 branding/tools/make-plymouth.py --out build/plymouth
```

Rendre un SVG en PNG (paquet `librsvg2-bin`, profil `packaging`) :

```bash
rsvg-convert build/wallpapers/dark/3840x2160.svg -o build/wallpaper-dark.png
```

## Image ISO

Détails de l'image, de la chaîne de démarrage et des vérifications :
[`installer/README.md`](../installer/README.md). Séquence complète sur un hôte
Ubuntu 26.04 :

```bash
./scripts/check-deps.sh --profile packaging --profile iso --profile vm --install
```

```bash
./scripts/build-packages.sh
```

```bash
sudo ./scripts/build-iso.sh
```

```bash
make test-iso
```

```bash
make test-install
```

Depuis un autre hôte, construire dans un conteneur 26.04 privilégié (accès aux
périphériques loop et aux montages du chroot) :

```bash
docker run --rm --privileged -v "$PWD:/src" -w /src ubuntu:26.04 bash -c './scripts/check-deps.sh --profile packaging --profile iso --install && ./scripts/build-packages.sh && ./scripts/build-iso.sh'
```

`build-iso.sh` travaille dans `build/iso/` (recréé à chaque build, supprimé après succès sauf avec `--keep`,
uniquement s'il porte le marqueur créé par le script). Les tests de démarrage
utilisent KVM s'il est disponible (≈ 2 min par mode), sinon l'émulation TCG
(10 à 15 min par mode, processeur `Nehalem-v2` émulé).

## Dépôt APT et publication

```bash
./scripts/check-deps.sh --profile repo --install
```

```bash
sudo ./scripts/test-repo.sh --yes
```

`test-repo.sh` utilise une clé jetable et un serveur local. La publication
réelle (clé du mainteneur, GitHub Pages, GitHub Release) est décrite dans
[`RELEASE.md`](RELEASE.md). `build-packages.sh` saute
`aurion-archive-keyring` tant que la clé publique n'est pas versionnée ;
`AURION_ARCHIVE_KEY=<fichier.asc>` en fournit une autre pour les tests.

Derrière un proxy qui intercepte HTTPS (dépôt de Mozilla) :
`AURION_BUILD_CA_BUNDLE=<bundle.pem> ./scripts/build-iso.sh` ; le bundle ne
sert qu'à APT pendant le build et n'est pas copié dans l'image.

## Intégration continue

Le workflow `Validate` (`.github/workflows/validate.yml`) s'exécute sur chaque
push vers `main`, `claude/**`, `feature/**`, `fix/**`, sur chaque pull request
et à la demande (`workflow_dispatch`). Son job principal tourne dans un
conteneur `ubuntu:26.04` et lance les mêmes étapes que `make check`, plus
`check-deps.sh --profile all --available` et une recherche de fichiers secrets
suivis. Le job `packages` (conteneur `ubuntu:26.04`) construit les paquets,
exécute lintian et les tests de cycle de vie, puis publie les `.deb` comme
artefact `aurion-debs`. Un job exécute actionlint. Le workflow `ISO`
(`.github/workflows/iso.yml`, manuel et hebdomadaire) construit l'ISO dans un
conteneur `ubuntu:26.04` privilégié, la démarre avec KVM en modes UEFI,
Secure Boot et BIOS, puis publie les captures d'écran et l'ISO (conservée
3 jours) comme artefacts. Le workflow `Release` (étiquette `vX.Y.Z`)
construit, teste et signe une version, déploie le dépôt APT sur GitHub Pages
et crée la GitHub Release en brouillon (`docs/RELEASE.md`). Le job
`packages` de `Validate` exécute aussi `test-repo.sh`. Le workflow hebdomadaire
`Kubuntu drift` compare `aurion-desktop` à `kubuntu-desktop`.
