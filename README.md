<p align="center"><img src="views/GUI/resources/ordo200x200.png" alt="" width="140"></p>

<h1 align="center">OrdoRomanum</h1>

<p align="center">L'ordo perpétuel du rite romain traditionnel : ce qu'il faut dire à la messe et à l'office, chaque jour, heure par heure.</p>

![Le mois de mars 2027 et, à droite, la fête de saint Joseph](doc/captures/mois.png)

*In English: OrdoRomanum is a perpetual ordo for the traditional Roman rite. For any day from 1900 to 2100, it gives the
feast, the commemorations, the Mass and each hour of the office, according to the rubrics of 1960, 1955, 1954 or 1939;
for the rubrics of 1906, the calendar, the commemorations and vespers only, so far.
The application is in French.*

## Ce que donne l'ordo

Pour chaque jour, de 1900 à 2100 :

- la fête ou la férie, son rang, sa couleur et ses mémoires ;
- la messe : chants, oraisons, lectures, Gloria, Credo, préface ;
- l'office, de matines à complies : psaumes, antiennes, leçons, hymnes, oraisons ;
- le martyrologe.

Les textes sont indiqués par leurs premiers mots ou leur référence : c'est un ordo, il ne remplace ni le missel ni le bréviaire.

### Rubriques et calendriers

| Rubriques | Calendriers |
|---|---|
| de 1960 (missel de 1962) | universel, Strasbourg, Italie, Florence |
| de 1955 | universel |
| de 1954, avant la simplification de 1955 | universel |
| de 1939 | universel |
| de 1906, avant la réforme du bréviaire de 1911 | universel ; calendrier, mémoires et vêpres, sans les textes pour l'instant |

## Installation

Il faut [Python](https://www.python.org/downloads/) 3.13 ou plus récent, et [Git](https://git-scm.com/downloads).

```
git clone https://github.com/Eclouf/OrdoRomanum.git
cd OrdoRomanum
python -m venv .venv
source .venv/bin/activate          # Linux et macOS
.venv\Scripts\Activate.ps1         # Windows (PowerShell)
python -m pip install -r requirements.txt
python main.py
```

Une fois installée, l'application fonctionne sans Internet. Elle est vérifiée sous Windows ; macOS et Linux n'ont pas encore été essayés.

L'environnement `.venv` est propre au projet et évite de modifier le Python du système. Il garde les dépendances du projet (SQLAlchemy, pandas, PySide6) à leurs versions prévues par `requirements.txt`, sans conflit avec d'autres projets ; c'est aussi la méthode attendue par `pip` sur Debian et Ubuntu récents, qui refusent les installations hors environnement virtuel. Il faut le réactiver avant chaque lancement ; `deactivate` permet d'en sortir.

## L'application

### La semaine, le mois, l'année

La semaine donne l'abrégé de la messe et de l'office de chaque jour.

![La semaine du 14 au 20 mars 2027](doc/captures/semaine.png)

L'année montre les douze mois, chaque jour dans sa couleur liturgique. Une quatrième vue présente les jours en liste.

![L'année 2027 dans les couleurs liturgiques](doc/captures/annee.png)

### Le jour, en bref ou en détail

Le mode simple résume le jour en quelques lignes. Le mode détaillé donne chaque partie de la messe et de chaque heure, et
dit d'où elle vient : du propre, du commun, du psautier…

![Noël en mode détaillé : la messe de minuit](doc/captures/detail.png)

### La recherche

![Les fêtes trouvées pour « saint joseph »](doc/captures/recherche.png)

| Pour trouver | Écrire par exemple |
|---|---|
| une date | `25 décembre 2030`, `25/12`, `mars 2028`, `demain` |
| une fête ou une mémoire | `saint joseph`, `Fête-Dieu`, `Toussaint` |
| une couleur, un rang, un jour | `violet mars`, `1re classe`, `vendredi 13` |
| un texte, en cochant « Aussi dans les textes » | `gaudeamus omnes` |

Les accents sont facultatifs. La recherche porte sur l'année affichée ; les flèches la refont l'année d'avant ou d'après.

### Impression et couleurs sombres

Un jour, une semaine, un mois, une année ou le résultat d'une recherche s'impriment ou s'enregistrent en PDF.
Les couleurs, claires ou sombres, suivent celles du système ou se choisissent dans le menu Affichage.

![Le mois de mars 2027 en couleurs sombres](doc/captures/sombre.png)

### Raccourcis

| Touches | Action |
|---|---|
| `Ctrl+F` | rechercher |
| `Ctrl+T` | revenir à aujourd'hui |
| `Ctrl+1` à `Ctrl+4` | semaine, mois, année, liste |
| `Ctrl+5`, `Ctrl+6` | mode simple, mode détaillé |
| `Ctrl+Page préc.`, `Ctrl+Page suiv.` | heure précédente, heure suivante |
| `F9` | montrer ou masquer le panneau du jour |
| `F10` | ouvrir le menu |

## Dans le navigateur

`python main.py --web` affiche l'ordo en pages web, servies par votre ordinateur et visibles de lui seul.

## En ligne de commande

```
python commandlines.py ordinarium 2027-01-06 --simple
python commandlines.py ordinarium 2027-01-06 --rubriques 1954
python commandlines.py calendar 2027 --country fr --diocese strasbourg
python commandlines.py --help
```

La première commande répond :

```
2027-01-06 – Épiphanie du Seigneur
Messe : Ecce, advénit dominátor Dóminus: et (du propre), Gloria, Credo, préface de l'Épiphanie, Communicántes de l'Épiphanie.
Matines : Du propre, 3 nocturnes, 9 psaumes (28, 45, 46, 65, 71, 85, 94, 95, 96), 9 leçons propres (Isa 55, Isa 60, Isa 61, Matt 2), Te Deum.
Laudes et vêpres : Du propre, psaumes du dimanche.
Petites heures : Psaumes du dimanche, le reste du propre ; à prime, psaume 53 au lieu du 117.
Complies : Du dimanche.
```

## D'où viennent les résultats

Le moteur est propre au projet et s'appuie sur les textes officiels des rubriques. Les données mêlent les fiches du projet et celles de
[Divinum Officium](https://github.com/DivinumOfficium/divinum-officium), qui sert aussi de contrôle : les tests comparent les
deux jour par jour, sur plusieurs années, et chaque écart doit être justifié par le texte des rubriques.
Les sources et la méthode sont décrites dans [tests/README.md](tests/README.md).

Une erreur dans l'ordo ? [Signalez-la](https://github.com/Eclouf/OrdoRomanum/issues) avec la date, les rubriques choisies et, si
possible, le livre qui donne la bonne réponse.

## Pour développer

Dans l'environnement `.venv` créé à l'installation, activé au préalable : pytest s'y ajoute et les tests tournent avec les mêmes versions des dépendances que l'application.

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

| Dossier | Contenu |
|---|---|
| [controllers](controllers) | le moteur : calendrier, office et messe de chaque jeu de rubriques |
| [models/fr](models/fr) | les fiches du projet, calendriers diocésains compris |
| [models/do](models/do) | les données tirées de Divinum Officium |
| [views/GUI](views/GUI) | l'application de bureau (Qt, avec PySide6) |
| [views/web](views/web) | les pages web |
| [scripts](scripts) | l'import et le contrôle des données |
| [tests](tests) | les tests et leurs références |

## Remerciements

- [BenoitEirik](https://github.com/BenoitEirik), pour sa contribution au projet
- [Divinum Officium](https://github.com/DivinumOfficium/divinum-officium), dont les données sont reprises sous
  [licence MIT](models/do/LICENSE)
- [Theochrone](https://github.com/paucazou/theochrone), qui a inspiré le projet
