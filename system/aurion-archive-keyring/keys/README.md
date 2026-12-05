# Clé publique du dépôt AURION

`aurion-archive-keyring.asc` est la clé publique OpenPGP du dépôt APT,
exportée par le mainteneur avec `scripts/make-signing-key.sh`. Seule la clé
publique est versionnée : la sous-clé de signature est un secret GitHub
(`AURION_SIGNING_KEY`) et la clé principale reste hors ligne, chez le
mainteneur.

Tant que ce fichier n'existe pas, `build-packages.sh` saute le paquet
`aurion-archive-keyring` avec un avertissement, et le workflow de
publication échoue.
