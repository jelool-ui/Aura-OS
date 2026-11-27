# Changelog

Toutes les évolutions notables d'AURION OS sont consignées ici.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le
projet respecte le [versionnage sémantique](https://semver.org/lang/fr/).

## [Non publié]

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
