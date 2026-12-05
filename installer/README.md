# installer/ — image live et installateur

**État : ✅ image live amorçable (phase 6) ; ✅ installateur Calamares (phase 7).**

## Image live (`iso/`)

| Fichier | Rôle |
|---|---|
| `iso/packages.list` | Paquets installés dans le système live : noyau `linux-generic`, `casper`, `aurion-desktop` (bureau Plasma 6 AURION complet), Firefox de Mozilla (avec sa traduction française), le Centre d'accueil avec les pages AURION et les applications de base (Dolphin, Konsole, Kate, Ark, Gwenview, Okular, Spectacle, KCalc, Discover, Partition Manager), réseau, son, Bluetooth, énergie, polices Noto ; `build-iso.sh` ajoute la source du dépôt AURION (`aurion-apt-source`) quand la clé du dépôt existe |
| `iso/casper.conf` | Session live : utilisateur `aurion` (sans mot de passe, connexion automatique), nom d'hôte `aurion`, saveur « AURION OS » |
| `iso/grub.cfg.in` | Menu GRUB commun BIOS/UEFI : « Try AURION OS », mode graphique sans échec (`nomodeset`), réglages du micrologiciel (UEFI) |

Réglages propres à la session live : le script casper
`aurion-settings` → `/usr/share/initramfs-tools/scripts/casper-bottom/36aurion_live_session`
désactive au démarrage du support live le verrouillage d'écran, la mise en
veille de l'écran et du système, l'indexation Baloo, KWallet et les
notifications de mises à jour (casper ne le fait que pour les réglages de
Kubuntu). Un système installé n'est pas concerné : le script ne s'exécute que
dans l'initramfs live.

### Construire

Hôte Ubuntu 26.04 (ou conteneur `ubuntu:26.04 --privileged`), root, environ
15 Gio libres :

```bash
./scripts/check-deps.sh --profile packaging --profile iso --install
```

```bash
./scripts/build-packages.sh
```

```bash
sudo ./scripts/build-iso.sh
```

Résultat : `out/aurion-<version>-amd64.iso` (≈ 1,9 Gio) et son `.sha256`.
Chaîne de démarrage :

- **BIOS** : image El Torito GRUB (`grub-mkimage`, `i386-pc`) ;
- **UEFI** : `shimx64.efi` signé Microsoft → `grubx64.efi` (GRUB pour CD signé
  Canonical) → noyau signé, sans modification, donc compatible **Secure Boot** ;
  présents sur l'ISO et dans une partition système EFI ajoutée (GPT) ;
- image hybride (MBR + GPT) : gravable sur DVD ou copiable sur clé USB
  (`dd`, Ventoy, Impression de disques…).

Le système live s'exécute depuis `casper/filesystem.squashfs` (zstd) ;
`md5sum.txt` est vérifié par `casper-md5check` au démarrage.

### Tester

`scripts/test-iso.py` démarre l'ISO dans QEMU et vérifie la session live
réelle (profil de dépendances `vm`) :

```bash
python3 scripts/test-iso.py --iso out/aurion-0.1.0-amd64.iso --mode uefi
```

Modes : `bios` (SeaBIOS), `uefi` (OVMF), `secureboot` (OVMF avec Secure Boot
imposé et clés Microsoft). `make test-iso` enchaîne les trois. Vérifications :
bannière AURION sur la console série puis, dans le système démarré : mode du
micrologiciel (EFI ou BIOS), `SecureBoot=1` en mode `secureboot`, système live
casper (racine overlay), `graphical.target` et SDDM actifs, aucune unité en
échec et aucun plantage (`coredumpctl`), KWin Wayland et `plasmashell` lancés
pour l'utilisateur live, session de type `wayland`, `ID=aurion`. Captures d'écran dans `out/iso-test/<mode>/`.

Avec KVM, un démarrage complet prend environ 2 minutes ; sans KVM (émulation
TCG), 10 à 15 minutes.

L'écran de démarrage Plymouth n'est pas visible dans ce test : avec une
console série sur la ligne de commande du noyau, Plymouth affiche le journal
en mode texte. Il a été vérifié par un démarrage sans modification de l'entrée
GRUB (`quiet splash`) avec captures d'écran successives. `build-iso.sh`
vérifie de son côté que le thème AURION est complet dans l'initramfs (une
version avec des liens vers les images de `spinner` repassait en mode texte).

### Limites de la version 0.1.0

- Navigateur : Firefox en .deb depuis le dépôt de Mozilla (phase 8,
  `aurion-mozilla-apt-source`), sans snap.
- amd64 uniquement.

## Installateur (`aurion-calamares-settings/`)

Installateur graphique **Calamares 3.3.14** (paquet resolute), lancé depuis
l'icône « Installer AURION OS » du bureau live ou depuis le menu.

### Pages et étapes

| Pages | Bienvenue (configuration requise : 15 Gio de disque, 2 Gio de RAM ; Internet facultatif), Localisation (fuseau horaire, Europe/Paris par défaut, recherche géographique si le réseau est disponible), Clavier, Partitions, Utilisateur, Résumé, Installation (diaporama AURION), Fin |
|---|---|
| Partitionnement | « Effacer le disque » : partition système EFI de 1 Gio (UEFI) et racine ext4 (btrfs et xfs au choix) ; chiffrement LUKS2 facultatif (avec une partition `/boot` non chiffrée de 4 Gio) ; swap dans un fichier ; partitionnement manuel possible |
| Utilisateur | administrateur via `sudo`, pas de mot de passe root, mot de passe de 8 caractères minimum vérifié par libpwquality |
| Installation | copie du système live (`unpackfs`), identité de la machine, fstab, locale, clavier, utilisateur, SDDM ; suppression des paquets propres au live (`casper`, Calamares, ce paquet) **avant** la génération de l'initramfs ; GRUB ; journal de l'installation conservé dans `/var/log/installer/` |

L'installation fonctionne **sans réseau** : rien n'est téléchargé.

### Chargeur d'amorçage hors ligne

Le système live contient `grub-pc` (BIOS) avec les binaires UEFI, GRUB signé
par Canonical et shim signé par Microsoft. Selon le micrologiciel
(`bootloader_packages_context.conf`) :

- **UEFI** : `grub-pc` est remplacé par `grub-efi-amd64`, conservé sur l'ISO
  dans `/pool/main/g/grub2/` (les deux paquets sont en conflit ;
  `build-iso.sh` y dépose la version exacte de `grub-efi-amd64-bin`
  installé ; sans purge, qui supprimerait `/etc/default/grub`).
  `grub-install` d'Ubuntu installe shim et GRUB signés :
  **Secure Boot** reste actif sur le système installé. Le dossier EFI
  s'appelle `ubuntu` (chemin attendu par le GRUB signé) ; l'entrée du menu
  s'appelle « AURION OS » (`GRUB_DISTRIBUTOR`) ;
- **BIOS** : rien à changer ; GRUB et shim signés restent installés, comme
  sur Kubuntu (Ubuntu les protège contre la suppression ; inutilisés en BIOS,
  ils gardent le disque prêt pour un micrologiciel UEFI).

### Contenu du paquet

| Fichier | Rôle |
|---|---|
| `calamares/settings.conf` | séquence des modules (adaptée de `calamares-settings-kubuntu` 26.04, GPL-3+) |
| `calamares/modules/*.conf` | réglages des modules, validés contre les schémas de Calamares par les tests |
| `branding/branding.desc.in`, `branding/show.qml.in` | identité AURION (nom, version, couleurs de la palette, logo) et diaporama QML ; complétés par `make-branding.py` depuis `aurion.conf` et la palette |
| `branding/lang/calamares-aurion_fr.ts` | traduction française du diaporama (compilée par `lrelease`) |
| `files/aurion-installer` | lanceur : relance Calamares avec `sudo` en conservant la session graphique (Wayland, thème KDE) |
| `files/aurion-installer-logs` | copie du journal de l'installation dans le système installé |
| `files/casper/38aurion_installer` | script casper : icône de l'installateur sur le bureau live |

Écart avec le plan initial : le paquet ne dépend pas de
`calamares-settings-ubuntu-common`. Celui-ci possède des fichiers de
`/etc/calamares/modules` qu'AURION doit modifier et suppose un dépôt de
paquets complet sur l'ISO (installation du chargeur EFI par `apt` depuis le
CD) ; AURION fournit une configuration autonome et un seul paquet en `/pool`.

### Tester l'installation

`scripts/test-install.py` installe réellement AURION OS dans QEMU :

```bash
python3 scripts/test-install.py --iso out/aurion-0.1.0-amd64.iso --mode uefi
```

Le test pilote l'installateur comme un utilisateur (souris par tablette USB,
clavier) : icône du bureau live, pages par défaut, « Effacer le disque »,
compte utilisateur, installation ; puis il éteint la VM, démarre le disque
installé seul et vérifie : identité AURION, nom d'hôte, groupe `sudo`, aucun
paquet live restant, paquets du chargeur selon le micrologiciel, Secure Boot
actif (`--mode secureboot`), menu « AURION OS », initramfs sans casper,
`graphical.target`, SDDM, aucune unité en échec ni plantage, journal
d'installation présent, écran de démarrage AURION ; enfin il ouvre la session
sur l'écran de connexion AURION et vérifie la session Plasma Wayland.
Captures dans `out/install-test/<mode>/`. `make test-install` enchaîne UEFI,
Secure Boot et BIOS.

Préparation propre au test (hors produit) : console série du live, répétition
des touches désactivée dans la session live (l'émulation retarde les
relâchements de touches), getty sur `ttyS0` du système installé.

Résultats (0.1.0, émulation TCG) : installation et premier démarrage réussis
en BIOS, UEFI et Secure Boot ; avec `--repo`, `apt update` vérifie la
signature du dépôt AURION et `apt upgrade` en installe une version plus
récente d'un paquet. Durée sur 4 processeurs sans KVM : environ 90 minutes
d'installation (d'où `--install-timeout`, 9000 s par défaut) et 2 h 30 par
mode au total ; avec KVM (workflow `ISO`), nettement moins (non mesuré ici). Le test ne compte pas comme défaut un échec de
`fwupd-refresh` (téléchargement horaire des métadonnées de micrologiciels
LVFS) causé uniquement par un réseau qui intercepte HTTPS avec sa propre
autorité de certification, comme le bac à sable où il a été développé ; sans
réseau, le service se termine normalement. Le chiffrement LUKS2 n'est pas
encore couvert par le test automatique.
