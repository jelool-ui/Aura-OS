# installer/ — image live et installateur

**État : ✅ image live amorçable (phase 6) ; 🟡 installateur Calamares (phase 7).**

## Image live (`iso/`)

| Fichier | Rôle |
|---|---|
| `iso/packages.list` | Paquets installés dans le système live : noyau `linux-generic`, `casper`, `aurion-desktop` (bureau Plasma 6 AURION complet) et les applications de base (Dolphin, Konsole, Kate, Ark, Gwenview, Okular, Spectacle, KCalc, Discover, Partition Manager), réseau, son, Bluetooth, énergie, polices Noto |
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

- Pas de navigateur web (décision D8 : Firefox n'est distribué qu'en snap ;
  à traiter en phase 8).
- Pas d'installateur : l'image sert à essayer le système (phase 7).
- amd64 uniquement.

## Installateur Calamares (phase 7)

Fournir l'installateur graphique de la session live avec **Calamares 3.3.14**
(paquet resolute).

| Paquet prévu | Contenu |
|---|---|
| `aurion-calamares-settings` | `/etc/calamares/settings.conf` (séquence des modules), configuration des modules (`partition`, `users`, `bootloader`, `unpackfs`, `packages`…), branding `/usr/share/calamares/branding/aurion/` (`branding.desc`, diaporama QML, logos) |

Le paquet suivra le modèle de Kubuntu 26.04 :
`Depends: calamares-settings-ubuntu-common` (26.04.12, qui gère l'intégration
avec `casper`) et `Provides/Conflicts: calamares-settings-ubuntu-flavor`. La
configuration de `calamares-settings-kubuntu` sert de référence plutôt que
d'être réécrite de zéro (licence GPL-3+ à respecter).

Tests prévus : installation automatisée en VM QEMU (BIOS et UEFI, disque
entier, LUKS), vérification du premier démarrage.
