# -*- encoding:utf-8 -*-
"""CalendarRom comparé à Divinum Officium, jour par jour, de 2000 à 2050."""
import re
from functools import lru_cache

import pytest

from controllers.CalendarCtrl import CalendarRom
from references import ANNEES, RACINE, ordo, semaines

JOURS = ('sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat')
OCTAVE = ('mon', 'tue', 'wed', 'thur', 'fri', 'sat')
FIXES = {
    ('Quadp1', 0): 'septuagesima', ('Quadp2', 0): 'sexagesima', ('Quadp3', 0): 'quinquagesima',
    ('Quadp3', 3): 'ash_wednesday', ('Quadp3', 4): 'ash_thursday',
    ('Quadp3', 5): 'ash_friday', ('Quadp3', 6): 'ash_saturday',
    ('Pasc0', 0): 'easter_sunday', ('Pasc1', 0): 'sun_easter',
    ('Pasc5', 1): 'mon_rogations', ('Pasc5', 2): 'tue_rogations',
    ('Pasc5', 3): 'wed_rogations', ('Pasc5', 4): 'thur_ascension', ('Pasc7', 0): 'pentecost',
    ('Pent01', 4): 'thur_corpus_christi', ('Epi1', 0): '1',
    ('Adv3', 3): 'wed_4tps_advent', ('Adv3', 5): 'fri_4tps_advent', ('Adv3', 6): 'sat_4tps_advent',
}
FIXES |= {('Pasc6', 6): 'vigil_pentecost', ('Pent02', 5): 'sacred_heart'}
FIXES |= {('Pasc0', i): f'{jour}_easter' for i, jour in enumerate(OCTAVE, 1)}
FIXES |= {('Pasc7', i): f'{jour}_pentecost' for i, jour in enumerate(OCTAVE, 1)}
DIMANCHES = {r'Adv(\d)': 'sun_advent_', r'(?:Pent)?Epi(\d)': 'sun_epi_', r'Pasc([2-6])': 'sun_easter_',
             r'Pent(\d\d)': 'sun_pentecost_'}
SEPTEMBRE = {'wen_4tps_pentecost', 'fri_4tps_pentecost', 'sat_4tps_pentecost'}


@lru_cache(maxsize=None)
def carte(annee: int) -> dict[str, str]:
    return {jour: str(ident) for jour, ident in CalendarRom().date_to_id_map(annee).items()}


def attendu(date: str, semaine: str, jour: int) -> str | None:
    """Identifiant du projet pour un code DO ; None si le projet n'a pas de fiche pour ce jour."""
    if jour == 0 and '10-25' <= date[5:] <= '10-31':
        return 'christ_king'
    if m := re.fullmatch(r'Nat(\d\d)', semaine):
        n = int(m[1])
        if jour == 0 and 26 <= n <= 31:
            return 'sun_christmas'
        # À défaut de dimanche du 2 au 5 janvier, le 2 janvier
        dimanche_apres = n + (7 - jour) % 7
        return 'holy_name' if (jour == 0 and 2 <= n <= 5) or (n == 2 and dimanche_apres > 5) else None
    if (semaine, jour) in FIXES:
        return FIXES[semaine, jour]
    if date[5:] == '12-24' and jour:
        return None  # vigile de Noël, au sanctoral
    if (m := re.fullmatch(r'Adv(\d)', semaine)) and jour:
        return f'{JOURS[jour]}_advent_{m[1]}'
    if m := re.fullmatch(r'Quad(\d)', semaine):
        return f'{JOURS[jour]}_lent_{m[1]}'
    if jour == 0:
        for motif, prefixe in DIMANCHES.items():
            if m := re.fullmatch(motif, semaine):
                return f'{prefixe}{int(m[1])}'
    return None


@pytest.mark.parametrize('periode', [
    'Adv', 'Nat', 'Epi', 'Quadp', r'Quad\d', 'Pasc[0-6]', 'Pasc7', r'Pent\d', 'PentEpi',
])
def test_periode(periode):
    """Couvre toutes les dates, y compris celles qui ne doivent pas avoir de fiche."""
    ecarts, evalues = [], 0
    for date, semaine, jour in semaines():
        if re.match(periode, semaine):
            evalues += 1
            obtenu = carte(int(date[:4])).get(date)
            if obtenu not in SEPTEMBRE and obtenu != attendu(date, semaine, jour):
                ecarts.append(f'{date} : attendu {attendu(date, semaine, jour)}, obtenu {obtenu}')
    assert evalues and not ecarts


@pytest.mark.parametrize('annee', ANNEES)
def test_quatre_temps_de_septembre(annee):
    voulu = [d for d, l in ordo('1960', annee).items()
             if d[5:7] in ('09', '10') and 'Quattuor Temporum' in l['titre'] + l['autre']]
    assert len(voulu) == 3
    assert [d for d, i in sorted(carte(annee).items()) if i in SEPTEMBRE] == voulu


def test_chaque_identifiant_a_sa_fiche():
    ids = {i for annee in range(2000, 2051) for i in carte(annee).values()}
    dossier = RACINE / 'models' / 'fr' / 'Temporal'
    assert not [i for i in sorted(ids) if not (dossier / f'{i}.txt').is_file()]
