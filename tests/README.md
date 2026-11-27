# tests/ — suite de tests

**État : ✅ opérationnelle.** Python ≥ 3.12 (3.14 sur l'hôte de référence), bibliothèque standard uniquement.

Lancer la suite :

```bash
python3 -m unittest discover -s tests -v
```

| Fichier | Vérifie |
|---|---|
| `test_structure.py` | Présence et documentation des modules, fichiers racine, licence GPL-3, conventions des scripts (shebang, `set -Eeuo pipefail`, SPDX, droits d'exécution, fins de ligne LF) |
| `test_config.py` | Clés obligatoires d'`aurion.conf`, identité, SemVer, identifiants compatibles Debian, cohérence base Ubuntu ↔ version Plasma/Qt, refus du code shell, absence de secrets |
| `test_branding.py` | Palette : couleurs hexadécimales, rôles identiques en clair/sombre, résolution des tokens, contraste WCAG AA, absence de marques tierces |
| `test_scripts.py` | Exécution réelle de `check-deps.sh`, `check-env.sh`, `lib/common.sh` et `lint.sh` avec des manifestes, fichiers `os-release` et configurations de test (succès, manques, erreurs d'usage, tentatives d'injection) |
| `test_release_files.py` | Générateur d'`os-release`/`lsb-release`/`issue` : syntaxe os-release(5), identité, compatibilité Ubuntu (`VERSION_CODENAME`, `ID_LIKE`), refus d'une configuration invalide |
| `test_packaging.py` | Paquets sources : champs `debian/control`, version et distribution du changelog alignées sur `aurion.conf`, format natif, scripts de maintenance, garde-fous de `aurion-base-files` (pas de fichier dans `/etc`, diversion sans renommage) ; options de `build-packages.sh` et refus de `test-packages.sh` sans `--yes` |
| `test_kubuntu_seeds.py` | Outil `kubuntu-seeds.py` (analyse, écriture, détection d'écart) et absence de paquet de marque Kubuntu dans les listes |
| `test_themes.py` | Générateurs de `branding/tools/` : structure des schémas KDE, contraste mesuré sur les fichiers générés (y compris liens dans les sélections et barre de titre), défauts `kdeglobals` (sans `AccentColor`), logo à jour et sans police ni ressource externe, fonds d'écran composés par format, thème Plymouth et images du spinner |
| `test_desktop.py` | Thèmes globaux (métadonnées, réglages par défaut pointant vers des composants livrés, script de mise en page : panneau flottant en bas, groupe lanceur + tâches entre deux espaceurs, fond d'écran), splash, générateur d'aperçus, thèmes Plasma, thème SDDM (réutilise Breeze), choix d'AURION dans `aurion-settings` et `kdeglobals` |
| `aurion_testlib.py` | Utilitaires partagés (chemins, lecture d'`aurion.conf`, exécution des scripts) |

Les tests qui dépendent d'un outil absent (`shellcheck`, `yamllint`,
`dpkg-query`) sont ignorés (*skipped*) et non échoués ; la CI installe ces
outils, ils y sont donc toujours exécutés.

Tests d'intégration hors de cette suite (ils exigent un système 26.04 jetable) :
`scripts/build-packages.sh` (lintian) et `scripts/test-packages.sh --yes`
(cycle de vie), exécutés par le job CI `packages`.

Phases suivantes : `qmllint`/`qmltestrunner`, démarrage de l'ISO dans QEMU
(BIOS/UEFI).
