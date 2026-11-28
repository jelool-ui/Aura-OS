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
| `test_iso.py` | Image live : liste de paquets, menu GRUB, `casper.conf`, garde-fous de `build-iso.sh` (root, répertoire de travail, fichiers de démarrage signés non modifiés, `md5sum.txt`, initramfs casper, services bloqués dans le chroot) ; utilitaires de `test-iso.py` (touches QMP, PPM → PNG, console série, vérification du système live, commande QEMU, micrologiciel Secure Boot) |
| `test_installer.py` | Installateur : cohérence de `settings.conf` (instances, fichiers utilisés, ordre des étapes), paquets live retirés sans toucher au chargeur, chargeur hors ligne (`/pool`), partitionnement et utilisateur, validation contre les schémas de Calamares (si installé), générateur de branding (aucun espace réservé restant, couleurs de la palette, traductions complètes), lanceur, script casper, liste de paquets de l'ISO, utilitaires de `test-install.py` |
| `test_repo.py` | Dépôt APT : paquets de clé et de source (`*-apt-source`, `Signed-By`, `AURION_REPO_URL` en https), aucune clé secrète dans le dépôt Git ; avec gpg et apt-utils, clé jetable réelle (clé principale de certification seule, sous-clé exportée sans la clé principale, droits 0600, refus d'écraser), dépôt publié et vérifié par `gpgv`, refus des paquets non AURION et d'une autre clé |
| `test_apps.py` | Firefox de Mozilla (source, priorités APT, empreinte de la clé, liste de paquets de l'ISO sans snapd) ; pages du Centre d'accueil (fichier d'introduction, noms des pages, thèmes globaux existants, mode live) |
| `aurion_testlib.py` | Utilitaires partagés (chemins, lecture d'`aurion.conf`, exécution des scripts) |

Les tests qui dépendent d'un outil absent (`shellcheck`, `yamllint`,
`dpkg-query`) sont ignorés (*skipped*) et non échoués ; la CI installe ces
outils, ils y sont donc toujours exécutés.

Tests d'intégration hors de cette suite (ils exigent un système 26.04 jetable) :
`scripts/build-packages.sh` (lintian) et `scripts/test-packages.sh --yes`
(cycle de vie), exécutés par le job CI `packages`.

Démarrage réel de l'ISO : `scripts/test-iso.py` (`make test-iso`) ; installation
réelle et premier démarrage : `scripts/test-install.py` (`make test-install`).
Hors de cette suite car ils exigent l'ISO construite et QEMU ; exécutés par le
workflow `ISO`.
