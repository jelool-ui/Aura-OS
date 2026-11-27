# Changelog

Toutes les évolutions notables d'AURION OS sont consignées ici.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le
projet respecte le [versionnage sémantique](https://semver.org/lang/fr/).

## [Non publié]

### Ajouté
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
