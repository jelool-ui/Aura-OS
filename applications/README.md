# applications/ — applications AURION

**État : ✅ `aurion-welcome-pages` (phase 8).** Aucune autre application
n'existe encore ; aucune n'est simulée.

## Rôle

Héberger les applications propres au projet, chacune dans son sous-dossier
avec son propre `CMakeLists.txt` (C++/QML) ou `pyproject.toml` (Python), son
dossier `debian/`, ses tests et son `README.md`.

Candidates (à valider en phase 2) :

| Application | Fonction | Technologie pressentie |
|---|---|---|
| `aurion-welcome` | Accueil au premier démarrage : thème clair/sombre, mises à jour, pilotes | C++ / QML (Kirigami) |
| `aurion-update-notifier` | Notification des mises à jour APT | intégration Plasma Discover/PackageKit plutôt qu'une nouvelle application |

Principe : ne développer une application que si KDE ne fournit pas déjà
l'équivalent (Discover, Paramètres système, KInfoCenter…) ; sinon, l'intégrer
et la personnaliser.

## Interfaces

- Paquets `aurion-<nom>` ; ressources sous `/usr/share/aurion/<nom>/`.
- Thème obtenu via `Kirigami.Theme` (tokens de `branding/`), aucune couleur
  codée en dur.

## aurion-welcome-pages ✅

Pages AURION du Centre d'accueil de Plasma (`plasma-welcome` 6.6), affiché à
la première connexion (décision D10 : personnaliser plutôt que développer
une application). Fichiers lus par `plasma-welcome` dans
`/usr/share/plasma/plasma-welcome/` :

| Fichier | Rôle |
|---|---|
| `intro-customization.desktop` | Premier paragraphe de la page d'accueil, logo AURION, légende et lien (anglais, français) |
| `extra-pages/01-AurionAppearance.qml` | « Apparence » : thème global AURION sombre ou clair, appliqué par `plasma-apply-lookandfeel`, thème en cours lu dans `kdeglobals` |
| `extra-pages/02-AurionUpdates.qml` | « Mises à jour et logiciels » : provenance des mises à jour (Ubuntu, dépôt AURION, Mozilla), lancement de Discover et de Firefox |

Dans la session live, le script casper de l'installateur règle
`plasma-welcomerc` (`LiveEnvironment=true`, `LiveInstaller=aurion-installer`) :
assistant réduit avec un raccourci vers l'installateur.

Vérifié : `qmllint` (Qt 6) sans avertissement avec le module
`org.kde.plasma.welcome` installé ; pages ouvertes dans le système installé
par `scripts/test-install.py` (captures).
