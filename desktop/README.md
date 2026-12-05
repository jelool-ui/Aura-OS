# desktop/ — expérience de bureau Plasma

**État : ✅ thèmes globaux, thèmes Plasma, schémas de couleurs, écran de connexion (phase 5).**

AURION OS habille KDE Plasma 6.6 avec ses mécanismes natifs : thème global
(look-and-feel), thème Plasma, schémas de couleurs, décoration Breeze, thème
SDDM. Aucune surcouche ne simule l'interface.

| Paquet | Contenu installé |
|---|---|
| `aurion-look-and-feel` | Thèmes globaux `org.aurion.desktop` (« AURION ») et `org.aurion.light.desktop` (« AURION Light ») dans `/usr/share/plasma/look-and-feel/` : réglages par défaut, script de mise en page, écran de démarrage de session (KSplash), aperçus |
| `aurion-plasma-theme` | Schémas `AurionDark` / `AurionLight` (`/usr/share/color-schemes/`) et thèmes Plasma `aurion` / `aurion-light` (`/usr/share/plasma/desktoptheme/`) |
| `aurion-sddm-theme` | Thème de connexion `aurion` (`/usr/share/sddm/themes/aurion/`) |

## Mise en page par défaut (`aurion-look-and-feel/lookandfeel/layout.js`)

```
┌──────────────────────────────────────────────────────────────┐
│                  fond d'écran « AURION Dawn »                │
│  ╭────────────────────────────────────────────────────────╮  │
│  │ ⟷        [lanceur AURION][tâches…]        ⟷ [⋯][heure]▢│  │
│  ╰────────────────────────────────────────────────────────╯  │
└──────────────────────────────────────────────────────────────┘
```

- Un seul panneau, en bas et flottant, un peu plus haut que celui de KDE.
- Le lanceur (Kickoff, avec l'icône `aurion-logo`) et les tâches épinglées
  (Paramètres, gestionnaire de fichiers, navigateur, Discover) sont placés
  entre deux espaceurs flexibles : Plasma centre ce groupe sur le panneau.
- À droite : zone de notification, horloge, bouton « afficher le bureau ».
- Écrans ultra-larges : panneau limité à la largeur d'un écran 21:9, comme
  dans KDE.
- Le script s'applique aux nouveaux utilisateurs, ou à la demande
  (Paramètres > Thème global > AURION).

## Fenêtres

La décoration reste Breeze, réglée dans `/etc/xdg/breezerc` et
`/etc/xdg/kwinrc` par `aurion-settings` :
- **coins arrondis** en haut et en bas (`RoundedCorners=true`) ;
- contour fin et grande ombre douce ;
- titre centré ;
- menu de fenêtre à gauche, réduire / agrandir / fermer à droite.

Avec Breeze 6.6, l'arrondi des coins est un réglage natif : aucun effet KWin
n'est nécessaire (risque R6 levé). Le rayon est celui de Breeze et n'est pas
configurable.

## Écran de connexion

Le `Main.qml` du thème `aurion` charge **sans le modifier** l'écran de
connexion Breeze, celui que KDE teste : saisie du mot de passe, liste des
comptes, choix de session, disposition du clavier, clavier virtuel,
accessibilité, actions d'alimentation. L'identité AURION passe par
`theme.conf` : fond « AURION Dawn » sombre, couleur et logo affiché quand
l'écran est inactif. S'y ajoute un petit logo AURION en haut à gauche, qui
n'est qu'une image.

Note de test : avec le chargement par `Loader`, Breeze affiche une fois
`SessionButton.qml:18: TypeError`. C'est l'évaluation de
`objectAt(currentIndex)` avant que `currentIndex` soit initialisé. La liaison
se recalcule aussitôt, et la connexion utilise `currentIndex`, défini à la
création. Le comportement est identique à celui de Breeze seul.

## Vérifications réalisées (Ubuntu 26.04, Plasma 6.6.7)

Une vraie session Plasma (KWin et plasmashell sur un serveur X virtuel,
rendu logiciel) a été lancée pour un nouvel utilisateur, avec capture
d'écran :
- la mise en page s'applique seule : panneau flottant, groupe centré, fond
  d'écran AURION ;
- couleurs AURION Dark dans les applications (Paramètres système), menu du
  lanceur, coins arrondis ;
- passage à « AURION Light » avec `plasma-apply-lookandfeel` : fond d'écran,
  panneau et fenêtres clairs ;
- écran de démarrage de session (`ksplashqml --test`) ;
- écran de connexion (`sddm-greeter-qt6 --test-mode`), avec et sans compte
  utilisateur ;
- `kpackagetool6` reconnaît les thèmes globaux, `qmllint` (Qt 6) valide le
  QML.

Les captures sont réalisées sous X11, car le compositing logiciel de KWin
Wayland ne permet pas de capture d'écran sans GPU. AURION OS reste une session
Wayland : le rendu sous Wayland sera contrôlé au démarrage de l'ISO dans QEMU
(phase 6).

À savoir pour les tests : Plasma 6 écrit les valeurs d'un thème global dans
`~/.config/kdedefaults/`, que `startplasma` place en tête de
`XDG_CONFIG_DIRS`. Un test qui démarre plasmashell sans `startplasma` doit
faire de même, sinon les valeurs de `/etc/xdg` l'emportent.
