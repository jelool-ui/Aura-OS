# desktop/ — expérience de bureau Plasma

**État : ✅ `aurion-plasma-theme` (schémas de couleurs) ; 🟡 look-and-feel, thème Plasma, décoration, SDDM (phase 5).**

`aurion-plasma-theme` installe `AurionDark.colors` et `AurionLight.colors`
(générés depuis la palette par `branding/tools/generate-themes.py`). Vérifié
dans un système 26.04 avec `plasma-apply-colorscheme` : les deux schémas sont
reconnus, « AURION Dark » est le schéma par défaut, et un utilisateur peut
passer à « AURION Light ».

## Rôle

Donner à KDE Plasma l'identité AURION avec les mécanismes natifs de KDE — pas
de surcouche simulée :

| Élément | Mécanisme KDE | Paquet prévu |
|---|---|---|
| Disposition (panneau en bas, tâches centrées, menu) | Look-and-feel KPackage + script de layout JavaScript | `aurion-look-and-feel` |
| Couleurs clair/sombre ✅ | Schémas `.colors` générés depuis `branding/palette/aurion-colors.json` | `aurion-plasma-theme` |
| Thème Plasma (panneaux, popups, coins arrondis) | `plasma/desktoptheme/aurion` (SVG) | `aurion-plasma-theme` |
| Décorations de fenêtres | Aurorae (SVG) ou paramètres Breeze | `aurion-plasma-theme` |
| Widgets propres | Plasmoïdes QML (Plasma 6 / Qt 6) | à définir |
| Écran de connexion | Thème SDDM QML | `aurion-sddm-theme` |
| Écran de démarrage de session | Splash KSplash QML | `aurion-look-and-feel` |

## Interfaces

- **Entrées** : tokens de couleur, formes et polices de `branding/` ;
  `aurion.conf` (`AURION_PLASMA_MAJOR`, `AURION_QT_MAJOR`).
- **Sorties** : paquets KPackage installés sous `/usr/share/plasma/`,
  `/usr/share/color-schemes/`, `/usr/share/sddm/themes/`.

## Outils

Profil `desktop` de `scripts/check-deps.sh` : CMake, ECM, Qt 6.10, KF 6.24,
`libplasma-dev` 6.6, `kpackagetool6`, outils QML Qt 6 (`/usr/lib/qt6/bin/qmllint`,
`qmltestrunner`). Session par défaut : Wayland. Spécification détaillée :
`docs/TECHNICAL_PLAN.md` §2.
