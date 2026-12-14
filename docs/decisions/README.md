# Décisions

Une fiche par choix structurant : le contexte, ce qui a été essayé, les mesures, la décision.

- Une fiche est **datée et ne se réécrit pas**. Si une décision change, on ajoute une fiche
  qui dit laquelle elle remplace, et on note « remplacée par NNN » en tête de l'ancienne.
- Lire ces fiches **avant** de proposer une nouvelle approche de génération ou de toucher à
  la chaîne audio : la plupart des idées évidentes ont déjà été essayées et mesurées.
- Ce qui reste à faire n'est pas ici : c'est dans les issues GitHub.

| Fiche | Décision |
|---|---|
| [001](001-prises-completes-plutot-que-pistes.md) | Générer des prises complètes du morceau, pas des pistes isolées |
| [002](002-moteurs-en-sous-processus.md) | YuE2 et SheetSage2 tournent hors du processus d'arr |
| [003](003-chaine-audio-studio.md) | Capturer sur les entrées de la table, jouer et enregistrer en duplex |
| [004](004-calage-des-prises.md) | Mesurer le calage d'une prise au lieu de le supposer |
| [005](005-volume-des-captures.md) | Un seul gain vers une cible de volume pour chaque capture |
| [006](006-calage-par-sections.md) | Caler une prise par section, avec des réglages mémorisés (remplace la mesure de 004) |
| [007](007-provenance-des-modeles.md) | Les poids viennent de Hugging Face ; audio.cpp suit sa release officielle, version fixable |
| [008](008-grille-de-reference.md) | Une seule grille de mesures, celle d'`arr analyze` ; les accords transcrits y sont replacés |
| [009](009-antiseche-portee-par-le-morceau.md) | L'antisèche de scène vit dans le projet : proposition déduite, puis `sheet.toml` qui fait foi |
| [010](010-sections-sur-les-mesures.md) | Les bornes des sections tombent sur les mesures de référence, lissées du pas de 20 ms |
| [011](011-pilotage-midi-des-pedales.md) | Le MIDI des pédales passe par le séquenceur ALSA (`aplaymidi`, `aseqdump`), et seul le compteur du noyau prouve une sortie |
| [012](012-fichier-chordpro-standard.md) | Le prompteur de scène lit un fichier ChordPro standard, une grille par passage, écrit en entier par arr |
| [013](013-mesures-regulieres.md) | La grille d'accords pose une barre tous les N temps ; une mesure courte ne reste que là où les barres se décalent vraiment |
| [014](014-transport-midi.md) | `arr play --clock` envoie horloge et transport sur un port virtuel tenu ouvert, sur les mesures du `.cho`, à l'heure où le son sort |
| [015](015-temps-entendus-deux-fois.md) | Un temps entendu deux fois par beat_this compte pour un, partout où la grille est lue ; `analysis.json` reste brut |
| [016](016-passages-de-reference.md) | Une frappe est datée à l'instant où elle s'entendait ; des barres tapées notent la grille (`scripts/grid_score.py`). La commande est remplacée par la fiche 019 |
| [017](017-temps-manques.md) | Un temps manqué par beat_this est comblé là où son activation en garde la trace ; `arr analyze` garde les activations |
| [018](018-mesures-douteuses.md) | Une mesure où beat_this a entendu un temps faiblement est marquée dans `arr play` et relue dans `arr review`, jamais corrigée |
| [019](019-couche-de-corrections.md) | Ce que le musicien décide d'un morceau vit dans `review/`, une version par décision, et s'applique à la lecture ; ses barres remplacent celles du détecteur dans le passage tapé, et là seulement |
| [020](020-decompte-du-groupe.md) | Le décompte du groupe compte comme les premières mesures : une numérotation, un passage « Décompte » en tête du `.cho`, Start sur son premier temps |
