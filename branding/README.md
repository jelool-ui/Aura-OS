# branding/ — identité graphique

**État : ✅ palette de couleurs ; 🟡 logos, fonds d'écran, Plymouth à créer.**

## Contenu actuel

| Fichier | Description |
|---|---|
| `palette/aurion-colors.json` | Tokens de design : couleurs de base (bleu nuit, bleu électrique, blanc, gris), rôles des thèmes `dark` et `light`, paires de contraste vérifiées, rayons des coins, polices |

### Palette

| Token | Valeur | Usage principal |
|---|---|---|
| `night-800` | `#0B1426` | Fond de fenêtre (sombre), texte (clair) |
| `night-700` / `night-600` | `#121F38` / `#1B2B4B` | Surfaces sombres |
| `electric-500` | `#2F7BFF` | Couleur d'accent de la marque |
| `electric-400` / `electric-600` | `#5A97FF` / `#1F5FD6` | Accent lisible en sombre / en clair |
| `gray-50` … `gray-700` | `#F5F7FA` … `#3D4757` | Surfaces claires, textes secondaires |

Chaque paire texte/fond déclarée dans `contrast-pairs` est vérifiée par
`tests/test_branding.py` : ratio ≥ 4.5:1 (WCAG 2.x niveau AA) dans les deux
thèmes. Polices : Inter (interface) et JetBrains Mono (monospace), sous licence
OFL et disponibles dans les dépôts resolute (`fonts-inter`,
`fonts-jetbrains-mono`).

## Interfaces

- `aurion-colors.json` est **la** source de vérité : les schémas KDE, Kvantum,
  SDDM, Calamares et Plymouth en seront générés (phase 3+), jamais recopiés à la
  main. Toute modification incompatible incrémente le champ `version`.
- Paquet prévu `aurion-branding` : ressources installées sous
  `/usr/share/aurion/branding/`.

## Règles

- Créations originales uniquement ; aucun logo, icône, fond d'écran ou police
  propriétaire (Microsoft ou autre).
- Ressources graphiques sous CC BY-SA 4.0 ; sources vectorielles (SVG)
  versionnées à côté des exports.
