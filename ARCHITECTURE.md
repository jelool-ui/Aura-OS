# Architecture d'AURION OS

Ce document décrit l'architecture cible d'AURION OS : les couches du système,
les modules du dépôt, leurs interfaces et la chaîne de construction. Il est
complété par [docs/TECHNICAL_PLAN.md](docs/TECHNICAL_PLAN.md) (spécification
des paquets, chaîne de build, tests, risques, phases) et
[docs/DEPENDENCIES.md](docs/DEPENDENCIES.md) (versions et licences).

Légende d'état : ✅ en place · 🟡 conçu, à implémenter · ⬜ à concevoir.

## 1. Principes

1. **Ubuntu d'abord, pas de fork.** AURION OS s'appuie sur les dépôts officiels
   Ubuntu 26.04 et ajoute ses propres paquets `aurion-*`. Aucun paquet Ubuntu
   n'est recompilé ou modifié sans nécessité documentée : les mises à jour de
   sécurité Ubuntu restent applicables directement.
2. **Tout passe par des paquets `.deb`.** Thèmes, réglages, branding et
   applications sont livrés en paquets Debian installables, mis à jour et
   désinstallables par APT. L'ISO n'est qu'un assemblage de paquets.
3. **De vrais composants.** La personnalisation utilise les mécanismes natifs
   de KDE (look-and-feel, schémas de couleurs, thèmes Plasma/Aurorae/Kvantum,
   plasmoïdes QML, KConfig) — pas de surcouche simulant l'interface.
4. **Une source de vérité.** `aurion.conf` (identité, versions) et
   `branding/palette/aurion-colors.json` (couleurs, formes, polices) alimentent
   tous les composants générés ; rien n'est dupliqué à la main.
5. **Modules indépendants.** Chaque dossier de premier niveau se construit, se
   teste et se documente seul ; les dépendances entre modules passent par des
   dépendances de paquets explicites.

## 2. Couches du système

```
┌──────────────────────────────────────────────────────────────┐
│ Applications AURION (Qt/QML)      applications/  ⬜           │
│   Centre de bienvenue, Paramètres AURION, Mises à jour…       │
├──────────────────────────────────────────────────────────────┤
│ Expérience de bureau              desktop/       🟡           │
│   Look-and-feel Plasma, schémas clair/sombre, décorations,    │
│   panneau/barre des tâches centrée, menu, SDDM, splash        │
├──────────────────────────────────────────────────────────────┤
│ Identité                          branding/      ✅ palette   │
│   Palette, logo, icônes, fonds d'écran, polices, Plymouth     │
├──────────────────────────────────────────────────────────────┤
│ Intégration système               system/        🟡           │
│   os-release, lsb-release, dépôt APT AURION, clés, sources,   │
│   réglages par défaut (/etc/skel, /etc/xdg), méta-paquets     │
├──────────────────────────────────────────────────────────────┤
│ Installation                      installer/     🟡           │
│   Calamares : modules, séquence, branding, slideshow QML      │
├──────────────────────────────────────────────────────────────┤
│ Base : Ubuntu 26.04 LTS (Plasma 6.6, Qt 6.10, KF 6.24,        │
│ noyau 7.0, Wayland, systemd, PipeWire, NetworkManager)        │
└──────────────────────────────────────────────────────────────┘
```

## 3. Modules du dépôt

| Module | Rôle | Sorties (paquets prévus) | État |
|---|---|---|---|
| `system/` | Identité système, dépôt APT, réglages par défaut, méta-paquet | `aurion-base-files` ✅, `aurion-settings` ✅ (session), `aurion-desktop` ✅ (méta), `aurion-archive-keyring` 🟡 | ✅ phase 3 |
| `desktop/` | Thème et comportement de Plasma | `aurion-plasma-theme` ✅ (couleurs), `aurion-look-and-feel` 🟡, `aurion-sddm-theme` 🟡 | ✅ phase 4 (couleurs) |
| `branding/` | Logo, palette, générateurs de thèmes | `aurion-branding` ✅ (logo, icône, fond d'écran, Plymouth) | ✅ phase 4 |
| `installer/` | Configuration Calamares pour AURION | `aurion-calamares-settings` | 🟡 |
| `applications/` | Pages d'accueil (`plasma-welcome`) puis applications propres si besoin | `aurion-welcome-pages`, … | ⬜ |
| `scripts/` | Vérification de l'hôte, lint, build et tests des paquets, (plus tard) build de l'ISO | — | ✅ vérification, paquets |
| `tests/` | Tests automatisés du dépôt et des artefacts | — | ✅ |
| `docs/` | Documentation technique | — | ✅ |

Les détails propres à chaque module figurent dans son `README.md`.

## 4. Interfaces entre modules

| Producteur | Interface | Consommateurs |
|---|---|---|
| `aurion.conf` | Variables `AURION_*` (fichier `KEY="value"` plat, validé avant lecture) | scripts, génération d'`os-release`, Calamares, tests |
| `branding/palette/aurion-colors.json` | Tokens `base` → rôles `themes.dark/light` (JSON versionné, champ `version`) | générateurs des schémas de couleurs KDE, Kvantum, SDDM, Calamares, Plymouth |
| `branding/` (paquet) | Fichiers installés sous `/usr/share/aurion/branding/` | `desktop/`, `installer/`, `system/` |
| `system/aurion-settings` | Fichiers `/etc/xdg/*rc` et `/etc/skel` (KConfig) | session Plasma de chaque nouvel utilisateur |
| `desktop/` | Paquets KPackage (`look-and-feel`, `plasma/desktoptheme`, `color-schemes`) | `aurion-settings` les sélectionne par défaut |
| `installer/` | `/etc/calamares/settings.conf`, `branding/aurion/branding.desc` | Calamares dans la session live |
| `scripts/lib/common.sh` | Fonctions Bash (`log_*`, `aurion_load_config`, `have_command`, `have_package`) | tous les scripts |
| `scripts/deps/*.list` | `commande|paquet|description` | `check-deps.sh`, CI, documentation |

Règle : un module ne lit jamais les fichiers internes d'un autre module ; il
consomme ses sorties installées ou une interface listée ci-dessus.

## 5. Chaîne de construction

```
 aurion.conf ─┐
 palette.json ┼─► (1) génération des ressources ─► (2) paquets .deb aurion-*
 sources      ┘                                         │
                                                        ▼
 Ubuntu resolute (archive) ─► (3) rootfs debootstrap + aurion-desktop (sans kubuntu-desktop)
                                                        │
                                                        ▼
                         (4) squashfs + noyau/initrd (casper) + GRUB BIOS/UEFI
                                                        │
                                                        ▼
                         (5) ISO hybride ─► (6) tests (QEMU/OVMF, installation)
```

| Étape | Outils | Phase |
|---|---|---|
| 0. Vérifications (env, dépendances, lint, tests) | `scripts/check-*.sh`, `lint.sh`, unittest, GitHub Actions | ✅ phase 1 |
| 1. Génération des ressources dérivées de la palette | `branding/tools/*.py` (Python stdlib) + `rsvg-convert` | ✅ phase 4 |
| 2. Paquets `aurion-*` | `scripts/build-packages.sh` (`debhelper`, `dpkg-buildpackage`, `lintian`), `scripts/test-packages.sh` ; CMake pour le C++/QML plus tard | ✅ phase 3 |
| 3. Rootfs | `debootstrap resolute`, chroot, APT | 🟡 (rootfs 26.04 de test déjà construit) |
| 4–5. Image live et ISO | `casper`, `squashfs-tools`, `xorriso`, GRUB EFI signé + shim | 🟡 |
| 6. Tests de l'ISO | QEMU + OVMF, scénarios d'installation Calamares | ⬜ |

La construction de l'ISO n'est **pas** réalisée en phase 1.

## 6. Décisions structurantes

| # | Décision | Statut |
|---|---|---|
| D1 | Base Ubuntu **26.04 LTS « resolute »**, amd64 uniquement | ✅ validée le 27/11/2026 (remplace 24.04) |
| D2 | Bureau KDE Plasma **6.6 / Qt 6.10 / KF 6.24** tel que fourni par resolute | ✅ conséquence de D1 |
| D3 | Livraison exclusivement par paquets `.deb` + dépôt APT propre | ✅ retenue |
| D4 | Licence GPL-3.0-or-later (code), CC BY-SA 4.0 (graphismes) | ✅ retenue |
| D5 | Outil de construction de l'ISO : script `debootstrap`+`casper` maison (recommandé) **ou** `livecd-rootfs` | 🟡 à valider (plan technique §5.3) |
| D6 | Hébergement du dépôt APT (GitHub Pages / Releases, signature GPG en CI) | ⬜ phase 2 |
| D7 | Installateur Calamares 3.3.14 (paquet resolute), sur le modèle Kubuntu | ✅ retenue |
| D8–D11 | Snap/Firefox, session X11, accueil `plasma-welcome`, clé GPG | 🟡 à valider (plan technique §9) |

## 7. Qualité et intégration continue

- `make check` exécute localement exactement ce que la CI exécute.
- Workflow `.github/workflows/validate.yml` (conteneur `ubuntu:26.04`) : audit
  d'hôte, dépendances, existence des paquets des manifestes dans resolute,
  ShellCheck, yamllint, JSON, tests, recherche de fichiers secrets ; actionlint
  dans un job séparé.
- Tests sous `tests/` en Python standard (aucune dépendance pip).
- Les phases suivantes ajouteront : build et `lintian` des paquets, tests QML
  (`qmltestrunner`), puis build et démarrage de l'ISO dans QEMU (cf. plan
  technique §6).
