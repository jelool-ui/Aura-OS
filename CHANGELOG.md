# Changelog

Toutes les évolutions notables d'AURION OS sont consignées ici.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le
projet respecte le [versionnage sémantique](https://semver.org/lang/fr/).

## [Non publié]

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
