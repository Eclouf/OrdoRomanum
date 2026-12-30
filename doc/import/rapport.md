# Fiches du projet comparées à Divinum Officium

Rubriques 1960. Divinum Officium au commit `12e1f4aa`. Rapport généré par `scripts/comparer_fiches_do.py` ; aucune fiche n'est modifiée.

## Synthèse

| Dossier | Constat | Fiches |
|---|---|---|
| Sanctoral | concordent | 365 |
| Temporal | concordent | 143 |

## Comment valider

Ouvrir `corrections.csv` dans un tableur et remplir la colonne `decision` :

- vide : la proposition est acceptée ;
- `non` : la fiche reste comme elle est ;
- tout autre texte : il devient le titre.

« votre commémoration » signifie que le titre proposé vient de votre propre fiche, ligne `##laudes`.

## Autres constats

- Martyrologes à remplir : 0, dont 0 sans texte français dans Divinum Officium.
- Éloges non traduits en français : {'09-25': ['Vincentii-Strambi']}.
- Codes `#occ` du temporal : {'D2': 42, 'f3': 30, 'f3A': 15, 'D1': 14, 'f2': 14, 'O1': 12, 'f1': 7, 'F1U': 4, 'f4': 2, 'F2U': 1, 'V1': 1, 'V2': 1}. La matrice ne connaît pas `f3` (elle attend `f3C` pour le Carême, `f3A` pour l'Avent).
- Commémoraisons de Divinum Officium absentes de vos fiches : 01-19 S. Canut, Roi et Martyr ; 02-09 Ste Apollonie, Vierge et Martyre.
- Fiches du temporal sans emploi : Temporal/sun_pentecost_25.txt, Temporal/sun_pentecost_26.txt, Temporal/sun_pentecost_27.txt, Temporal/sun_pentecost_28.txt.
- Fiches diocésaines et nationales : non comparées, Divinum Officium ne les contient pas.
- Du 17 au 23 décembre, les féries de l'Avent sont de 2e classe : cela dépend de la date, pas de la fiche.

### Fiches mal rangées (9)

Elles portent une date de janvier dans le dossier d'un autre mois et ne sont jamais lues.

| Fiche | Titre | Face à la fiche de janvier |
|---|---|---|
| Sanctoral/03/01-03.txt | Férie | diffère : office, rank |
| Sanctoral/04/01-04.txt | Férie | diffère : color, office, rank |
| Sanctoral/05/01-05.txt | Très Saint Nom de Jésus | diffère : color, degree, messe, office, rank, title |
| Sanctoral/06/01-06.txt | Épiphanie du Seigneur | diffère : color, messe, notes, office, rank |
| Sanctoral/07/01-07.txt | Férie | diffère : color, office, rank |
| Sanctoral/08/01-08.txt | Férie | diffère : color, office, rank |
| Sanctoral/09/01-09.txt | Férie | diffère : rank |
| Sanctoral/11/01-11.txt | Férie | identique |
| Sanctoral/12/01-12.txt | La Sainte Famille | diffère : degree, messe, office, rank, title |
