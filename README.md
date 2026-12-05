# AURION OS

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="branding/logo/aurion-logo-on-dark.svg">
    <img src="branding/logo/aurion-logo-on-light.svg" alt="AURION OS" height="96">
  </picture>
</p>

> **A new generation of computing.**

AURION OS est une distribution Linux de bureau basée sur **Ubuntu 26.04 LTS** et
**KDE Plasma**, avec une identité visuelle et des composants propres (Qt/QML),
pensée pour offrir une expérience moderne, fluide et professionnelle sur les
ordinateurs de bureau et portables.

| | |
|---|---|
| **Statut** | Phase 8 — publication : dépôt APT signé, Firefox de Mozilla, Centre d'accueil ; mise à jour APT d'un système installé vérifiée en BIOS, UEFI et Secure Boot |
| **Version** | 0.1.0 (développement) — nom de code `lumen` |
| **Base** | Ubuntu 26.04 LTS « resolute », amd64 |
| **Bureau** | KDE Plasma 6.6 / Qt 6.10 / KF 6.24 (paquets Ubuntu 26.04), session Wayland |
| **Licence** | GPL-3.0-or-later (code) — voir [LICENSE](LICENSE) |

> ⚠️ Le projet est jeune : ce dépôt contient l'architecture, les outils de
> vérification, l'intégration continue, l'identité visuelle, le bureau AURION
> (panneau centré, thèmes clair et sombre, coins arrondis, écran de
> connexion), une image ISO live avec l'installateur Calamares, Firefox (.deb
> de Mozilla) et le Centre d'accueil, ainsi que la chaîne de publication
> (dépôt APT signé, GitHub Release). La version 0.1.0 a été construite,
> testée et signée par la CI : dépôt APT sur
> <https://jelool-ui.github.io/Aura-OS/>, ISO et `SHA256SUMS` signés dans la
> GitHub Release `v0.1.0`. Voir [docs/RELEASE.md](docs/RELEASE.md) et
> [docs/TECHNICAL_PLAN.md](docs/TECHNICAL_PLAN.md) §8.

## Organisation du dépôt

```
.
├── aurion.conf            Configuration centrale (identité, base, versions)
├── Makefile               Points d'entrée développeur (make help)
├── system/                Paquets système : os-release, dépôts APT, réglages
├── desktop/               Personnalisation Plasma : thème, look-and-feel, QML
├── branding/              Identité graphique : palette, logos, fonds, polices
├── installer/             Configuration et branding de Calamares
├── applications/          Applications AURION (Qt/QML, C++/Python)
├── scripts/               Scripts de vérification et (plus tard) de build
│   ├── lib/common.sh      Fonctions partagées
│   └── deps/*.list        Manifestes de dépendances par profil
├── tests/                 Suite de tests (Python unittest, stdlib uniquement)
├── docs/                  Documentation technique
└── .github/workflows/     Intégration continue (GitHub Actions)
```

Chaque dossier contient un `README.md` décrivant son rôle, ses entrées/sorties
et son état d'avancement.

## Démarrage rapide

Prérequis : un hôte **Ubuntu 26.04** amd64 (un autre hôte Debian/Ubuntu suffit
pour les vérifications, avec un avertissement).

```bash
git clone https://github.com/jelool-ui/Aura-OS.git
```

```bash
cd Aura-OS
```

```bash
make env     # audit de la machine (OS, architecture, disque, Git)
```

```bash
make deps    # vérifie les outils requis (profils core + lint)
```

Installer automatiquement ce qui manque :

```bash
./scripts/check-deps.sh --profile core --profile lint --install
```

Lancer toutes les vérifications exécutées par la CI :

```bash
make check
```

Construire les paquets `aurion-*` (profil `packaging` requis) :

```bash
make packages
```

Voir [docs/BUILD.md](docs/BUILD.md) pour le détail des commandes et des profils
de dépendances.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — composants, interfaces entre modules, chaîne de build
- [docs/TECHNICAL_PLAN.md](docs/TECHNICAL_PLAN.md) — plan technique : paquets, build, tests, risques, phases
- [docs/CODING_CONVENTIONS.md](docs/CODING_CONVENTIONS.md) — conventions de code et de contribution
- [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md) — dépendances (versions resolute) et licences
- [docs/BUILD.md](docs/BUILD.md) — commandes d'installation, de vérification et de test
- [CHANGELOG.md](CHANGELOG.md) — historique des versions

## Licences et marques

- Le code du projet est distribué sous **GPL-3.0-or-later**.
- Les ressources graphiques originales (dossier `branding/`) sont publiées
  sous **CC BY-SA 4.0** (`branding/LICENSE-CC-BY-SA-4.0.txt`) ; le nom et le logo « AURION OS » restent des signes
  distinctifs du projet.
- AURION OS redistribue des logiciels tiers (Ubuntu, KDE, Calamares…) sous
  leurs licences respectives. Aucun logo, marque ou ressource propriétaire de
  Microsoft ou d'autres éditeurs n'est utilisé.
- AURION OS n'est ni affilié à, ni approuvé par Canonical, KDE e.V. ou
  Microsoft.
