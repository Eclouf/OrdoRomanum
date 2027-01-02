# Tests

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

Ni réseau ni Perl. Vérifié sous Windows avec Python 3.13 et 3.15.

## Lire le résultat

- `passed` : comportement juste, à conserver.
- `xfailed` : défaut connu ; la raison indique l'étape qui doit le corriger (`pytest -rx` pour la liste).
- `XPASS(strict)` : un défaut connu est corrigé. Retirer la marque `xfail` du test.

`test_moteur.py` compare chaque jour de huit années à Divinum Officium : office, classe, commémoraisons, vêpres.
`ECARTS` y liste les seuls jours où le projet s'en sépare, avec le numéro des Rubriques générales qui le justifie.
Ne rien y ajouter sans cette justification. `test_rubriques.py` vérifie les règles seules, fêtes propres comprises.

`test_office.py` compare de même chaque partie de chaque heure (psaumes, antiennes, leçons, oraisons…) aux offices
complets de quatre années. 2038 n'a servi à écrire aucune règle : c'est l'année témoin.
`test_messe.py` fait de même pour chaque partie de la messe. `test_abrege.py` vérifie le mode simple.

`test_rubriques_1955.py` fait de même pour l'ordo de 1955 (office, mémoires, vêpres, sur cinq années). La version
« Reduced - 1955 » de Divinum Officium est approchée : elle reprend la table des transferts de 1960. Ses écarts sont
donc plus nombreux ; `ECARTS` les range par cause, chacune avec le texte qui tranche.
`test_office_1955.py` et `test_messe_1955.py` comparent les heures et la messe de 1955, sur trois années. Leur fonction
`raison` nomme le texte qui justifie chaque écart ; un écart sans raison fait échouer le test. Ce que le décret garde et
que « Reduced - 1955 » a perdu (leçon brève de prime, dimanches des anciennes octaves, octave de Noël) se vérifie sur
les offices de 1954.

`test_rubriques_1954.py` compare l'ordo de 1954 au calendrier du missel de 1957, qui est encore celui d'avant le décret,
puis à « Divino Afflatu - 1954 » : office, mémoires et vêpres sur cinq années, titre et ordre de chaque mémoire de
laudes et de vêpres sur trois. `ECARTS` range les écarts par cause, avec le texte qui tranche.
`test_office_1954.py` et `test_messe_1954.py` comparent de même les heures et la messe de 1954, sur ces trois années ;
chaque écart a sa `raison`.

`test_rubriques_1939.py` compare l'ordo, les heures et la messe de 1939 au calendrier d'un missel de janvier 1939, puis à
« Divino Afflatu - 1939 ». Les règles sont celles de 1954 : ce que les tests de 1954 justifient l'est aussi, et ses
tables ne listent que les jours en plus, avec le livre qui tranche.

`test_rubriques_1906.py` compare l'ordo de 1906 à un bréviaire de cette année-là : son calendrier, jour par jour, et ce
qu'il dit des vêpres à la fin de 135 offices. Viennent ensuite « Tridentine - 1906 », sur cinq années, et ses mémoires de
laudes et de vêpres, sur trois. Les heures et la messe de 1906 ne sont pas encore faites.

## Fichiers de référence

`reference/divinum_officium/` contient des résultats figés du projet
[Divinum Officium](https://github.com/DivinumOfficium/divinum-officium) (licence MIT, jointe),
commit `12e1f4aa3d54dd2c6ba338758ef51cd54d8171c7`. Ils servent à vérifier, pas à faire tourner l'application.

- `<rubrique>/<année>.tsv` : un jour par ligne. `titre` et `rang` décrivent l'office du jour,
  `origine` dit s'il est du temporal ou du sanctoral, `complement` et `autre` portent les commémoraisons,
  `indications` les vêpres.
- `office_<année>.tsv` (1954, 1955, 1960) : une ligne par heure, une colonne par partie ; textes coupés à 32 caractères.
  Ceux de 1954 ont en plus le suffrage des saints.
- `messe_<année>.tsv` (1954, 1955, 1960) : une ligne par messe, une colonne par partie ; `A:` précède un verset de l'Allelúja.
- `1939/office_<année>.tsv` et `1939/messe_<année>.tsv` : les seules lignes qui diffèrent de celles de 1954 ; `references.py`
  complète avec celles-ci.
- `1906/memoires_<année>.tsv` : une ligne par heure, laudes et vêpres ; les mémoires y sont séparées par « / ».
- `breviaire_1906/calendrier.tsv` et `breviaire_1906/vepres.tsv` (hors de `divinum_officium/`) : le calendrier du bréviaire
  de 1906 et ses indications pour les vêpres, tirés du texte numérisé, erreurs de lecture corrigées.
- `missel_1939/calendrier.tsv` (hors de `divinum_officium/`) : les seuls jours où le calendrier du missel de 1939 diffère de
  celui de 1957, relevés à la lecture des pages (14) à (19).
- `missel_1957/calendrier.tsv` (hors de `divinum_officium/`) : calendrier du missel, un jour par ligne, tiré du texte du
  missel par `outils/extraire_calendrier_1957.py`.
- `semaines_2000_2050.tsv` : code de semaine de chaque date (`Adv1`, `Quad1`, `Pasc0`…) ; jour 0 = dimanche.

| Dossier | Version de Divinum Officium |
|---|---|
| 1888 | Tridentine - 1888 |
| 1906 | Tridentine - 1906 |
| 1939 | Divino Afflatu - 1939 |
| 1954 | Divino Afflatu - 1954 |
| 1955 | Reduced - 1955 |
| 1960 | Rubrics 1960 - 1960 (avec trois années de plus : 2000, 2011, 2023) |

Divinum Officium peut se tromper : en cas d'écart, le texte des rubriques tranche.
Les numéros « RG » cités dans le code sont ceux du Code des rubriques de 1960, latin et français :
<https://ordo.fsspx.org/fr/missal/rubricae/generales>. Autre édition :
<https://www.ceremoniaire.net/pastorale1950/rubriques1960/>. La page « General Rubrics » de Divinum Officium
a perdu le texte du n. 108 et décale ainsi le n. 109.

Pour 1955, les sigles du code renvoient à :

- `CN` : décret *Cum nostra hac aetate*, 23 mars 1955 : <https://bc.radom.pl/Content/38849/kds_1955_3.pdf> (latin),
  <https://www.romanitaspress.com/cum-nostra-hac-aetate> (anglais).
  « Ce qui n'y est pas nommé ne change pas » ;
- `AV` et `RB` : *Additiones et Variationes* et rubriques du bréviaire, que le décret laisse en vigueur ; textes joints à
  Divinum Officium, `web/www/horas/Help/Rubrics/N*.txt`, `Tabellae.txt` et `R*.txt` ;
- `MR` : *Missale Romanum*, édition de 1957 : calendrier et propres.
  <https://www.documentacatholicaomnia.eu/03d/1957-01-17,_Absens,_Missale_Romanum_Ex_Decreto_Sacrosanti_Concilii_Tridentini_Restitutum,_LT.pdf>
- couleurs : rubriques générales du missel, titre XVIII : <http://www.unavoce-ve.it/mr-rubricae=lat.htm>.

Pour 1954, `AV`, `RB` et `MR` de même, et dans le même dossier de Divinum Officium :

- `OCC` et `CONC` : les tables d'occurrence et de concurrence, `occurrence.jpg` et `concurrence.jpg`, recopiées chiffre à
  chiffre dans `controllers/Rubriques1954.py` ;
- `NOT` : `Notanda.txt`, les remarques qui les suivent ;

et dans le missel de 1957 : `AVM`, ses propres *Additiones et Variationes* ; `PR`, la rubrique en tête de chaque préface.

Pour 1939, les mêmes, et les livres d'avant le commun des souverains pontifes (1942), que `models/utils/missel_1939.py` cite :

- `M39` : *Missale Romanum*, Pustet, Ratisbonne, imprimatur du 6 janvier 1939 :
  <https://archive.org/details/bc.radom.pl.Missale_romanum_skaryszew> ;
- `B27` : *Breviarium Romanum*, partie de printemps, 1927 : <https://archive.org/details/breviarium_romanum_pars_verna_1927> ;
- `B31` : *Breviarium Romanum*, Pustet, Ratisbonne, 1931, partie d'automne :
  <https://archive.org/details/bc.radom.pl.Breviarium-romanum-1931>.

Pour 1906, `controllers/Rubriques1906.py` cite `RG`, `OCC`, `CONC`, `NOT` et `PR` de `B06` : *Breviarium Romanum*, 1906,
quatre volumes : <https://archive.org/details/breviariumromanu01cath_0>,
<https://archive.org/details/breviariumromanu02cath_0>, <https://archive.org/details/breviariumromanu03cath_0>,
<https://archive.org/details/breviariumromanu04cath_0>.

`reference/projet/martyrologes.json` contient l'empreinte des 40 martyrologes saisis dans le projet.
Un test échoue si l'un d'eux est modifié.

## Données importées

`test_import_do.py` confronte `models/do/` aux fichiers de référence. Ces deux jeux viennent de chemins différents :
les références sont calculées par Divinum Officium, `models/do/` est lu par `models/utils/do_parser.py`.
Pour refaire l'import et le rapport, avec une copie locale de Divinum Officium :

```
python scripts/import_divinum_officium.py <copie de Divinum Officium>
python scripts/comparer_fiches_do.py
```

`python scripts/appliquer_corrections_do.py` applique le tableau validé aux fiches et note chaque valeur remplacée
dans `doc/import/journal.csv`. Relancer ensuite `comparer_fiches_do.py`.

`python scripts/completer_couleurs.py` met aux fiches la couleur demandée par les rubriques.

L'import corrige les secrètes du 6 mai et du 18 août, où Divinum Officium renvoie au mauvais commun (`SECRETES`, d'après
le missel de 1957), et le sixième répons du quatrième dimanche d'août, renvoyé au cinquième (`REPONS`, rubriques du
bréviaire, XXVII, 6). Pour 1939, il rend aux saints papes la messe et l'homélie qu'ils avaient avant 1942, à saint Pierre
ses chants, et à l'octave de l'Assomption la messe d'avant 1950 (`models/utils/missel_1939.py`). Deux homélies, les
13 juillet et 31 décembre, se déduisent de l'évangile du missel : aucun bréviaire d'été ou d'hiver d'avant 1942 n'a été lu.

L'import remplace `models/do/`. Le rapport conserve les décisions écrites dans `doc/import/corrections.csv`.

## Mettre à jour les références

Opération rare, hors du projet, avec Perl et une copie de Divinum Officium :

1. `perl web/cgi-bin/horas/kalendar.pl 'kmonth=14&kyear=2026&version=Rubrics 1960 - 1960' > page.html`
2. `python -I tests/outils/convertir_ordo_do.py page.html tests/reference/divinum_officium/1960/2026.tsv`
3. Pour les semaines : `getweek(jour, mois, année, 0, 1)` de `web/cgi-bin/DivinumOfficium/Date.pm`.
4. Pour l'office heure par heure, la page de chaque jour, enregistrée sous `<dossier>/AAAA-MM-JJ.txt` :
   `perl web/cgi-bin/horas/officium.pl command=prayOmnes date=MM-JJ-AAAA 'version=Rubrics 1960 - 1960' lang1=Latin lang2=Latin testmode=regular votive=Hodie`,
   puis `python -I tests/outils/convertir_office_do.py <dossier> 2026 tests/reference/divinum_officium/1960/office_2026.tsv`
5. Pour la messe : `web/cgi-bin/missa/missa.pl` avec les mêmes paramètres, sauf `command=pray Propers=1 missanumber=1` (puis 2 et 3),
   et `python -I tests/outils/convertir_messe_do.py 2026 tests/reference/divinum_officium/1960/messe_2026.tsv <dossier 1> <dossier 2> <dossier 3>`
6. Noter le nouveau commit ci-dessus.
