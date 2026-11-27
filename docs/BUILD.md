# Guide de build et de vérification

État en phase 2 : seules les vérifications sont disponibles. Les commandes de
construction des paquets et de l'ISO seront ajoutées ici lorsqu'elles
existeront réellement.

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
| `make lint` / `./scripts/lint.sh` | ShellCheck, `bash -n`, yamllint, JSON, `aurion.conf` |
| `make test` | Suite de tests `tests/` |
| `make check` | `env` + `deps` + `lint` + `test` (identique à la CI) |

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

## Intégration continue

Le workflow `Validate` (`.github/workflows/validate.yml`) s'exécute sur chaque
push vers `main`, `claude/**`, `feature/**`, `fix/**`, sur chaque pull request
et à la demande (`workflow_dispatch`). Son job principal tourne dans un
conteneur `ubuntu:26.04` et lance les mêmes étapes que `make check`, plus
`check-deps.sh --profile all --available` et une recherche de fichiers secrets
suivis ; un second job exécute actionlint.
