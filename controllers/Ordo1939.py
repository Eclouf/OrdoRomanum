# -*- encoding:utf-8 -*-
"""
    Ordo, office et messe selon les rubriques de 1939 ; calendrier universel.

    Les règles sont celles de 1954 : aucun changement de rubrique entre les deux. Seuls diffèrent des textes, lus dans
    models/do/1939 (« Divino Afflatu - 1939 » de Divinum Officium, corrigé par models/utils/missel_1939.py), et le calendrier,
    vérifié sur celui d'un missel de janvier 1939 (tests/test_rubriques_1939.py) :
    - 31 mai : sainte Angèle Mérici, et sainte Pétronille ; ni Marie Reine, ni sainte Angèle au 1er juin (1954) ;
    - 13 juin : saint Antoine de Padoue, Confesseur, pas encore Docteur (1946) ;
    - 15 août et son octave : l'office et la messe d'avant 1950 ; 22 août : le jour octave, et non le Cœur Immaculé (1944) ;
    - 3 septembre : pas de saint Pie X ;
    - 9 octobre : saint Denis et ses compagnons, semi-double ; saint Jean Leonardi, que Divinum Officium y met déjà, n'a encore
      dans ce missel qu'une messe « pro aliquibus locis », comme bienheureux ;
    - saints papes : à chacun sa messe, avant le commun des souverains pontifes (1942).
"""
from controllers import Messe1954, Office1954
from controllers import Rubriques1954 as R
from controllers.Ordo1954 import PERSONNES, Ordo1954


class Livret(Office1954.Livret):
    rubriques = '1939'


class Office(Office1954.Office):
    Livret, rubriques = Livret, Livret.rubriques


class Formulaire(Messe1954.Formulaire):
    rubriques = '1939'


class Missel(Messe1954.Missel):
    Formulaire, Office = Formulaire, Office
    DOCTEURS = Messe1954.Missel.DOCTEURS - {'06-13'}


class Ordo1939(Ordo1954):
    rubrique = '1939'
    Office, Missel = Office, Missel
    simples, absents = set(), {'Sancti/10-09'}
    personnes = PERSONNES | {R.VIERGE: PERSONNES[R.VIERGE] - {'05-31', '08-22'}}
