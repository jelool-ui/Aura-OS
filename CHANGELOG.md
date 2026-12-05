# Changelog

Toutes les évolutions notables d'AURION OS sont consignées ici.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le
projet respecte le [versionnage sémantique](https://semver.org/lang/fr/).

## [Non publié]

### Ajouté
- Page d'accueil du dépôt APT (`index.html`, écrite par `publish-repo.sh`) :
  à quoi sert le dépôt, empreinte de la clé, utilisation manuelle, lien vers
  les versions. L'adresse du dépôt affichait une erreur 404 dans un
  navigateur.
- Workflow `Pages` (lancé à la main) : republie le dépôt APT signé sans
  nouvelle version.

### Corrigé
- Paquets reproductibles : chaque paquet est daté du dernier commit qui a
  modifié ses sources (et non du dernier commit du dépôt), et ses fichiers
  reçoivent tous cette date. Avant, un simple commit de documentation, ou la
  date d'extraction des fichiers, changeait les octets des `.deb`.
- Workflows `Validate`, `ISO`, `Release` et `Pages` : historique git complet
  (`fetch-depth: 0`). Avec un clone superficiel, tous les paquets prenaient
  la date du dernier commit ; `build-packages.sh` le refuse désormais pour
  une construction de publication (`AURION_RELEASE=1`).

### Supprimé
- `aurion-branding.links`, qui ne contenait plus que des commentaires
  depuis que le thème Plymouth copie ses images (`debian/rules`) au lieu de
  les lier à `../spinner/`. Le test vérifie qu'aucune liste de liens n'existe.

## [0.1.0] — 2026-12-05

Première version : étiquette `v0.1.0`, construite, testée et signée par le
workflow `Release` (clé du dépôt `9E94381F11BB1C5A81572F54583E9DD510D9C23E`).

### Ajouté — phase 8 (publication)
- Dépôt APT signé : paquet source `aurion-archive-keyring` (clé publique
  `aurion-archive-keyring`, source deb822 `aurion-apt-source` avec
  `Signed-By`), `scripts/make-signing-key.sh` (clé du mainteneur : clé
  principale Ed25519 hors ligne, sous-clé de signature pour la CI),
  `scripts/publish-repo.sh` (`InRelease`, `Release.gpg`, vérifiés avec
  `gpgv`), `scripts/test-repo.sh` (CI : mise à jour APT réelle depuis un
  dépôt signé, refus d'un index modifié et d'une autre clé).
- Workflow `Release` : sur une étiquette `vX.Y.Z`, construit et teste l'ISO,
  signe le dépôt et `SHA256SUMS`, déploie le dépôt sur GitHub Pages et crée
  la GitHub Release en brouillon. Guide `docs/RELEASE.md`.
- Firefox en .deb de Mozilla (`aurion-mozilla-apt-source` : dépôt officiel
  de Mozilla, clé vérifiée, priorités APT) avec la traduction française ;
  pas de snap. `build-iso.sh` vérifie l'origine de Firefox et l'absence de
  `snapd`.
- Centre d'accueil Plasma (`plasma-welcome`) avec les pages AURION
  (`aurion-welcome-pages`) : introduction, apparence sombre ou claire,
  mises à jour et logiciels ; mode live avec raccourci vers l'installateur.
- `build-iso.sh` : compression squashfs zstd 19 (blocs de 1 Mio), contrôle
  de la taille (< 2 Gio pour une Release), `AURION_BUILD_CA_BUNDLE` (réseaux
  qui interceptent HTTPS, retiré de l'image), `AURION_RELEASE=1`.
- `test-install.py` : Firefox de Mozilla, sources APT, Centre d'accueil et
  ses pages (captures, erreurs QML) ; `--repo` : mise à jour du système
  installé depuis un dépôt AURION signé servi par l'hôte.

### Corrigé — phase 8
- `test-install.py` : délais adaptés aux hôtes lents (installation 9000 s,
  arrêt du live 1200 s) et diagnostic en cas de dépassement (journal de
  l'installateur, processus, mémoire) ; les pages du Centre d'accueil sont
  ouvertes avec tout l'environnement de la session Plasma (thème, icônes).
- Pages d'accueil : texte lisible sur la carte du thème sélectionné.
- `make-signing-key.sh` : la phrase de passe est demandée dans le terminal
  (deux fois) au lieu d'une fenêtre « pinentry », absente de Termux
  (Android) et des sessions SSH, où la création échouait (`Timeout`) ; le
  dossier à moitié créé est supprimé en cas d'échec.

### Ajouté — phase 7 (installateur)
- Paquet `aurion-calamares-settings` 0.1.0 : installateur Calamares 3.3
  (Bienvenue, Localisation, Clavier, Partitions avec chiffrement LUKS2
  facultatif, Utilisateur, Résumé), installation hors ligne en BIOS et UEFI
  avec shim et GRUB signés (Secure Boot), suppression des paquets propres au
  live, journal conservé dans `/var/log/installer` ; identité AURION
  (couleurs, logo) et diaporama en anglais et en français ; icône
  « Installer AURION OS » sur le bureau live et dans le menu.
- ISO : outils de démarrage et de chiffrement pour les systèmes installés
  (`grub-pc`, binaires UEFI, GRUB et shim signés, `efibootmgr`,
  `cryptsetup`) et outils de systèmes de fichiers (`dosfstools`,
  `btrfs-progs`, `xfsprogs`) ; `grub-efi-amd64` dans `/pool` pour les
  installations UEFI hors ligne.
- `scripts/test-install.py` (`make test-install`, workflow `ISO`) :
  installation réelle dans QEMU en pilotant l'installateur, puis premier
  démarrage du disque installé et vérifications.
- `lint.sh` vérifie le diaporama de l'installateur avec `qmllint`.

### Corrigé — phase 7
- Installation UEFI : `grub-pc` n'est plus purgé lors de son remplacement
  par `grub-efi-amd64` (la purge supprimait `/etc/default/grub` et le menu
  perdait le nom « AURION OS ») ; le remplacement a lieu avant `grubcfg`.
- `test-install.py` : nouveau démarrage du disque installé si QEMU lui-même
  plante (erreur de l'émulateur TCG observée une fois) ; un échec de
  `fwupd-refresh` dû uniquement à un réseau qui intercepte HTTPS (certificat
  du serveur LVFS non reconnu) n'est pas compté comme un défaut du système.
- `test_iso` : le test « build-iso.sh exige root » lançait un vrai build
  lorsqu'il était exécuté en root ; il est ignoré dans ce cas.

### Ajouté — phase 6 (image ISO)
- `scripts/build-iso.sh` : image live hybride amd64 construite depuis
  l'archive Ubuntu 26.04 et les paquets `aurion-*` (dépôt local), avec casper
  et squashfs zstd ; démarrage BIOS (GRUB El Torito) et UEFI avec shim signé
  Microsoft et GRUB signé Canonical, donc compatible Secure Boot ;
  `md5sum.txt` vérifié au démarrage ; somme SHA-256.
- `installer/iso/` : liste des paquets live, `casper.conf` (utilisateur
  `aurion`), menu GRUB AURION.
- `aurion-settings` : script casper qui désactive, dans la session live
  uniquement, le verrouillage et la mise en veille de l'écran, la mise en
  veille, Baloo, KWallet et les notifications de mises à jour.
- `scripts/test-iso.py` : démarrage de l'ISO dans QEMU en modes BIOS, UEFI et
  Secure Boot, avec vérification de la session live Plasma Wayland ;
  `make iso` et `make test-iso`.
- Workflow `ISO` (manuel et hebdomadaire) : construction et tests de
  démarrage avec KVM, captures et ISO en artefacts.

### Corrigé — phase 6
- `aurion-branding` : l'écran de démarrage AURION ne s'affichait pas (Plymouth
  passait en mode texte) car le thème pointait par des liens vers les images
  de `spinner`, absentes de l'initramfs ; ces images sont maintenant copiées
  dans le thème.

### Ajouté — phase 5 (bureau)
- Paquet `aurion-look-and-feel` 0.1.0 : thèmes globaux « AURION » et
  « AURION Light » ; panneau flottant en bas avec le lanceur (icône AURION)
  et les tâches centrés ; zone de notification et horloge à droite ; fond
  d'écran AURION ; écran de démarrage de session ; aperçus générés.
- `aurion-plasma-theme` : thèmes Plasma `aurion` et `aurion-light`.
- Paquet `aurion-sddm-theme` 0.1.0 : écran de connexion AURION reposant sur
  l'interface Breeze inchangée.
- `aurion-settings` : thème global AURION par défaut ; décoration Breeze
  avec coins arrondis, contour et titre centré ; écran de connexion AURION.
- `lint.sh` vérifie le QML avec `qmllint` (Qt 6), aussi en CI.
- Vérification dans une vraie session Plasma 6.6 avec captures d'écran.

### Ajouté — phase 4 (identité visuelle)
- Logo AURION OS : symbole original (arche en ogive et soleil levant),
  logotype géométrique tracé sans police, déclinaisons claire, sombre et
  monochrome générées par `branding/tools/make-logo.py`.
- Palette version 2 : couleurs sémantiques (erreur, avertissement, succès,
  liens) et surfaces de vue, contrastes WCAG AA vérifiés.
- Générateurs : schémas de couleurs KDE et `kdeglobals`
  (`generate-themes.py`), fond d'écran « AURION Dawn » clair et sombre
  (`make-wallpapers.py`), écran de démarrage Plymouth (`make-plymouth.py`).
- Paquet `aurion-branding` 0.1.0 : logo, icône `aurion-logo`, fond d'écran,
  écran de démarrage par défaut ; images rendues au build, licence
  CC BY-SA 4.0.
- Paquet `aurion-plasma-theme` 0.1.0 : schémas « AURION Dark » et
  « AURION Light ».
- `aurion-settings` : défauts visuels (couleurs, polices Inter et JetBrains
  Mono, icônes Breeze Dark) et logo dans « À propos de ce système ».
- `aurion-base-files` : `LOGO=aurion-logo` dans `os-release`.

### Corrigé — phase 4
- Sélection illisible en mode clair : `kdeglobals` ne définit plus
  `AccentColor`, qui faisait remplacer par Plasma les couleurs de sélection
  vérifiées.
- Liens invisibles dans une sélection : ils prennent la couleur du texte
  sélectionné.

### Ajouté — phase 3 (infrastructure de paquets)
- `scripts/build-packages.sh` : construction sans root de chaque paquet source,
  lintian bloquant (erreurs et avertissements), sortie dans `out/debs/`.
- `scripts/test-packages.sh` : tests de cycle de vie (installation,
  réinstallation de `base-files`, mise à jour, suppression, purge) dans un
  système 26.04 jetable.
- Paquet `aurion-base-files` 0.1.0 : identité AURION OS (`os-release`,
  `lsb-release`, `issue`) générée depuis `aurion.conf`, diversions sans
  renommage, données python-apt/distro-info pour que `add-apt-repository` et
  les PPA continuent de fonctionner.
- Paquet `aurion-settings` 0.1.0 : écran de connexion SDDM sous Wayland,
  ksshaskpass, identification dans « À propos de ce système ».
- Paquet `aurion-desktop` 0.1.0 : méta-paquet reprenant `kubuntu-desktop` sans
  sa marque ; outil `kubuntu-seeds.py` et workflow hebdomadaire de détection
  d'écart.
- CI : job `packages` (build, lintian, cycle de vie, artefact `aurion-debs`).
- `lint.sh` couvre les scripts de maintenance Debian et la syntaxe Python.

### Corrigé
- Profil `packaging` : ajout de `build-essential`, exigé par
  `dpkg-buildpackage`.

### Modifié
- Phase 2 — base retenue : **Ubuntu 26.04 LTS « resolute »** (Plasma 6.6,
  Qt 6.10, KF 6.24) au lieu d'Ubuntu 24.04 ; manifestes de dépendances
  passés aux paquets Qt 6 / KF 6 / libplasma.
- CI : job principal dans un conteneur `ubuntu:26.04`, actionlint dans un job
  séparé.

### Ajouté
- `docs/TECHNICAL_PLAN.md` : spécification des paquets, interfaces, chaîne de
  build, tests, risques et phases 3 à 8.
- `check-deps.sh --available` : vérifie que tous les paquets des manifestes
  existent dans les sources APT de l'hôte (exécuté en CI contre resolute).
- Profil de dépendances `vm` (QEMU, OVMF).
- Phase 1 — initialisation du dépôt :
  - arborescence modulaire (`system/`, `desktop/`, `branding/`, `installer/`,
    `applications/`, `scripts/`, `tests/`, `docs/`, `.github/workflows/`) ;
  - configuration centrale `aurion.conf` (identité, base Ubuntu 24.04, pile
    Plasma 5 / Qt 5) ;
  - palette de couleurs sombre/claire `branding/palette/aurion-colors.json`,
    contrastes vérifiés WCAG AA ;
  - scripts `check-env.sh`, `check-deps.sh` (profils core, lint, packaging,
    desktop, iso) et `lint.sh` ;
  - suite de tests Python (structure, configuration, palette, scripts) ;
  - workflow GitHub Actions `Validate` ;
  - documentation : `README.md`, `ARCHITECTURE.md`, conventions de code,
    rapport de dépendances, guide de build ;
  - licence GPL-3.0-or-later.
