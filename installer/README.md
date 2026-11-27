# installer/ — installateur Calamares

**État : 🟡 conçu, à implémenter (phase 3+).** Aucun fichier livrable pour l'instant.

## Rôle

Fournir l'installateur graphique de la session live d'AURION OS avec
**Calamares 3.3.14** (paquet resolute).

| Paquet prévu | Contenu |
|---|---|
| `aurion-calamares-settings` | `/etc/calamares/settings.conf` (séquence des modules), configuration des modules (`partition`, `users`, `bootloader`, `unpackfs`, `packages`…), branding `/usr/share/calamares/branding/aurion/` (`branding.desc`, diaporama QML, logos) |

## Base de départ

Le paquet `aurion-calamares-settings` suit le modèle de Kubuntu 26.04 :
`Depends: calamares-settings-ubuntu-common` (26.04.12, qui gère l'intégration
avec `casper`) et `Provides/Conflicts: calamares-settings-ubuntu-flavor`. La
configuration de `calamares-settings-kubuntu` sert de référence plutôt que
d'être réécrite de zéro (licence GPL-3+ à respecter).

## Interfaces

- **Entrées** : `aurion.conf` (nom, version, URL), palette et logos de
  `branding/`.
- **Sorties** : fichiers de configuration Calamares ; liste des paquets live à
  retirer après installation.

## Tests prévus

Installation automatisée en VM QEMU (BIOS et UEFI, disque entier, LUKS),
vérification du premier démarrage.
