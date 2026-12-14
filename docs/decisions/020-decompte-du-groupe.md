# 020 — Le décompte du groupe compte comme les premières mesures du morceau

Date : 14 décembre 2026. État : en vigueur. Complète la fiche 014, dont elle change le moment
du Start quand un morceau a un décompte.

## Contexte

Dans le groupe de Cédric, le batteur tient le clic et décrit chaque structure sur ce clic : deux
mesures de décompte, puis le morceau à partir de la mesure 3. Sur scène, son logiciel envoie
Start au premier temps du décompte, et le prompteur de namfoop prend ce temps pour le 1 de la
mesure 1 du fichier ChordPro. Le fichier d'arr commençait au premier temps fort de
l'enregistrement : tout le prompteur avait deux mesures d'avance. En répétition, `arr play
--clock --count-in 2` envoyait Start après le décompte (fiche 014) : scène et répétition ne
s'accordaient pas non plus. Et chaque numéro de section du batteur devait être recompté de deux.

Les numéros de mesure venaient en outre de deux listes : `arr sections set`, `snap` et `arr
lyrics show` comptaient les barres détectées lissées, la grille et le prompteur les barres
régulières (fiche 013). Elles diffèrent sur la moitié des projets.

## Ce que la mesure a montré

Sur les 42 projets de `~/Musique`, lus sans les modifier :

- Aucune borne de section ne bouge : elles sont gardées en secondes. Les numéros affichés
  changent sur 21 projets (jusqu'à 24 barres d'écart sur un morceau de 137 barres détectées)
  et rejoignent ceux de la grille.
- Le décompte d'`arr play` visait la première barre détectée ; il vise désormais la mesure 1 de
  la grille. Il se déplace sur 4 projets, de 2 à 3,8 temps, et reste en place sur les 38 autres.
- La musique commence au plus 1,23 mesure avant la mesure 1 : un décompte de deux mesures
  n'empiète sur aucun enregistrement.

Sur un projet d'essai à 120 à la noire, levée d'un temps, décompte de deux mesures, sur la
sortie virtuelle de `scripts/loopback.sh`, le port relu par un client du séquenceur ALSA :

- `arr play --clock` : Start 0,499 s après le premier top (24 tops : un temps d'horloge seule),
  puis 480 tops pour 2 mesures de décompte et 3 mesures de morceau ; Stop à la fin.
- `-s chorus` : position 48 (mesure 4), puis Continue.
- `--count-in 0` : position 28 (le temps de levée, dernier temps du décompte), puis Continue.
- Intervalle moyen 20,82 ms pour 20,833 attendu.

## Décision

- **Le décompte est un réglage du morceau** : `[song] count_in` de `song.toml`, posé par `arr
  sections set --count-in N` et retiré par `--count-in 0`. Une nouvelle transcription le garde.
- **Une seule numérotation**, celle de la grille d'`arr play` (fiche 013), décalée du décompte :
  la mesure 1 est son premier temps. `arr sections set`, `sections list`, `lyrics show` et `arr
  review` comptent ainsi ; les numéros du batteur se tapent tels quels. Les bornes se posent
  sur les barres de la grille, et `arr sections snap` aussi.
- **Le fichier ChordPro commence par un passage « Décompte »** de N mesures vides, au tempo des
  clics d'`arr play`, qui finit sur la mesure 1 de la grille. La levée tombe dans sa dernière
  mesure et reste un rappel au-dessus du premier passage chanté. Ce passage n'a pas de paroles.
- **`arr play` joue le décompte du morceau** quand la lecture part du début ; `--count-in`
  le remplace, `--count-in 0` le retire. Une lecture par sections n'en a pas par défaut.
- **Avec `--clock`, Start part sur le premier temps du décompte**, après un temps d'horloge
  seule pour que le prompteur prenne le tempo. Sans le décompte joué, la lecture envoie la
  position puis Continue, comme pour tout départ ailleurs que sur la mesure 1.
- **Le décompte d'`arr play` vise la mesure 1 de la grille**, et non plus la première barre
  détectée : ses clics et le passage « Décompte » du prompteur tombent ensemble.
- La section posée sur la première mesure du morceau commence au début de l'enregistrement : sa
  levée se joue avec elle.

## Ce qui a été écarté

- **Refuser un morceau dont la musique commence plus d'un décompte avant la mesure 1.** Rien
  ne casse : les clics se jouent sur ce début, le prompteur montre le décompte, puis la mesure
  qui suit. Et aucun projet n'est dans ce cas.
- **Décaler les numéros sans décompte écrit dans le fichier** : namfoop compte depuis Start, et
  le fichier est sa seule carte des mesures (fiche 012).

## Ce qui n'est pas vérifié

- Le prompteur lui-même, avec le Start du batteur et avec `arr play --clock` : Cédric le regarde.
- À l'oreille, le décompte d'`arr play` sur les 4 projets où il se déplace.
- Le décompte d'`arr record` vise toujours la première barre détectée.
