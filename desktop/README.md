# desktop/ — expérience de bureau Plasma

**État : 🟡 conçu, à implémenter (phase 3+).** Aucun fichier livrable pour l'instant.

## Rôle

Donner à KDE Plasma l'identité AURION avec les mécanismes natifs de KDE — pas
de surcouche simulée :

| Élément | Mécanisme KDE | Paquet prévu |
|---|---|---|
| Disposition (panneau en bas, tâches centrées, menu) | Look-and-feel KPackage + script de layout JavaScript | `aurion-look-and-feel` |
| Couleurs clair/sombre | Schémas `.colors` générés depuis `branding/palette/aurion-colors.json` | `aurion-plasma-theme` |
| Thème Plasma (panneaux, popups, coins arrondis) | `plasma/desktoptheme/aurion` (SVG) | `aurion-plasma-theme` |
| Décorations de fenêtres | Aurorae (SVG) ou paramètres Breeze | `aurion-plasma-theme` |
| Widgets propres | Plasmoïdes QML (Plasma 5 / Qt 5) | à définir |
| Écran de connexion | Thème SDDM QML | `aurion-sddm-theme` |
| Écran de démarrage de session | Splash KSplash QML | `aurion-look-and-feel` |

## Interfaces

- **Entrées** : tokens de couleur, formes et polices de `branding/` ;
  `aurion.conf` (`AURION_PLASMA_MAJOR`, `AURION_QT_MAJOR`).
- **Sorties** : paquets KPackage installés sous `/usr/share/plasma/`,
  `/usr/share/color-schemes/`, `/usr/share/sddm/themes/`.

## Outils

Profil `desktop` de `scripts/check-deps.sh` (CMake, ECM, Qt 5, KF5 Plasma,
`kpackagetool5`, `qmllint`). La cible Plasma 5 vs 6 dépend de la décision R1
(voir `docs/DEPENDENCIES.md`).
