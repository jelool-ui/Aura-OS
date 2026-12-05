# Publier une version d'AURION OS

Ce guide s'adresse au mainteneur. Une version se compose de :

- le **dépôt APT signé** (paquets `aurion-*`), publié sur GitHub Pages à
  l'adresse `AURION_REPO_URL` (`https://jelool-ui.github.io/Aura-OS/`), d'où
  les systèmes installés reçoivent les mises à jour AURION ;
- l'**ISO** et `SHA256SUMS`, avec sa signature `SHA256SUMS.gpg`, dans une
  GitHub Release (brouillon, que le mainteneur publie).

Les deux sont produits par le workflow `Release`
(`.github/workflows/release.yml`) quand une étiquette `vX.Y.Z` est poussée.

## 1. Une seule fois : la clé du dépôt

Décision D11 : la clé est créée par le mainteneur, sur son ordinateur. Elle
n'est jamais générée par la CI et jamais versionnée.

1. Sur ton ordinateur (Linux, avec `gpg`) ou sur Android avec Termux (voir
   plus bas), depuis une copie du dépôt :

   ```bash
   ./scripts/make-signing-key.sh
   ```

   Le script crée `~/aurion-archive-key/` :
   - une clé principale Ed25519 de certification (10 ans), qui doit rester
     hors ligne ;
   - une sous-clé de signature (3 ans) ;
   - `aurion-archive-keyring.asc` : la clé publique ;
   - `aurion-signing-subkey.asc` : la sous-clé secrète seule.

   Le script demande une phrase de passe dans le terminal, deux fois
   (obligatoire, sauf `--no-passphrase` pour une clé de test). Elle est
   transmise à GnuPG sans fenêtre « pinentry » : le script fonctionne aussi
   en SSH ou dans Termux. En cas d'échec, le dossier à moitié créé est
   supprimé et le script peut être relancé.

   **Android (Termux)** : installe Termux depuis F-Droid (la version du Play
   Store n'est plus mise à jour), puis :

   ```bash
   pkg upgrade -y && pkg install git gnupg
   ```

   ```bash
   git clone https://github.com/jelool-ui/Aura-OS && cd Aura-OS && bash scripts/make-signing-key.sh
   ```

   Si `gpg` répond `libgcrypt is too old`, les paquets ne sont pas tous à
   jour : relance `pkg upgrade -y` (au besoin après `termux-change-repo`).
   Pour sauvegarder le dossier hors du téléphone :
   `termux-setup-storage && cp -r ~/aurion-archive-key ~/storage/downloads/`,
   puis copie-le sur un support externe et efface-le de Téléchargements.

2. Sauvegarde `~/aurion-archive-key/` sur un support hors ligne. Ce dossier
   contient la clé principale et son certificat de révocation
   (`openpgp-revocs.d/`). Retire-le ensuite de l'ordinateur.

3. Sur GitHub, dans *Settings → Secrets and variables → Actions → New
   repository secret*, crée :
   - `AURION_SIGNING_KEY` : le contenu de `aurion-signing-subkey.asc` ;
   - `AURION_SIGNING_PASSPHRASE` : la phrase de passe (si tu en as mis une).

4. Versionne la clé publique, puis pousse le commit :

   ```bash
   cp ~/aurion-archive-key/aurion-archive-keyring.asc system/aurion-archive-keyring/keys/
   ```

   ```bash
   git add system/aurion-archive-keyring/keys/aurion-archive-keyring.asc
   ```

   ```bash
   git commit -m "Archive public key"
   ```

   Dès lors, `build-packages.sh` construit `aurion-archive-keyring` et
   `aurion-apt-source`, et l'ISO active le dépôt AURION.

Rotation : à l'expiration de la sous-clé, recrée une sous-clé avec la clé
principale (`gpg --quick-add-key <empreinte> ed25519 sign 3y`). Exporte-la
dans le secret et republie la clé publique ; le paquet
`aurion-archive-keyring` la diffuse alors aux systèmes installés.

## 2. Une seule fois : rendre le dépôt public et activer Pages

Décision de la phase 8 : les systèmes installés doivent télécharger le dépôt
APT sans compte GitHub.

1. *Settings → General → Danger Zone → Change visibility → Public*.
   Vérifie d'abord qu'aucun secret n'est versionné : la CI le contrôle à
   chaque push (`Validate`, étape *Check for committed secrets*).
2. *Settings → Pages → Build and deployment → Source : GitHub Actions*.
3. *Settings → Environments → github-pages → Deployment branches and tags* :
   ajoute une règle d'étiquette (*Add deployment branch or tag rule*, type
   *Tag*) avec le motif `v*`. Par défaut, l'environnement `github-pages` créé
   par GitHub n'accepte que la branche par défaut, et le déploiement du dépôt
   APT lancé par une étiquette `vX.Y.Z` serait refusé (*not allowed to deploy
   to github-pages due to environment protection rules*).

## 3. À chaque version

1. Mets à jour `AURION_VERSION` dans `aurion.conf`, les `debian/changelog`
   des paquets modifiés et `CHANGELOG.md`.
2. Vérifie que `Validate` est vert sur la branche principale.
3. Crée l'étiquette, puis pousse-la :

   ```bash
   git tag -a v0.1.0 -m "AURION OS 0.1.0"
   ```

   ```bash
   git push origin v0.1.0
   ```

4. Le workflow `Release` (2 à 4 heures) :
   - construit les paquets (`AURION_RELEASE=1` : la clé publique est
     obligatoire) et l'ISO, qui doit faire moins de 2 Gio (limite d'un
     fichier de Release GitHub) ;
   - signe le dépôt (`scripts/publish-repo.sh`, vérifié avec la clé
     publique) et `SHA256SUMS` ;
   - teste l'ISO : démarrage et installation en UEFI, Secure Boot et BIOS ;
   - crée la Release **en brouillon** avec l'ISO, `SHA256SUMS`,
     `SHA256SUMS.gpg` et la clé publique ;
   - déploie le dépôt APT sur GitHub Pages.
5. Vérifie le brouillon (*Releases*), puis publie-le.

## Republier le dépôt APT sans nouvelle version

Le workflow `Pages` (`.github/workflows/pages.yml`) reconstruit les paquets
`aurion-*` de la branche choisie, signe le dépôt avec le secret
`AURION_SIGNING_KEY` et le redéploie sur GitHub Pages, avec sa page
d'accueil. Il ne touche ni à l'ISO ni aux Releases.

*Actions → Pages → Run workflow*, branche `main`.

Les paquets sont reproductibles : `build-packages.sh` date chaque paquet du
dernier commit qui a modifié ses sources et donne cette date à tous ses
fichiers, si bien que les mêmes sources donnent les mêmes `.deb`, octet pour
octet, quelle que soit la date d'extraction des fichiers ou les commits
faits ailleurs dans le dépôt. Republier sans changer les sources d'un paquet
ne propose donc aucune mise à jour. Pour livrer un paquet modifié, augmente
sa version (`debian/changelog`) avant de republier.

Exception unique : les paquets 0.1.0 ont été publiés avant cette règle. La
première republication les remplace par des `.deb` de même version mais
d'octets différents ; les systèmes installés ne les réinstallent pas (même
version) et ne voient aucun changement.

## Vérifier une version publiée

Sur n'importe quel ordinateur :

```bash
gpg --import aurion-archive-keyring.asc
```

```bash
gpg --verify SHA256SUMS.gpg SHA256SUMS
```

```bash
sha256sum -c SHA256SUMS
```

Sur un système AURION installé :

```bash
sudo apt update
```

La ligne `https://jelool-ui.github.io/Aura-OS resolute InRelease` doit
apparaître sans avertissement.

## Tests du dépôt sans la vraie clé

- `scripts/test-repo.sh --yes` (CI) : clé jetable, dépôt servi en local,
  `apt update` vérifié, mise à jour, refus d'un index modifié et d'une
  signature étrangère.
- `scripts/test-install.py --repo DIR` : le système installé depuis l'ISO
  se met à jour depuis un dépôt signé servi par l'hôte. Le dépôt doit être
  signé avec la clé de l'`aurion-archive-keyring` de l'ISO.
