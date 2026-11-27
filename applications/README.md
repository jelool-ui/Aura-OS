# applications/ — applications AURION

**État : ⬜ à concevoir.** Aucune application n'existe encore ; aucune n'est
simulée.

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
