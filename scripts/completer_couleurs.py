# -*- encoding:utf-8 -*-
"""
    Couleur des fêtes et des jours du temporal, d'après les Rubriques générales de 1960 (RG), n. 119 à 132.
    Remplit les fiches sans couleur, corrige les autres et note chaque changement dans doc/import/journal.csv.

    usage : python scripts/completer_couleurs.py

    Les fiches « Férie » du sanctoral restent sans couleur : elle dépend du temps liturgique,
    controllers/Rubriques1960.py la calcule.
"""
import csv
import re

from appliquer_corrections_do import BLANC, ROUGE, SORTIE, VERT, VIOLET, Edition
from comparer_fiches_do import FICHES, Fiche, valeur

NOIR, ROSE = '4', '5'

# RG 120 : fêtes en blanc malgré un titre d'apôtre ou de martyr
BLANCHES = {'01-25': 'Conversion de saint Paul', '02-22': 'Chaire de saint Pierre', '11-18': 'Dédicace des basiliques',
            '12-27': 'saint Jean'}
# RG 124 : mystères et instruments de la Passion, apôtres et évangélistes, martyrs
EN_ROUGE = re.compile(r'Martyr|martyr|[AÉÂ]p[oô]tre|apôtre|Évangéliste|Innocents|Sainte Croix|Précieux Sang|Décollation')


def couleur_du_sanctoral(ident: str, titre: str) -> str:
    if ident == '11-02':
        return NOIR                                 # RG 132 b
    if titre.startswith('Vigile'):
        return VIOLET                               # RG 128 a et d ; aucune ne tombe au temps pascal
    return ROUGE if EN_ROUGE.search(titre) and ident not in BLANCHES else BLANC


def couleur_du_temporal(ident: str, titre: str) -> str:
    if ident in ('sun_advent_3', 'sun_lent_4'):
        return ROSE                                 # RG 131 : permis
    if ident == 'fri_lent_6':
        return NOIR                                 # RG 132 a
    if 'rogations' in ident:
        return BLANC if ident.startswith('wed') else VIOLET  # RG 130 a ; décision du propriétaire
    if '4tps' in ident or re.search(r'advent|lent|ash_|gesima', ident):
        return VIOLET                               # RG 128 ; « 4tps_pentecost » : Quatre-Temps de septembre
    if ident in ('pentecost', 'vigil_pentecost') or re.fullmatch(r'(mon|tue|wed|thur|fri|sat)_pentecost', ident):
        return ROUGE                                # RG 123
    if re.fullmatch(r'sun_epi_\d+|sun_pentecost_\d+', ident) and ident != 'sun_pentecost_1':
        return VERT                                 # RG 127
    return BLANC                                    # RG 119 et 120


def changements() -> list[tuple[str, str]]:
    """(fiche, couleur) pour chaque fiche dont la couleur est absente ou fausse."""
    resultat = []
    for dossier, regle in (('Sanctoral', couleur_du_sanctoral), ('Temporal', couleur_du_temporal)):
        for chemin in sorted((FICHES / dossier).glob('**/*.txt')):
            fiche = Fiche(chemin)
            if fiche.titre == 'Férie' or dossier == 'Sanctoral' and chemin.parent.name != chemin.stem[:2]:
                continue
            attendue = regle(chemin.stem, fiche.titre)
            if valeur(fiche.champs.get('color')) != attendue:
                resultat.append((chemin.relative_to(FICHES).as_posix(), attendue))
    return resultat


def main() -> None:
    journal = []
    for nom, couleur in changements():
        edition = Edition(nom, journal)
        edition.ecrire('color', couleur, 'Rubriques générales n. 119-132')
        (FICHES / nom).write_bytes(edition.texte.encode('utf-8'))
    if journal:
        with open(SORTIE / 'journal.csv', 'a', encoding='utf-8', newline='') as f:
            csv.writer(f, delimiter=';').writerows(journal)
    print(f'{len(journal)} couleurs écrites')


if __name__ == '__main__':
    main()
