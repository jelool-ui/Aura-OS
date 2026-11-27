# Rapport de dépendances, risques et prochaines étapes

Rapport établi en phase 1 (27/11/2026). Versions relevées avec
`apt-cache policy` sur un hôte Ubuntu 24.04.5 LTS à jour.

## 1. Environnement de développement audité

| Élément | Constat |
|---|---|
| OS | Ubuntu 24.04.5 LTS (noble), amd64 — hôte de référence |
| Ressources | 4 threads, 15 Gio RAM, ~59 Gio disque libre |
| Toolchain | git 2.43, GCC/G++ 13.3, CMake 3.28.3, GNU Make, dpkg-deb, Python 3 |
| Lint | shellcheck 0.9.0 et yamllint 1.33.0 installés pendant la phase 1 |
| Absent | Qt/KDE dev, debhelper/lintian, debootstrap, squashfs-tools, xorriso, Calamares (non nécessaires en phase 1) |
| Git | dépôt `jelool-ui/Aura-OS`, remote HTTPS joignable, branche de travail `claude/admiring-pascal-y88w7w` ; le dépôt ne contenait qu'un `README.md` (conservé et réécrit) |

`./scripts/check-env.sh` et `./scripts/check-deps.sh --profile all` reproduisent
cet audit sur n'importe quelle machine.

## 2. Dépendances par domaine (versions noble)

### Base et bureau (contenu de l'ISO)

| Paquet | Version noble | Licence | Rôle |
|---|---|---|---|
| `kubuntu-desktop` | 1.451.2 | méta-paquet | Pile KDE complète de Kubuntu |
| `plasma-desktop` | 5.27.12 | GPL-2+/LGPL | Bureau Plasma |
| `qtbase5-dev`, `qtdeclarative5-dev` | 5.15.13 | LGPL-3/GPL | Qt 5 / QML |
| `libkf5plasma-dev`, `extra-cmake-modules`, `kpackagetool5` | 5.115.0 | LGPL-2.1+ | KDE Frameworks 5 |
| `calamares` | 3.3.5 | GPL-3+ | Installateur |
| `calamares-settings-kubuntu`, `calamares-settings-ubuntu-common` | 24.04.40 | GPL-3+ | Configuration Calamares de Kubuntu (point de départ) |
| `fonts-inter` | 4.0 | OFL-1.1 | Police d'interface |
| `fonts-jetbrains-mono` | 2.304 | OFL-1.1 | Police monospace |
| `fonts-noto-core` | 20201225 | OFL-1.1 | Police de repli |

### Outils de construction (hôte de build)

| Profil | Paquets (version noble) |
|---|---|
| `core` | git 2.43.0, bash 5.2.21, python3 3.12.3, jq 1.7.1 |
| `lint` | shellcheck 0.9.0, yamllint 1.33.0 (+ actionlint 1.7.7 en CI via `go install`) |
| `packaging` | dpkg-dev 1.22.6, devscripts 2.23.7, debhelper 13.14.1, lintian 2.117.0, fakeroot 1.33 |
| `desktop` | cmake 3.28.3, g++ 13.2, ninja-build 1.11.1, pkg-config 1.8.1, qmlscene / qtdeclarative5-dev-tools 5.15.13 |
| `iso` | debootstrap 1.0.134, squashfs-tools 4.6.1, xorriso 1.5.6, grub-pc-bin / grub-efi-amd64-bin 2.12, shim-signed 15.8, mtools 4.0.43 |

Note : sur noble, `qmllint` et `qmlscene` (Qt 5) sont installés dans
`/usr/lib/qt5/bin/`, hors du `PATH` ; `check-deps.sh` les recherche aussi à
cet endroit.

### Compatibilité des licences

Toutes les dépendances listées sont libres et redistribuables (GPL, LGPL, OFL,
MIT/BSD). GPL-3.0-or-later pour le code du projet est compatible avec Qt
(LGPL-3), KDE Frameworks (LGPL-2.1+), Plasma (GPL-2+ « or later ») et
Calamares (GPL-3+). Les micrologiciels non libres (`linux-firmware`, pilotes
NVIDIA) relèvent des conditions de redistribution d'Ubuntu et devront être
listés dans la documentation de l'ISO.

## 3. Risques techniques et de compatibilité

| # | Risque | Impact | Mesure proposée |
|---|---|---|---|
| **R1** | **Pile KDE vieillissante sur 24.04.** Noble fournit Plasma 5.27 / Qt 5 / KF5, branche qui ne reçoit plus de développement amont (KDE est passé à Plasma 6 / Qt 6). Les paquets KDE sont dans *universe* et maintenus par l'équipe Kubuntu, dont le support des versions LTS est de 3 ans (jusqu'à avril 2027), contre 5 ans pour *main*. Ubuntu 26.04 LTS, sortie en avril 2026, fournit Plasma 6 / Qt 6. | Élevé : durée de vie, sécurité, QML à réécrire lors d'une migration Qt 6 | **Décision à prendre avant la phase 2** : (a) rester sur 24.04 (conforme au cahier des charges, Plasma 5 / Qt 5) ; (b) passer à 26.04 LTS (Plasma 6 / Qt 6, support plus long). `aurion.conf` et les tests acceptent déjà les deux configurations. |
| R2 | Calamares sur base Ubuntu : intégration avec `casper` (session live), suppression des paquets live après installation, Secure Boot, chiffrement LUKS | Moyen | Partir de la configuration Calamares de Kubuntu (`calamares-settings-kubuntu` et `calamares-settings-ubuntu-common` 24.04.40, présents dans noble), tests d'installation automatisés en VM (BIOS et UEFI) |
| R3 | Secure Boot : seuls le shim, GRUB et le noyau signés par Canonical démarrent sans clé personnalisée | Moyen | Ne jamais recompiler le noyau ni GRUB ; utiliser les paquets signés d'Ubuntu |
| R4 | Marques : la politique de Canonical interdit de présenter un dérivé comme « Ubuntu » ; ressemblance avec Windows 11 | Moyen (juridique) | Remplacer le branding Ubuntu visible (Plymouth, os-release, logos), mention « basé sur Ubuntu » uniquement ; design original (pas de logo, icône ou fond Microsoft) |
| R5 | Wayland sous Plasma 5.27 moins mûr qu'en Plasma 6 (NVIDIA, partage d'écran) | Moyen | Session X11 par défaut sur 24.04, Wayland proposé ; réévaluer si R1 → 26.04 |
| R6 | Choix de l'outil de construction de l'ISO (`debootstrap`+`casper` maison vs `livecd-rootfs`/`live-build`) | Moyen | Prototype comparatif en phase 2 (décision D5) |
| R7 | Dépôt APT et clé GPG de signature : hébergement, rotation, protection de la clé en CI | Moyen (sécurité) | Clé dans les *secrets* GitHub, sous-clé de signature dédiée, jamais dans le dépôt |
| R8 | Runners GitHub : ~14 Gio libres, construction d'ISO en root avec montages loop | Faible à moyen | Nettoyage préalable des runners, cache APT, ou runner auto-hébergé si nécessaire |
| R9 | Pilotes matériels (NVIDIA, Wi-Fi, firmware) | Moyen | Réutiliser `ubuntu-drivers-common` et les paquets restreints d'Ubuntu |

## 4. Limites de la phase 1

- La GitHub Action n'a pas pu être observée en exécution réelle depuis
  l'environnement de travail (connecteur GitHub indisponible pendant la
  session) : son YAML est validé par yamllint et ses blocs `run` par
  ShellCheck, et chaque étape a été exécutée localement — sauf actionlint,
  qui ne tourne qu'en CI.
- Aucun composant système, thème, installateur ni ISO n'existe encore : c'est
  volontaire (cahier des charges de la phase 1).

## 5. Prochaines étapes proposées (phase 2 — plan technique)

1. Trancher **R1** (24.04/Plasma 5 ou 26.04/Plasma 6) et **D5** (outil ISO).
2. Spécifier chaque paquet `aurion-*` : contenu, fichiers installés,
   dépendances, scripts de maintenance, tests.
3. Spécifier le générateur palette → schémas de couleurs KDE / Kvantum / SDDM /
   Calamares / Plymouth, et ses tests.
4. Définir la mise en page du bureau (panneau, menu, barre des tâches) en
   termes de réglages Plasma natifs (layout JavaScript du look-and-feel).
5. Définir la chaîne de build reproductible (paquets → dépôt APT → rootfs →
   ISO) et les jobs CI correspondants.
6. Définir les tests : unitaires, `lintian`, `qmllint`/`qmltestrunner`,
   démarrage QEMU BIOS/UEFI, installation Calamares automatisée.
7. Protéger la branche `main` (CI obligatoire) sur GitHub.
