# Plan technique — phase 2

Ce document est le plan technique d'AURION OS sur **Ubuntu 26.04 LTS
« resolute »** (décision validée le 27/11/2026). Il définit les composants, les
dépendances, les interfaces, les étapes de compilation, les tests, les risques
et le découpage des phases suivantes.

Toutes les versions citées ont été relevées dans l'archive officielle
(`archive.ubuntu.com`, suites `resolute` et `resolute-updates`, 27/11/2026).
Les affirmations marquées **[vérifié]** ont été testées dans un rootfs 26.04
construit avec `debootstrap` pendant cette phase.

## 1. Pile de base

| Composant | Paquet | Version resolute |
|---|---|---|
| Noyau | `linux-generic` | 7.0.0 |
| Bureau | `plasma-desktop`, `plasma-workspace` | 6.6.7 |
| Compositeur | `kwin-wayland` | 6.6.7 |
| Toolkit | `qt6-base-dev`, `qt6-declarative-dev` | 6.10.2 |
| Frameworks | `libkirigami-dev`, `libkf6*-dev`, `extra-cmake-modules` | 6.24.0 |
| Bibliothèque Plasma | `libplasma-dev` | 6.6.7 |
| Gestionnaire de connexion | `sddm` | 0.21.0 (git 2025-05-02) |
| Installateur | `calamares` | 3.3.14 |
| Session live | `casper` | 26.04.2 |
| Démarrage | `grub-efi-amd64-signed` 2.14, `shim-signed` 15.8 | — |
| Splash | `plymouth` | 24.004.60 |
| Python / CMake / GCC | `python3` 3.14.3, `cmake` 4.2.3, `g++` 15.2 | — |

## 2. Composants système

Chaque composant est un **paquet source Debian** dans le dossier de son
module : `<module>/<paquet>/debian/`. Tous sont `Architecture: all` (aucun code
compilé), sauf les futures applications C++.

### 2.1 Paquets

| Paquet | Module | Contenu installé | Mécanisme |
|---|---|---|---|
| `aurion-base-files` ✅ | `system/` | `/usr/lib/os-release` ; `/etc/lsb-release`, `/etc/issue`, `/etc/issue.net` (copiés par le postinst depuis `/usr/share/aurion-base-files/`) ; liens python-apt et distro-info « aurion » → Ubuntu | copie de sauvegarde `.ubuntu` puis `dpkg-divert --no-rename` (preinst), restauration à la suppression (postrm) — cf. `system/README.md` |
| `aurion-archive-keyring` | `system/` | `/usr/share/keyrings/aurion-archive-keyring.gpg`, `/etc/apt/sources.list.d/aurion.sources` (deb822, `Signed-By`) | fichiers simples |
| `aurion-settings` ✅ (session) | `system/` | phase 3 : SDDM sous Wayland, ksshaskpass, `kcm-about-distrorc` ; phase 4 : `/etc/xdg/kdeglobals`, `kwinrc`, `plasmarc`… (look-and-feel, couleurs, polices Inter / JetBrains Mono) | valeurs par défaut KConfig (l'utilisateur garde la main) ; `Conflicts: kubuntu-settings-desktop` |
| `aurion-branding` ✅ | `branding/` | `/usr/share/aurion/branding/` (logos SVG/PNG), fonds d'écran `/usr/share/wallpapers/Aurion*/` (format KPackage), thème Plymouth `/usr/share/plymouth/themes/aurion/` | `update-alternatives default.plymouth` (postinst) |
| `aurion-plasma-theme` ✅ | `desktop/` | schémas `/usr/share/color-schemes/AurionDark.colors` et `AurionLight.colors` (générés), thèmes Plasma `aurion` et `aurion-light` (couleurs ; images héritées de Breeze) | KPackage ; décoration : réglages Breeze dans `aurion-settings` (R6 levé) |
| `aurion-look-and-feel` ✅ | `desktop/` | `/usr/share/plasma/look-and-feel/org.aurion.desktop/` : `metadata.json`, script de mise en page (panneau bas flottant, tâches centrées, lanceur), splash QML | KPackage `Plasma/LookAndFeel` |
| `aurion-sddm-theme` ✅ | `desktop/` | `/usr/share/sddm/themes/aurion/` (QML Qt 6, `QtVersion=6`), `/etc/sddm.conf.d/10-aurion.conf` | thème SDDM |
| `aurion-calamares-settings` | `installer/` | `/etc/calamares/` (séquence, modules), `/usr/share/calamares/branding/aurion/` | `Provides/Conflicts: calamares-settings-ubuntu-flavor`, `Depends: calamares-settings-ubuntu-common` (même modèle que Kubuntu) |
| `aurion-desktop` ✅ | `system/` | aucun fichier : méta-paquet | `Depends:` liste reprise de Kubuntu (seeds) + paquets `aurion-*` existants |

### 2.2 Le méta-paquet `aurion-desktop` ne dépend pas de `kubuntu-desktop`

**[vérifié]** `kubuntu-desktop` 1.496 exige `kubuntu-settings-desktop`,
`kubuntu-wallpapers`, `plymouth-theme-kubuntu-logo`,
`plymouth-theme-kubuntu-text`, `kubuntu-notification-helper` et `fonts-ubuntu`.
Ces paquets imposent l'identité Kubuntu.

En revanche, un ensemble choisi à la main (`plasma-desktop`, `plasma-workspace`,
`plasma-session-wayland`, `kwin-wayland`, `sddm`, `calamares`,
`calamares-settings-ubuntu-common`, `casper`) se résout sans aucun paquet de
marque Kubuntu (757 paquets en simulation).

`aurion-desktop` reprend donc la liste `Depends`/`Recommends` de
`kubuntu-desktop`, moins les paquets `kubuntu-*`, plus les paquets `aurion-*`.
Un test CI signale toute divergence quand Kubuntu modifie sa liste (cf. §6).

### 2.3 Applications

Plasma 6 fournit `plasma-welcome` 6.6.7, qui accepte des pages propres à la
distribution. AURION **personnalise `plasma-welcome`** (paquet
`aurion-welcome-pages`, QML) au lieu d'écrire une nouvelle application. Le
module `applications/` n'accueillera une application originale que pour un
besoin que KDE ne couvre pas.

## 3. Dépendances

### 3.1 Graphe des paquets

```
aurion-desktop (méta)
 ├── plasma-desktop, plasma-workspace, kwin-wayland, sddm, … (liste choisie)
 ├── aurion-settings ──► aurion-look-and-feel ──► aurion-plasma-theme ──► aurion-branding
 │                  └──► fonts-inter, fonts-jetbrains-mono
 ├── aurion-sddm-theme ──► sddm, aurion-branding
 ├── aurion-base-files
 └── aurion-archive-keyring
ISO uniquement : casper, calamares, aurion-calamares-settings, linux-generic,
                 grub-efi-amd64-signed, shim-signed
```

### 3.2 Dépendances de construction

| Usage | Paquets (profil `check-deps.sh`) |
|---|---|
| Tous les paquets | `debhelper` 13.31 (`debhelper-compat (= 13)`), `dpkg-dev`, `devscripts`, `lintian`, `fakeroot` (profil `packaging`) |
| Ressources générées | `python3` 3.14 (bibliothèque standard uniquement) |
| QML / C++ | Qt 6.10, KF 6.24, `libplasma-dev`, `extra-cmake-modules`, `kpackagetool6`, `clang-format` (profil `desktop`) |
| ISO | `debootstrap` ≥ 1.0.142, `squashfs-tools`, `xorriso`, `grub2-common`, `grub-pc-bin`, `grub-efi-amd64-bin`, `grub-efi-amd64-signed`, `shim-signed`, `mtools`, `dosfstools` (profil `iso`) |
| Tests en VM | `qemu-system-x86`, `qemu-utils`, `ovmf` (profil `vm`) |

**[vérifié]** les 40 paquets des manifestes existent dans resolute
(`./scripts/check-deps.sh --profile all --available`, aussi exécuté par la CI).

## 4. Interfaces entre modules

| Interface | Format | Producteur → consommateurs | Règle de compatibilité |
|---|---|---|---|
| `aurion.conf` | `AURION_KEY="value"` validé | racine → scripts, `aurion-base-files`, Calamares, tests | ajout de clés libre ; renommage = changement majeur |
| Palette | `branding/palette/aurion-colors.json`, champ `version` | `branding/` → générateur | rupture = `version` + 1, générateur refuse une version inconnue |
| Générateur de thèmes | `python3 branding/tools/generate.py --out DIR` ; sortie déterministe | `branding/` → `desktop/`, `installer/`, Plymouth | fichiers de référence (*golden files*) testés |
| Ressources installées | `/usr/share/aurion/branding/{logo,wallpapers}/…` | `aurion-branding` → SDDM, Calamares, Plymouth, look-and-feel | chemins documentés dans `branding/README.md`, jamais lus dans le dépôt source |
| Réglages KDE | clés KConfig dans `/etc/xdg/*rc` | `aurion-settings` → session Plasma | identifiant du look-and-feel `org.aurion.desktop` stable |
| Dépôt APT | `deb822`, signature GPG, suite `resolute`, composant `main` | CI → systèmes installés | clé publique livrée par `aurion-archive-keyring` |
| Paquets → ISO | `out/debs/*.deb` + index `apt-ftparchive` | `build-packages.sh` → `build-iso.sh` | le build ISO n'utilise que ce dépôt local et l'archive Ubuntu |
| Live → installateur | `casper/filesystem.manifest-remove` | `build-iso.sh` → Calamares (`packages` module) | liste générée, testée |

## 5. Étapes de compilation

### 5.1 Hôte de build

- **Ubuntu 26.04** natif, ou conteneur `ubuntu:26.04` privilégié (montages
  `proc`/`sys`/`dev` et périphériques loop requis pour l'ISO).
- **[vérifié]** le `debootstrap` d'Ubuntu 24.04 (1.0.134) ne connaît pas
  `resolute`. Il fonctionne seulement avec le script `gutsy` passé
  explicitement : l'hôte de référence est donc 26.04.
- 30 Gio de disque libre, 4 Gio de RAM.

### 5.2 Chaîne

| # | Étape | Commande prévue | Sortie |
|---|---|---|---|
| 1 | Génération des ressources | `python3 branding/tools/generate.py --out build/generated` | `.colors`, SVG recolorés, `theme.qml` de tokens |
| 2 | Paquets | `scripts/build-packages.sh` : `dpkg-buildpackage -us -uc -b` puis `lintian` pour chaque paquet source | `out/debs/*.deb` |
| 3 | Dépôt local | `apt-ftparchive` sur `out/debs/` (non signé, utilisé uniquement pendant le build ; dépôt signé en phase 8) | `build/iso/repo/` |
| 4 | Rootfs | `debootstrap resolute` ; chroot : `installer/iso/packages.list` (`linux-generic`, `casper`, `aurion-desktop`, applications), services bloqués par `policy-rc.d` ; `casper.conf`, nettoyage (`apt clean`, `machine-id` vide), initramfs avec casper vérifié par `lsinitramfs` | `build/iso/chroot/` |
| 5 | Image live | `mksquashfs` (zstd), `filesystem.manifest`, `filesystem.size`, noyau et initrd dans `casper/`, `.disk/info` | `build/iso/image/casper/` |
| 6 | Démarrage | BIOS : `grub-mkimage -O i386-pc-eltorito` + modules ; UEFI : `shimx64.efi.signed.latest` → `EFI/boot/bootx64.efi`, `mmx64.efi`, `gcdx64.efi.signed` → `grubx64.efi` (GRUB pour CD signé, trouve `/boot/grub/grub.cfg` via `/.disk/info`) ; `efi.img` via `mkfs.vfat` + `mcopy` | `build/iso/image/{boot,EFI}` |
| 7 | ISO | `md5sum.txt` (pour `casper-md5check`), `xorriso -as mkisofs` hybride MBR + GPT avec partition EFI ajoutée ; `.sha256` | `out/aurion-<version>-amd64.iso` |

`filesystem.manifest-remove` (paquets live retirés après installation) sera
produit en phase 7 avec Calamares.

`scripts/build-iso.sh` enchaîne les étapes 3 à 7 et repart d'un répertoire de travail vide à chaque build. Les
versions des paquets installés sont enregistrées (`filesystem.manifest`) pour
la traçabilité. Pour la reproductibilité : `SOURCE_DATE_EPOCH` fixé, et
possibilité de figer l'archive à une date avec `snapshot.ubuntu.com`.

### 5.3 Outil de construction de l'ISO (décision D5)

| Option | Avantages | Inconvénients |
|---|---|---|
| **A. Script maison** `debootstrap` + `casper` + `xorriso` (recommandée) | transparent, chaque étape testable, aucune dépendance à l'infrastructure Launchpad, déjà validé en partie (rootfs 26.04 construit) | plus de code à maintenir |
| B. `livecd-rootfs` 26.04.37 (outil officiel Ubuntu) | même chaîne que les images officielles | pensé pour Launchpad (*seeds*, `germinate`), configuration lourde à adapter |
| C. `live-build` 3.0~a57 (version Ubuntu) | outil connu | version Ubuntu très ancienne et dédiée à `livecd-rootfs` |

## 6. Tests

| Niveau | Outil | Ce qui est vérifié | Quand |
|---|---|---|---|
| Dépôt | `unittest`, ShellCheck, yamllint, actionlint | scripts, configuration, palette, workflows | chaque push ✅ |
| Manifestes | `check-deps.sh --available` dans `ubuntu:26.04` | tous les paquets existent dans resolute | chaque push ✅ |
| Générateur | `unittest` + fichiers de référence | sortie déterministe, format `.colors` valide, contraste WCAG AA | chaque push |
| Paquets | `lintian` | politique Debian, aucune erreur E/W non justifiée | chaque push |
| Installation des paquets | conteneur `ubuntu:26.04` propre | installation, réinstallation de `base-files` (diversion conservée), mise à jour, suppression (fichiers Ubuntu restaurés), purge | chaque push |
| Dérive Kubuntu | script qui compare `kubuntu-desktop` et `aurion-desktop` | nouveaux paquets Kubuntu signalés | hebdomadaire |
| QML | `/usr/lib/qt6/bin/qmllint`, `qmltestrunner` avec `QT_QPA_PLATFORM=offscreen` | syntaxe, imports, composants | chaque push |
| KPackage | `kpackagetool6 --install` dans un préfixe temporaire | métadonnées du look-and-feel, du thème et des fonds d'écran | chaque push |
| ISO (structure) | `xorriso -indev … -report_el_torito`, `unsquashfs -l` | entrées BIOS/UEFI, fichiers `casper/`, manifestes, sommes SHA-256 | build ISO |
| Démarrage | QEMU : BIOS, OVMF UEFI, OVMF Secure Boot ; console série | session live atteint `graphical.target` ; SDDM et Plasma démarrent | nocturne + release |
| Installation | Calamares dans QEMU | installation disque entier (avec et sans LUKS), premier démarrage | release (manuel au départ, cf. R7) |

## 7. Risques

| # | Risque | Impact | Mesure |
|---|---|---|---|
| R1 | Les paquets KDE sont dans *universe* : support de l'équipe Kubuntu sur 3 ans (jusqu'en avril 2029), pas de suivi de sécurité Canonical standard | Moyen | Suivre les mises à jour de Kubuntu, documenter la durée de support |
| R2 | Plasma 6 sous Wayland par défaut : `kubuntu-desktop` n'installe que `plasma-session-wayland` ; `kwin-x11` 6.6.4 existe à part | Moyen | **Wayland uniquement par défaut** ; pilotes NVIDIA récents via `ubuntu-drivers` ; X11 non installé (décision à confirmer) |
| R3 | Liste du méta-paquet à maintenir à la main (cf. §2.2) | Moyen | Test de dérive hebdomadaire |
| R4 | Diversion de fichiers de `base-files` (`os-release`) | Moyen → **traité** | Phase 3 : deux défauts trouvés et corrigés par les tests (conffiles supprimés à la purge ; python-apt sans modèle « aurion » cassant `add-apt-repository`). Cycle de vie testé en CI à chaque push |
| R5 | Secure Boot : seuls le shim, le GRUB et le noyau signés par Canonical démarrent ; le GRUB signé lit sa configuration dans `/EFI/ubuntu/` | Moyen | Paquets signés non modifiés ; test OVMF Secure Boot |
| R6 | Coins arrondis | Moyen → **levé** | Breeze 6.6 (KDecoration3) propose `RoundedCorners` : coins du haut et du bas arrondis, vérifié par capture dans une session réelle. Rayon fixé par Breeze |
| R7 | Pas de mode d'installation sans surveillance officiel dans Calamares | Moyen | Liste de vérification manuelle pour chaque release, automatisation (QEMU + QMP ou openQA) à étudier |
| R8 | Firefox est fourni en snap par Ubuntu (`snapd` dans l'ISO) | Faible → **traité** | Phase 8 : Firefox en .deb depuis le dépôt APT officiel de Mozilla (`aurion-mozilla-apt-source`), pas de snapd ; dépend de la disponibilité de packages.mozilla.org pour les mises à jour |
| R9 | `/usr/bin/qmllint` appartient à `qtchooser` (outils Qt 5) | Faible | Appeler `/usr/lib/qt6/bin/qmllint` explicitement |
| R10 | Clé GPG du dépôt : création, conservation, rotation | Élevé (sécurité) → **traité** | Phase 8 : `scripts/make-signing-key.sh` sur la machine du mainteneur (clé principale Ed25519 hors ligne, sous-clé de signature dans les *secrets* GitHub), jamais générée par la CI ni stockée dans le dépôt ; rotation : nouvelle sous-clé, `aurion-archive-keyring` mis à jour avant l'ancienne expiration (`docs/RELEASE.md`) |
| R11 | Marques : pas de présentation comme « Ubuntu » ou « Kubuntu », pas de ressemblance trompeuse avec Windows | Moyen (juridique) | Branding original, mention « basé sur Ubuntu » uniquement |
| R12 | Builds d'ISO en CI : runner sans 26.04 natif, ~14 Gio de disque, root nécessaire | Moyen | `docker run --privileged ubuntu:26.04`, nettoyage du runner, ou runner auto-hébergé |

## 8. Découpage des phases suivantes

| Phase | Contenu | Critères d'acceptation |
|---|---|---|
| **3 — Infrastructure de paquets** ✅ | `scripts/build-packages.sh`, `scripts/test-packages.sh`, `aurion-base-files`, `aurion-settings` (session), `aurion-desktop` (méta), `lintian` et cycle de vie en CI | atteint : installation, réinstallation de `base-files`, mise à jour, suppression (fichiers Ubuntu restaurés à l'identique), purge ; `add-apt-repository`/PPA fonctionnels ; `aurion-desktop` résolu sans marque Kubuntu |
| 4 — Identité ✅ | logo, générateurs, `aurion-branding` (logo, icône, fonds d'écran, Plymouth), `aurion-plasma-theme` (couleurs), défauts visuels d'`aurion-settings` | atteint : schémas reconnus par `plasma-apply-colorscheme`, contraste AA mesuré sur les fichiers générés, Plymouth AURION par défaut et restitué à la suppression ; rendu réel au démarrage vérifié en phase 6 (après correction : images du thème copiées, les liens étaient cassés dans l'initramfs) |
| 5 — Bureau ✅ | `aurion-look-and-feel` (panneau, lanceur, splash), thèmes Plasma, décoration, `aurion-sddm-theme` | atteint : `qmllint` (Qt 6) et `kpackagetool6` passent ; captures dans une vraie session Plasma 6.6 (mise en page, couleurs, menu, coins arrondis, passage en clair, splash, écran de connexion). Pas de `qmltestrunner` : le QML livré ne contient aucune logique propre à tester unitairement (splash déclaratif, écran de connexion Breeze inchangé) |
| 6 — ISO ✅ | `scripts/build-iso.sh`, dépôt local, tests de structure et de démarrage QEMU BIOS / UEFI / Secure Boot | atteint : l'ISO 0.1.0 (1,9 Gio) démarre en session live Plasma Wayland dans les trois modes (`scripts/test-iso.py`, 40 vérifications, `SecureBoot=1` en mode Secure Boot, aucune unité en échec ni plantage) ; écran de démarrage AURION vérifié par captures. Testé en émulation TCG, puis avec KVM sur GitHub par le workflow `Release` (mêmes tests de démarrage, 5 décembre 2026) |
| 7 — Installateur ✅ | `aurion-calamares-settings` (séquence, branding, diaporama, chargeur hors ligne) ; les paquets live sont retirés par le module `packages` de Calamares (à la place d'un `filesystem.manifest-remove`) | atteint : installation complète pilotée dans QEMU (`scripts/test-install.py`) en BIOS, UEFI et Secure Boot, « Effacer le disque », sans réseau requis ; premier démarrage du disque seul : aucun paquet live, initramfs sans casper, chargeur selon le micrologiciel, Secure Boot actif, menu « AURION OS », SDDM puis session Plasma Wayland, aucune unité en échec ni plantage. Testé en émulation TCG ; le chiffrement LUKS2 est configuré mais pas encore couvert par le test automatique |
| 8 — Publication ✅ | `aurion-archive-keyring`, dépôt APT signé publié par la CI, pages `plasma-welcome`, ISO 0.1.0 et `SHA256SUMS` en GitHub Release | atteint : sur le système installé (BIOS, UEFI, Secure Boot), `apt update` vérifie la signature du dépôt AURION avec la seule clé `aurion-archive-keyring` puis `apt upgrade` installe une version plus récente d'un paquet AURION ; Firefox de Mozilla sans snap ; Centre d'accueil et pages AURION sans erreur QML (captures). Testé en émulation TCG avec une clé de test, puis le 5 décembre 2026 par le workflow `Release` sur GitHub (KVM) avec la clé du mainteneur (`9E94381F11BB1C5A81572F54583E9DD510D9C23E`) : construction, tests de démarrage et d'installation dans les trois modes, dépôt publié sur Pages (`apt update` vérifié depuis l'adresse publique), Release `v0.1.0` en brouillon |

## 9. Décisions à valider

| # | Question | Recommandation |
|---|---|---|
| D5 | Outil de construction de l'ISO | **A. Script maison** `debootstrap` + `casper` + `xorriso` |
| D8 | Snap / Firefox | Révisée en phase 8 (validée) : Firefox en .deb depuis le dépôt de Mozilla, sans snap |
| D9 | Session X11 | Wayland uniquement par défaut |
| D10 | Application d'accueil | Personnaliser `plasma-welcome` plutôt que développer une application |
| D11 | Clé GPG du dépôt (phase 8) | Créée par le mainteneur du projet, jamais générée ni stockée par la CI |
