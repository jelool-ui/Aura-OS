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
| `aurion_testlib.py` | Utilitaires partagés (chemins, lecture d'`aurion.conf`, exécution des scripts) |

Les tests qui dépendent d'un outil absent (`shellcheck`, `yamllint`,
`dpkg-query`) sont ignorés (*skipped*) et non échoués ; la CI installe ces
outils, ils y sont donc toujours exécutés.

Phases suivantes : `lintian` sur les paquets, `qmllint`/`qmltestrunner`,
démarrage de l'ISO dans QEMU (BIOS/UEFI).
