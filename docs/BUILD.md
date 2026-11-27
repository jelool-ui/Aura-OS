# Guide de build et de vérification

État en phase 5 : vérifications, génération de l'identité visuelle, construction
et tests des sept paquets `aurion-*` (identité, bureau, écran de connexion).
La construction de l'ISO sera documentée ici lorsqu'elle existera réellement
(phase 6).

## Hôte de référence

- Ubuntu 26.04 LTS, amd64, natif ou conteneur `ubuntu:26.04` (un autre hôte
  Debian/Ubuntu fonctionne pour les vérifications, avec un avertissement ; le
  build de l'ISO exigera 26.04).
- 5 Gio libres minimum pour le dépôt, **30 Gio recommandés** pour les futurs
  builds d'ISO, 4 Gio de RAM.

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

## Intégration continue

Le workflow `Validate` (`.github/workflows/validate.yml`) s'exécute sur chaque
push vers `main`, `claude/**`, `feature/**`, `fix/**`, sur chaque pull request
et à la demande (`workflow_dispatch`). Son job principal tourne dans un
conteneur `ubuntu:26.04` et lance les mêmes étapes que `make check`, plus
`check-deps.sh --profile all --available` et une recherche de fichiers secrets
suivis. Le job `packages` (conteneur `ubuntu:26.04`) construit les paquets,
exécute lintian et les tests de cycle de vie, puis publie les `.deb` comme
artefact `aurion-debs`. Un job exécute actionlint. Le workflow hebdomadaire
`Kubuntu drift` compare `aurion-desktop` à `kubuntu-desktop`.
