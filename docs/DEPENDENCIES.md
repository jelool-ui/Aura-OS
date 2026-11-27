# Rapport de dépendances

Versions relevées le 27/11/2026 dans l'archive officielle Ubuntu (suites
`resolute` et `resolute-updates`, composants `main` et `universe`). Les risques
et les prochaines étapes sont suivis dans [TECHNICAL_PLAN.md](TECHNICAL_PLAN.md).

## 1. Historique de la cible

| Date | Décision |
|---|---|
| 27/11/2026 (phase 1) | Base initiale Ubuntu 24.04 « noble » : Plasma 5.27 / Qt 5.15, branche que KDE ne développe plus, avec un support Kubuntu limité à 3 ans (avril 2027) |
| 27/11/2026 (phase 2) | **Base validée : Ubuntu 26.04 LTS « resolute »**, Plasma 6.6 / Qt 6.10 / KF 6.24 |

## 2. Environnement de développement

| Élément | Constat |
|---|---|
| Hôte de référence | Ubuntu 26.04 LTS amd64 (conteneur `ubuntu:26.04` en CI) |
| Poste de travail utilisé pour les phases 1 et 2 | Ubuntu 24.04.5 : `check-env.sh` signale à juste titre l'écart. La suite complète (`make check` et `check-deps.sh --profile all --available`) a été exécutée et a réussi dans un rootfs 26.04 construit avec `debootstrap` |
| Contrainte constatée | le `debootstrap` 1.0.134 de 24.04 ne connaît pas `resolute` (script `gutsy` à passer explicitement) ; 26.04 fournit la version 1.0.142 |
| Git / CI | dépôt `jelool-ui/Aura-OS` ; workflow `Validate` vert sur `ubuntu:26.04` |

## 3. Système cible (contenu de l'ISO)

| Paquet | Version resolute | Licence | Rôle |
|---|---|---|---|
| `linux-generic` | 7.0.0-44 | GPL-2 | Noyau |
| `plasma-desktop`, `plasma-workspace` | 6.6.7 | GPL-2+ / LGPL | Bureau Plasma 6 |
| `kwin-wayland` | 6.6.7 | GPL-2+ | Compositeur Wayland |
| `sddm`, `sddm-theme-breeze` | 0.21.0 (git 2025-05-02), 6.6.7 | GPL-2+ | Écran de connexion |
| `plasma-welcome` | 6.6.7 | GPL-2+ | Accueil au premier démarrage (à personnaliser) |
| `plasma-discover`, `packagekit` | 6.6.7, 1.3.4 | GPL-2+ | Logithèque et mises à jour |
| `qt6-base-dev`, `qt6-declarative-dev` | 6.10.2 | LGPL-3 / GPL | Qt 6 / QML |
| `qml6-module-org-kde-kirigami` | 6.24.0 | LGPL-2.1+ | Composants QML KDE |
| `calamares` | 3.3.14 | GPL-3+ | Installateur |
| `calamares-settings-ubuntu-common` | 26.04.12 | GPL-3+ | Configuration Calamares commune aux variantes Ubuntu |
| `casper` | 26.04.2 | GPL-2+ | Session live |
| `grub-efi-amd64-signed`, `shim-signed` | 2.14, 15.8 | GPL-3+ / BSD | Démarrage UEFI et Secure Boot |
| `plymouth` | 24.004.60 | GPL-2+ | Écran de démarrage |
| `ubuntu-drivers-common` | 0.10.9 | GPL-2+ | Pilotes propriétaires (NVIDIA…) |
| `fonts-inter`, `fonts-jetbrains-mono`, `fonts-noto-core` | 4.1, 2.304, 20201225 | OFL-1.1 | Polices |

Ne seront **pas** installés : `kubuntu-desktop` et ses paquets de marque
(`kubuntu-settings-desktop`, `kubuntu-wallpapers`,
`plymouth-theme-kubuntu-*`, `fonts-ubuntu`), cf. TECHNICAL_PLAN §2.2.

## 4. Outils de construction (profils de `check-deps.sh`)

| Profil | Paquets et versions resolute |
|---|---|
| `core` | git 2.53.0, bash 5.3, python3 3.14.3, jq 1.8.1 |
| `lint` | shellcheck 0.11.0, yamllint 1.37.1 (+ actionlint 1.7.7 en CI via `go install`) |
| `packaging` | dpkg-dev 1.23.7, devscripts 2.26.7, debhelper 13.31, lintian 2.129.0, fakeroot 1.37.2, librsvg2-bin, plymouth-theme-spinner (construction d'`aurion-branding`) |
| `desktop` | cmake 4.2.3, g++ 15.2, ninja-build 1.13.2, pkg-config 2.5.1, clang-format 21.1.6, qt6-base-dev / qt6-declarative-dev / qt6-declarative-dev-tools / qml6-module-qttest 6.10.2, extra-cmake-modules / kpackagetool6 / libkirigami-dev / libkf6{config,coreaddons,i18n}-dev 6.24.0, libplasma-dev 6.6.7 |
| `iso` | debootstrap 1.0.142, squashfs-tools 4.7.5, xorriso 1.5.6, grub2-common / grub-pc-bin / grub-efi-amd64-bin 2.14, grub-efi-amd64-signed 1.215+2.14, shim-signed 15.8, mtools 4.0.49, dosfstools 4.2 |
| `vm` | qemu-system-x86 / qemu-utils 10.2.1, ovmf 2025.11 |

Les 40 paquets existent dans resolute : la CI le vérifie à chaque push avec
`./scripts/check-deps.sh --profile all --available` dans `ubuntu:26.04`.

Remarques :
- Les outils Qt 6 (`qmllint`, `qmlformat`, `qmltestrunner`) sont installés
  dans `/usr/lib/qt6/bin/`, hors du `PATH` ; `check-deps.sh` les y cherche. À
  noter : `/usr/bin/qmllint` appartient à `qtchooser` (outils Qt 5), les
  scripts devront donc appeler le chemin Qt 6 explicitement.
- `ruff` n'est pas empaqueté dans resolute : le contrôle Python reste limité à
  `unittest` et à la compilation (`py_compile`), sans outil pip.

## 5. Compatibilité des licences

Toutes ces dépendances sont libres et redistribuables (GPL, LGPL, OFL, BSD).
Le code d'AURION OS sous GPL-3.0-or-later est compatible avec Qt (LGPL-3), KDE
Frameworks (LGPL-2.1+), Plasma (GPL-2+ « or later ») et Calamares (GPL-3+). La
configuration de Kubuntu reprise pour Calamares est sous GPL-3+ : les en-têtes
de copyright d'origine seront conservés. Les micrologiciels non libres
(`linux-firmware`) et pilotes propriétaires relèvent des conditions d'Ubuntu et
seront listés dans la documentation de l'ISO.
