# -*- encoding:utf-8 -*-
"""
    CalendarRom comparé à Divinum Officium, 2000-2050.
    Les périodes marquées xfail sont fausses aujourd'hui : l'étape 1 doit les corriger.
"""
import re
from functools import lru_cache

import pytest

from controllers.CalendarCtrl import CalendarRom
from references import ANNEES, ordo, semaines

JOURS = ('sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat')
PASC0 = ('easter_sunday', 'mon_easter', 'tue_easter', 'wed_easter', 'thur_easter', 'fri_easter', 'sat_easter')
FIXES = {
    ('Quadp1', 0): 'septuagesima', ('Quadp2', 0): 'sexagesima', ('Quadp3', 0): 'quinquagesima',
    ('Quadp3', 3): 'ash_wednesday', ('Quadp3', 4): 'ash_thursday',
    ('Quadp3', 5): 'ash_friday', ('Quadp3', 6): 'ash_saturday',
    ('Pasc1', 0): 'sun_easter', ('Pasc5', 1): 'mon_rogations', ('Pasc5', 2): 'tue_rogations',
    ('Pasc5', 3): 'wed_rogations', ('Pasc5', 4): 'thur_ascension', ('Pasc7', 0): 'pentecost',
    ('Pent01', 4): 'thur_corpus_christi',
}


@lru_cache(maxsize=None)
def carte(annee: int) -> dict[str, str]:
    return {jour: str(ident) for jour, ident in CalendarRom().date_to_id_map(annee).items()}


def attendu(semaine: str, jour: int) -> str | None:
    """Identifiant du projet pour un code DO ; None si le projet n'a pas de fiche pour ce jour."""
    if (semaine, jour) in FIXES:
        return FIXES[semaine, jour]
    if semaine == 'Pasc0':
        return PASC0[jour]
    if m := re.fullmatch(r'Quad(\d)', semaine):
        return f'{JOURS[jour]}_lent_{m[1]}'
    if jour == 0:
        if m := re.fullmatch(r'Adv(\d)', semaine):
            return f'sun_advent_{m[1]}'
        if m := re.fullmatch(r'Epi(\d)', semaine):
            return '1' if m[1] == '1' else f'sun_epi_{m[1]}'
        if m := re.fullmatch(r'Pasc([2-6])', semaine):
            return f'sun_easter_{m[1]}'
    return None


def ecarts(prefixe: str, mois: range = range(1, 13)) -> list[str]:
    resultat = []
    for date, semaine, jour in semaines():
        if re.match(prefixe, semaine) and int(date[5:7]) in mois:
            obtenu, voulu = carte(int(date[:4])).get(date), attendu(semaine, jour)
            if obtenu != voulu:
                resultat.append(f'{date} : attendu {voulu}, obtenu {obtenu}')
    return resultat


def a_corriger(raison: str):
    return pytest.mark.xfail(reason=f'étape 1 : {raison}', raises=AssertionError)


def test_date_de_paques():
    voulu = [d for d, s, j in semaines() if (s, j) == ('Pasc0', 0)]
    obtenu = [d for annee in range(2000, 2051) for d, i in carte(annee).items() if i == 'easter_sunday']
    assert obtenu == voulu


def test_septuagesime_et_cendres():
    assert not ecarts('Quadp')


def test_temps_pascal():
    assert not ecarts('Pasc[0-6]')


@a_corriger('le Carême commence un jour trop tôt (CalendarCtrl.py:95)')
def test_careme():
    assert not ecarts(r'Quad\d')


@a_corriger("écrasé par les dimanches après la Pentecôte ; Quatre-Temps nommés comme des dimanches")
def test_dimanches_de_l_avent():
    # Les Quatre-Temps de l'Avent recevront un identifiant à l'étape 1 : dimanches seulement ici
    faux = [d for d, s, j in semaines()
            if s.startswith('Adv') and j == 0 and carte(int(d[:4])).get(d) != attendu(s, j)]
    en_semaine = [d for annee in range(2000, 2051) for d, i in carte(annee).items()
                  if i.startswith('sun_') and (d, 0) not in _dimanches()]
    assert not faux and not en_semaine


@lru_cache(maxsize=None)
def _dimanches() -> frozenset:
    return frozenset((d, j) for d, _, j in semaines() if j == 0)


@a_corriger("pas de 6e dimanche après l'Épiphanie")
def test_dimanches_apres_l_epiphanie():
    assert not ecarts('Epi', range(1, 3))


@a_corriger('jours mal nommés ou absents')
def test_octave_de_la_pentecote():
    ids = [[carte(int(d[:4])).get(d) for d, s, j in semaines() if s == 'Pasc7' and j == jour] for jour in range(7)]
    for jour in range(1, 7):
        assert all(i and i.startswith(JOURS[jour]) and i.endswith('_pentecost') for i in ids[jour])


@a_corriger('des dimanches après la Pentecôte débordent sur l\'Avent et Noël')
def test_fin_du_temps_apres_la_pentecote():
    code = {d: s for d, s, _ in semaines()}
    deborde = [d for annee in range(2000, 2051) for d, i in carte(annee).items()
               if i.startswith('sun_pentecost_') and re.match('Adv|Nat', code[d])]
    assert not deborde


@a_corriger('règle de 1960 non suivie')
def test_quatre_temps_de_septembre():
    for annee in ANNEES:
        voulu = [d for d, l in ordo('1960', annee).items()
                 if d[5:7] in ('09', '10') and 'Quattuor Temporum' in l['titre'] + l['autre']]
        assert len(voulu) == 3
        assert [d for d, i in sorted(carte(annee).items()) if '4tps_pentecost' in i] == voulu
