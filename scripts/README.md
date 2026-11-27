# scripts/ — vérification et automatisation

**État : ✅ vérification, construction et tests des paquets ; 🟡 construction de l'ISO (phase 6).**

| Fichier | Rôle |
|---|---|
| `check-env.sh` | Audit de l'hôte : OS (référence Ubuntu 26.04), architecture amd64, disque (5 Gio min., 30 Gio recommandés), RAM, Git et remote. `--strict` transforme les avertissements en échecs. |
| `check-deps.sh` | Vérifie les outils par profil (`--profile core,lint`, `--profile all`), affiche la commande `apt-get` pour ce qui manque, `--install` l'exécute, `--list` liste les profils, `--available` vérifie que chaque paquet existe dans les sources APT de l'hôte (validation des manifestes pour une version d'Ubuntu). |
| `lint.sh` | `bash -n`/`sh -n` + ShellCheck sur tous les scripts (scripts de maintenance Debian compris), yamllint, validité JSON, syntaxe Python, format d'`aurion.conf`. |
| `build-packages.sh` | Construit les paquets sources `<module>/<paquet>/debian/` sans root, exécute lintian (erreurs et avertissements bloquants), dépose les `.deb` dans `out/debs/`. `--list`, `--no-lintian`, noms de paquets en argument. |
| `test-packages.sh` | **Destructif**, exige `--yes` et root : cycle de vie complet des paquets dans un système 26.04 jetable ; `--full` installe réellement `aurion-desktop`. |
| `lib/common.sh` | Fonctions partagées : journalisation, `aurion_load_config` (valide puis charge `aurion.conf`), `have_command`, `have_package`. |
| `deps/<profil>.list` | Manifestes `commande|paquet|description` (`-` = paquet seul). Profils : `core`, `lint`, `packaging` (avec `build-essential`), `desktop`, `iso`, `vm`. |

Codes de sortie communs : `0` succès, `1` échec de vérification, `2` erreur
d'utilisation. Tous les scripts acceptent `--help` et respectent `NO_COLOR`.

Variables d'environnement utiles aux tests : `AURION_CONF` (autre fichier de
configuration), `AURION_DEPS_DIR` (autres manifestes), `AURION_OS_RELEASE`
(autre fichier os-release).

Conventions : voir `docs/CODING_CONVENTIONS.md` §2.
