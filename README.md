# AURION OS

> **A new generation of computing.**

AURION OS est une distribution Linux de bureau basée sur **Ubuntu 24.04 LTS** et
**KDE Plasma**, avec une identité visuelle et des composants propres (Qt/QML),
pensée pour offrir une expérience moderne, fluide et professionnelle sur les
ordinateurs de bureau et portables.

| | |
|---|---|
| **Statut** | Phase 1 — initialisation du dépôt (aucune image ISO n'est encore produite) |
| **Version** | 0.1.0 (développement) — nom de code `lumen` |
| **Base** | Ubuntu 24.04 LTS « noble », amd64 |
| **Bureau** | KDE Plasma 5.27 / Qt 5.15 (paquets Kubuntu 24.04) |
| **Licence** | GPL-3.0-or-later (code) — voir [LICENSE](LICENSE) |

> ⚠️ Le projet est à son tout début : ce dépôt contient l'architecture, les
> conventions, les outils de vérification et l'intégration continue. Les
> composants système, le thème, l'installateur et l'ISO seront développés dans
> les phases suivantes (voir [ARCHITECTURE.md](ARCHITECTURE.md)).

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

Prérequis : un hôte **Ubuntu 24.04** (ou dérivé) amd64.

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

Voir [docs/BUILD.md](docs/BUILD.md) pour le détail des commandes et des profils
de dépendances.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — composants, interfaces entre modules, chaîne de build
- [docs/CODING_CONVENTIONS.md](docs/CODING_CONVENTIONS.md) — conventions de code et de contribution
- [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md) — dépendances, risques et prochaines étapes
- [docs/BUILD.md](docs/BUILD.md) — commandes d'installation, de vérification et de test
- [CHANGELOG.md](CHANGELOG.md) — historique des versions

## Licences et marques

- Le code du projet est distribué sous **GPL-3.0-or-later**.
- Les ressources graphiques originales (dossier `branding/`) seront publiées
  sous **CC BY-SA 4.0** ; le nom et le logo « AURION OS » restent des signes
  distinctifs du projet.
- AURION OS redistribue des logiciels tiers (Ubuntu, KDE, Calamares…) sous
  leurs licences respectives. Aucun logo, marque ou ressource propriétaire de
  Microsoft ou d'autres éditeurs n'est utilisé.
- AURION OS n'est ni affilié à, ni approuvé par Canonical, KDE e.V. ou
  Microsoft.
