# system/ — intégration système

**État : ✅ `aurion-base-files`, `aurion-settings` (réglages de session), `aurion-desktop` ; 🟡 `aurion-archive-keyring` (phase 8).**

Chaque sous-dossier est un paquet source Debian (`debian/`), construit par
`scripts/build-packages.sh` et testé par `scripts/test-packages.sh`.

| Paquet | Rôle | État |
|---|---|---|
| `aurion-base-files` | Identité du système : `os-release`, `lsb-release`, `issue`, `issue.net` | ✅ 0.1.0 |
| `aurion-settings` | Réglages par défaut de la session Plasma | ✅ 0.1.0 (session et défauts visuels ; look-and-feel en phase 5) |
| `aurion-desktop` | Méta-paquet du bureau complet | ✅ 0.1.0 |
| `aurion-archive-keyring` | Clé publique et source APT du dépôt AURION | 🟡 phase 8 (clé à créer par le mainteneur) |

## aurion-base-files

Fichiers générés depuis `aurion.conf` par `generate-release-files.py` :

```
PRETTY_NAME="AURION OS 0.1.0"
NAME="AURION OS"
VERSION_ID="0.1.0"
VERSION="0.1.0 (Lumen)"
VERSION_CODENAME=resolute
ID=aurion
ID_LIKE="ubuntu debian"
UBUNTU_CODENAME=resolute
LOGO=aurion-logo
```

Choix vérifiés dans un système 26.04 réel :

- **`VERSION_CODENAME` reste `resolute`.** Sur 26.04, `lsb_release` lit
  `/etc/os-release`, et `lsb_release -cs` renvoie `VERSION_CODENAME`. De
  nombreux installateurs tiers et `add-apt-repository` s'en servent pour
  construire l'adresse de leurs dépôts. Le nom de code AURION apparaît
  seulement dans `VERSION`.
- **Diversions sans renommage.** Le preinst copie le fichier Ubuntu vers
  `<fichier>.ubuntu`, puis exécute `dpkg-divert --no-rename` : `base-files`
  est un paquet essentiel, ses fichiers ne doivent jamais manquer. Les mises à
  jour de `base-files` écrivent ensuite dans `<fichier>.ubuntu`.
- **Les fichiers de `/etc` ne sont pas des conffiles.** Ils sont livrés dans
  `/usr/share/aurion-base-files/` et copiés par le postinst. Une première
  version les livrait directement dans `/etc` : la purge du paquet supprimait
  alors les fichiers Ubuntu restaurés, un défaut détecté par les tests.
- **python-apt et distro-info.** Avec `ID=aurion`, python-apt cherche un modèle
  « aurion » et `add-apt-repository` échouait (`NoDistroTemplateException`).
  Le paquet installe des liens `aurion.info`, `aurion.mirrors` et `aurion.csv`
  vers les données Ubuntu. Résultat vérifié : l'ajout de dépôts et de PPA
  fonctionne de nouveau (suite `resolute`).
- **Désinstallation.** Le postrm rend chaque fichier à `base-files`, à
  l'identique de l'original (vérifié octet par octet).
- **Modifications locales** de la bannière de connexion : dans `/etc/issue.d/`,
  lu aussi par agetty. `/etc/issue` est réécrit à chaque mise à jour du
  paquet.

## aurion-settings

| Fichier installé | Rôle |
|---|---|
| `/etc/sddm.conf.d/10-aurion-wayland.conf` | Écran de connexion SDDM sous Wayland (KWin). Indispensable : aucun serveur X n'est installé par défaut |
| `/etc/sddm.conf.d/20-aurion.conf` | Session Plasma présélectionnée, thème `breeze` en attendant `aurion-sddm-theme` |
| `/etc/xdg/plasma-workspace/env/aurion-ksshaskpass.sh` | Saisie des phrases de passe SSH via ksshaskpass, s'il est installé |
| `/etc/xdg/kcm-about-distrorc` | Nom, logo et site d'AURION OS dans « À propos de ce système » |
| `/etc/xdg/kdeglobals` | Défauts KDE générés depuis la palette : couleurs « AURION Dark » complètes, polices Inter 10 et JetBrains Mono 10, icônes Breeze Dark. Chaque utilisateur peut les changer |

Ces réglages fonctionnels reprennent ceux de `kubuntu-settings-desktop`, sans
sa marque, d'où le `Conflicts: kubuntu-settings-desktop`.

`kdeglobals` ne définit volontairement pas `AccentColor` : les tests ont montré
que Plasma recalcule alors la couleur de sélection et remplace celle du
schéma, ce qui donnait du texte blanc sur bleu pâle en mode clair. Sans cette
clé, les sélections gardent les couleurs vérifiées (5,73:1 en clair, 6,75:1
en sombre). Le script
casper-bottom de la session live sera ajouté avec l'ISO (phase 6).

## aurion-desktop

Méta-paquet : `aurion-base-files`, `aurion-settings`, et la sélection Plasma
de `kubuntu-desktop` **sans** les paquets listés dans `seeds/excluded.list`
(`kubuntu-settings-desktop`, `kubuntu-wallpapers`,
`plymouth-theme-kubuntu-logo`, `plymouth-theme-kubuntu-text`, `fonts-ubuntu`).

| Fichier | Rôle |
|---|---|
| `seeds/depends.list`, `seeds/recommends.list` | Relations reprises de `kubuntu-desktop` 1.496 (77 + 164), générées ; ne pas modifier à la main |
| `seeds/excluded.list` | Paquets exclus, chacun avec sa raison |
| `kubuntu-seeds.py --check` | Signale tout écart avec le `kubuntu-desktop` des sources APT (CI hebdomadaire `kubuntu-drift.yml`) |
| `kubuntu-seeds.py --write` | Régénère les listes après examen d'un écart |

Vérifié : les dépendances se résolvent sur Ubuntu 26.04 (1 644 paquets) sans
aucun paquet de marque Kubuntu.

## Interfaces

- **Entrées** : `aurion.conf`, copié à côté de `debian/` au moment du build.
- **Sorties** : paquets `aurion-*_<version>_all.deb` dans `out/debs/`.
