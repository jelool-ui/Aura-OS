# Conventions de code et de contribution

Ces règles s'appliquent à tout le dépôt. La CI vérifie celles qui sont
automatisables ; les autres sont vérifiées en revue.

## 1. Règles générales

- **Langue** : documentation en français ; code, identifiants, commentaires de
  code et messages de log en anglais.
- **Encodage** : UTF-8, fins de ligne LF, ligne finale présente (voir
  `.editorconfig`).
- **En-tête de licence** : tout fichier source commence par
  `SPDX-License-Identifier: GPL-3.0-or-later` (ou `CC-BY-SA-4.0` pour les
  ressources graphiques) dans le format de commentaire du langage.
- **Pas de faux composants** : une fonction essentielle n'est jamais livrée en
  placeholder. Ce qui n'est pas implémenté est absent et documenté comme tel.
- **Pas de secrets** : aucun mot de passe, jeton ou clé privée dans le dépôt.
  Les clés de signature seront fournies à la CI via les *secrets* GitHub.
- **Ne rien supprimer sans accord** : la suppression de fichiers existants est
  soumise à validation.
- **Testé avant d'être fusionné** : toute fonctionnalité arrive avec ses tests
  et passe `make check`.

## 2. Bash

- Shebang `#!/usr/bin/env bash`, puis `set -Eeuo pipefail`.
- Fonctions partagées dans `scripts/lib/common.sh` (sourcé, non exécutable).
- Variables toujours entre accolades et guillemets : `"${var}"`.
- Variables locales déclarées avec `local` ; constantes en MAJUSCULES.
- Codes de sortie : `0` succès, `1` échec de vérification, `2` erreur
  d'utilisation. Chaque script accepte `-h/--help`.
- Ne jamais exécuter (`source`) un fichier non validé (cf.
  `aurion_load_config`, lecture d'`os-release` par `sed`).
- Indentation 4 espaces. Doit passer `shellcheck` sans avertissement
  (configuration : `.shellcheckrc`).

## 3. Python

- Python 3.14 (version de resolute), code compatible ≥ 3.12. Bibliothèque
  standard privilégiée ; toute dépendance doit exister en paquet Debian
  (`python3-*`).
- PEP 8, annotations de type, `from __future__ import annotations`.
- Tests avec `unittest` dans `tests/test_*.py`.
- `ruff` n'est pas empaqueté dans resolute : pas d'outil pip imposé ; les
  scripts Python sont vérifiés par `python3 -m py_compile` et leurs tests.

## 4. C++ / Qt

- C++20 (Qt 6.10, KF 6.24), CMake ≥ 3.28 (4.2 dans resolute) avec
  `extra-cmake-modules` (ECM).
- Style KDE Frameworks : classes `PascalCase`, méthodes et variables
  `camelCase`, membres `m_name`, 4 espaces, accolades de fonction sur une
  nouvelle ligne. Un fichier `.clang-format` sera ajouté avec le premier code
  C++.
- Pas de `using namespace` dans les en-têtes ; `Q_OBJECT` et propriétés
  `Q_PROPERTY` pour tout ce qui est exposé au QML.
- Compilation avec `-Wall -Wextra -Werror` en CI.

## 5. QML

- Un composant par fichier, nom en `PascalCase.qml`.
- Ordre dans un objet : `id`, propriétés déclarées, signaux, propriétés
  assignées, ancres/layout, gestionnaires, objets enfants, fonctions.
- Aucune couleur, rayon ou police codés en dur : tout provient des tokens de la
  palette (via `Kirigami.Theme` / `PlasmaCore.Theme` ou un singleton généré).
- Doit passer `/usr/lib/qt6/bin/qmllint` (chemin explicite : `/usr/bin/qmllint`
  appartient à `qtchooser`, outils Qt 5) ; composants testés avec
  `/usr/lib/qt6/bin/qmltestrunner` (`QT_QPA_PLATFORM=offscreen` en CI).

## 6. Paquets Debian

- Noms : `aurion-<composant>` ; un dossier `debian/` par paquet source.
- `debhelper-compat (= 13)`, format source `3.0 (native)` pour les paquets du
  projet.
- Aucun avertissement `lintian` de niveau E ou W non justifié.
- Les fichiers de configuration modifiables vont dans `/etc` (conffiles) ;
  les ressources dans `/usr/share/aurion/`.

## 7. Git

- Branche par défaut : `main` (protégée). Travail sur des branches
  `feature/<sujet>`, `fix/<sujet>`, `docs/<sujet>`.
- Messages au format [Conventional Commits](https://www.conventionalcommits.org/fr/) :
  `type(portée): résumé` — types `feat`, `fix`, `docs`, `test`, `build`,
  `ci`, `refactor`, `chore`. Portée = module (`system`, `desktop`,
  `branding`, `installer`, `apps`, `scripts`, `ci`…).
- Une pull request = un sujet, CI verte, description de ce qui a été testé.
- Versions : [SemVer](https://semver.org/lang/fr/) dans `aurion.conf`
  (`AURION_VERSION`), historique dans `CHANGELOG.md`.
