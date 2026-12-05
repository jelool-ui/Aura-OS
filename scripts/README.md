# scripts/ — vérification et automatisation

**État : ✅ vérification, construction et tests des paquets ; ✅ construction et tests de démarrage de l'ISO.**

| Fichier | Rôle |
|---|---|
| `check-env.sh` | Audit de l'hôte : OS (référence Ubuntu 26.04), architecture amd64, disque (5 Gio min., 30 Gio recommandés), RAM, Git et remote. `--strict` transforme les avertissements en échecs. |
| `check-deps.sh` | Vérifie les outils par profil (`--profile core,lint`, `--profile all`), affiche la commande `apt-get` pour ce qui manque, `--install` l'exécute, `--list` liste les profils, `--available` vérifie que chaque paquet existe dans les sources APT de l'hôte (validation des manifestes pour une version d'Ubuntu). |
| `lint.sh` | `bash -n`/`sh -n` + ShellCheck sur tous les scripts (scripts de maintenance Debian compris), yamllint, validité JSON, syntaxe Python, format d'`aurion.conf`. |
| `build-packages.sh` | Construit les paquets sources `<module>/<paquet>/debian/` sans root, exécute lintian (erreurs et avertissements bloquants), dépose les `.deb` dans `out/debs/`. `--list`, `--no-lintian`, noms de paquets en argument. |
| `test-packages.sh` | **Destructif**, exige `--yes` et root : cycle de vie complet des paquets dans un système 26.04 jetable ; `--full` installe réellement `aurion-desktop`. |
| `build-iso.sh` | Root, hôte 26.04 : construit l'image live `out/aurion-<version>-amd64.iso` (dépôt local depuis `out/debs/`, debootstrap, casper, squashfs, GRUB BIOS, shim + GRUB signés pour UEFI/Secure Boot, xorriso hybride). Travaille dans `build/iso/`, recréé à chaque build et supprimé après succès sauf avec `--keep`. Miroir : `AURION_MIRROR`. |
| `test-iso.py` | Démarre l'ISO dans QEMU (`--mode bios\|uefi\|secureboot`), pilote le menu GRUB, se connecte en console série et vérifie la session live (Secure Boot, `graphical.target`, SDDM, KWin Wayland, Plasma, aucune unité en échec ni plantage) ; captures d'écran dans `--out`. |
| `test-install.py` | Installe réellement AURION OS dans QEMU (`--mode bios\|uefi\|secureboot`) sur un disque virtuel vide en pilotant l'installateur à la souris et au clavier (icône du bureau live, « Effacer le disque », compte utilisateur), puis démarre le disque installé et vérifie le système (identité, paquets live retirés, chargeur selon le micrologiciel, Secure Boot, menu AURION OS, initramfs sans casper, SDDM, session Plasma Wayland après connexion). |
| `make-signing-key.sh` | Pour le mainteneur, sur son ordinateur (jamais en CI) : crée la clé du dépôt APT (clé principale Ed25519 de certification hors ligne, sous-clé de signature), exporte la clé publique et la sous-clé secrète seule (secret `AURION_SIGNING_KEY`). Refuse d'écraser une clé existante. Voir `docs/RELEASE.md`. |
| `publish-repo.sh` | Construit le dépôt APT signé depuis `out/debs/` : `pool/`, `Packages` (+ `.gz`, `.xz`), `Release`, `InRelease`, `Release.gpg`, et une page d'accueil `index.html` (empreinte de la clé, utilisation manuelle, lien vers les versions). Seuls les paquets `aurion-*` ; la signature est vérifiée avec `gpgv` contre la clé publique du paquet `aurion-archive-keyring` ; clé lue depuis `--gnupghome` ou `--key-file`. |
| `test-repo.sh` | **Destructif**, exige `--yes` et root : clé jetable, dépôt servi sur 127.0.0.1, installation des paquets de clé et de source, `apt update` vérifié, mise à jour depuis le dépôt, refus d'un index modifié et d'une signature d'une autre clé, purge. |
| `lib/common.sh` | Fonctions partagées : journalisation, `aurion_load_config` (valide puis charge `aurion.conf`), `have_command`, `have_package`. |
| `deps/<profil>.list` | Manifestes `commande|paquet|description` (`-` = paquet seul). Profils : `core`, `lint`, `packaging` (avec `build-essential`), `desktop`, `iso` (avec `apt-utils`), `repo` (dépôt signé), `vm`. |

Codes de sortie communs : `0` succès, `1` échec de vérification, `2` erreur
d'utilisation. Tous les scripts acceptent `--help` et respectent `NO_COLOR`.

Variables d'environnement utiles aux tests : `AURION_CONF` (autre fichier de
configuration), `AURION_DEPS_DIR` (autres manifestes), `AURION_OS_RELEASE`
(autre fichier os-release).

Conventions : voir `docs/CODING_CONVENTIONS.md` §2.
