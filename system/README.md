# system/ — intégration système

**État : 🟡 conçu, à implémenter (phase 3+).** Aucun fichier livrable pour l'instant.

## Rôle

Transformer une installation Ubuntu 26.04 + Plasma 6 en AURION OS au niveau du
système, uniquement par des paquets `.deb` :

| Paquet prévu | Contenu |
|---|---|
| `aurion-base-files` | `/etc/os-release` (via `/usr/lib/os-release`), `lsb-release`, `issue`, généré depuis `aurion.conf` (`ID=aurion`, `ID_LIKE="ubuntu debian"`, `UBUNTU_CODENAME=resolute`), par `dpkg-divert` |
| `aurion-archive-keyring` | Clé publique GPG du dépôt APT AURION et fichier `deb822` `/etc/apt/sources.list.d/aurion.sources` |
| `aurion-settings` | Réglages KDE par défaut (`/etc/xdg/*rc`), `/etc/skel`, sélection du look-and-feel AURION |
| `aurion-desktop` | Méta-paquet : liste Plasma choisie (reprise de `kubuntu-desktop` **sans** ses paquets de marque Kubuntu) + tous les paquets `aurion-*` |

## Interfaces

- **Entrées** : `aurion.conf`, paquets de `desktop/` et `branding/`.
- **Sorties** : fichiers installés sous `/etc` et `/usr/lib` ; dépendances de
  paquets déclarées dans `debian/control`.

## Contraintes

- Ne pas remplacer les paquets d'Ubuntu (`base-files` reste installé ;
  utilisation de `dpkg-divert` ou d'alternatives si un fichier doit être
  surchargé, à documenter).
- Ne jamais embarquer de clé privée : seule la clé publique est empaquetée.
