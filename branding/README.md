# branding/ — identité graphique

**État : ✅ logo, palette, générateurs, paquet `aurion-branding` (logo, icône, fond d'écran, écran de démarrage).**

Tout ce qui est visuel est **généré** depuis deux sources : la palette
(`palette/aurion-colors.json`) et le symbole dessiné à la main
(`logo/aurion-symbol.svg`). Aucun PNG n'est versionné : ils sont rendus au
moment du build avec `rsvg-convert`. Changer une couleur ou le logo ne demande
donc qu'une modification et un nouveau build.

## Logo

| Fichier | Contenu |
|---|---|
| `logo/aurion-symbol.svg` | **Source** : arche en ogive (un « A », une porte) et soleil qui se lève sur son seuil |
| `logo/aurion-logo-on-dark.svg`, `-on-light.svg` | Symbole et logotype « AURION OS », horizontal |
| `logo/aurion-wordmark-on-dark.svg`, `-on-light.svg` | Logotype seul |
| `logo/aurion-symbol-mono.svg` | Symbole monochrome blanc |

Les lettres du logotype sont des tracés géométriques monoline, sans police : le
rendu est identique partout. Les fichiers dérivés sont produits par
`tools/make-logo.py` ; un test vérifie qu'ils sont à jour.

Règles d'usage : garder le symbole entier (arche et soleil), sans le déformer
ni le recolorer en dehors de la palette ; version claire du logotype sur fond
sombre et inversement ; laisser autour un espace au moins égal à la largeur
d'une jambe de l'arche.

## Palette (version 2)

| Token | Valeur | Usage principal |
|---|---|---|
| `night-900` / `night-800` | `#070D1A` / `#0B1426` | Vues et fenêtres (sombre), écran de démarrage |
| `night-700` / `night-600` | `#121F38` / `#1B2B4B` | Surfaces sombres |
| `electric-500` | `#2F7BFF` | Couleur de la marque |
| `electric-400` / `electric-600` | `#5A97FF` / `#1F5FD6` | Accent et sélection en sombre / en clair |
| `gray-50` … `gray-700`, `white` | `#F5F7FA` … `#3D4757` | Surfaces claires, textes |
| `red-*`, `amber-*`, `green-*`, `violet-*` | — | Erreur, avertissement, succès, liens visités |

Chaque thème (`dark`, `light`) associe ces tokens à des rôles (fenêtre, vue,
texte, accent, sélection…). Toutes les paires listées dans `contrast-pairs`
sont vérifiées au niveau WCAG AA (≥ 4,5:1). Les fichiers KDE générés sont
eux-mêmes contrôlés.

## Générateurs (`tools/`)

| Script | Produit | Consommé par |
|---|---|---|
| `make-logo.py [--check]` | Déclinaisons du logo (versionnées) | `aurion-branding`, écran de démarrage |
| `generate-themes.py --out DIR` | `AurionDark.colors`, `AurionLight.colors`, `kdeglobals` | `aurion-plasma-theme`, `aurion-settings` |
| `make-wallpapers.py --out DIR` | Fond d'écran « AURION Dawn », clair et sombre, 5 définitions (16:9 et 16:10), chacune composée pour son format | `aurion-branding` |
| `make-plymouth.py --out DIR` | Thème Plymouth `two-step` : définition, logo, 60 images du spinner | `aurion-branding` |

Les scripts sont en Python standard et leur sortie est déterministe.

## Paquet `aurion-branding`

| Installé | Rôle |
|---|---|
| `/usr/share/aurion/branding/logo/*.svg` | Fichiers du logo |
| `/usr/share/icons/hicolor/*/apps/aurion-logo.{svg,png}` | Icône `aurion-logo` (référencée par `LOGO=` dans `os-release` et par « À propos de ce système ») |
| `/usr/share/wallpapers/Aurion/` | Fond d'écran KPackage : `images/` (clair) et `images_dark/` (sombre), sélectionnable dans Plasma |
| `/usr/share/plymouth/themes/aurion/` | Écran de démarrage, enregistré comme `default.plymouth` (priorité 150, au-dessus de `bgrt` d'Ubuntu à 110), initramfs régénéré par trigger |

La boîte de saisie du mot de passe au démarrage (disque chiffré) réutilise les
images neutres de `plymouth-theme-spinner` (GPL-2+), copiées dans le thème à la
construction du paquet, avec les mêmes comportements que sous Ubuntu, y compris
l'affichage de la disposition du clavier. Ce sont de vrais fichiers et non des
liens : l'initramfs ne contient que le dossier du thème, et des liens vers
`../spinner/` y étaient cassés (Plymouth repassait en mode texte au démarrage,
constaté en phase 6 en démarrant l'ISO).

Vérifié dans un système 26.04 : installation, thème Plymouth par défaut,
fichiers présents, puis restitution du thème précédent à la suppression. Le
rendu réel de l'écran de démarrage sera contrôlé au démarrage de l'ISO dans
QEMU (phase 6).

## Licences

- Images (logo, fonds d'écran, écran de démarrage) : **CC BY-SA 4.0**, texte
  complet dans `LICENSE-CC-BY-SA-4.0.txt`. Le nom et le logo « AURION OS »
  identifient le projet.
- Scripts de `tools/` : GPL-3.0-or-later.
- Créations originales : aucun logo, icône, fond d'écran ou police
  propriétaire, et aucune ressource Microsoft.
