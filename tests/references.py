# -*- encoding:utf-8 -*-
"""
    Lecture des fichiers de référence (voir tests/README.md).
"""
import csv
import re
from functools import lru_cache
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
REFERENCE = Path(__file__).resolve().parent / 'reference'
DO = REFERENCE / 'divinum_officium'

RUBRIQUES = ('1888', '1906', '1939', '1954', '1955', '1960')
ANNEES = (2008, 2024, 2025, 2026, 2038)
ANNEES_OFFICE = (2024, 2026, 2027, 2038)  # office heure par heure et messe, 1960
ANNEES_1955 = (2024, 2026, 2038)          # office heure par heure et messe, 1955
ANNEES_1954 = (2024, 2026, 2038)          # de même, 1954 et 1939 ; mémoires seules, 1906
ANNEES_1960 = (2000, *ANNEES[:1], 2011, 2023, *ANNEES[1:])  # trois années de plus pour le moteur


def _lire(chemin: Path) -> list[dict]:
    with open(chemin, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


@lru_cache(maxsize=None)
def ordo(rubrique: str, annee: int) -> dict[str, dict]:
    """Ordo de référence : date ISO -> ligne."""
    return {ligne['date']: ligne for ligne in _lire(DO / rubrique / f'{annee}.tsv')}


@lru_cache(maxsize=None)
def office(annee: int) -> list[dict]:
    """Office complet de 1960 : une ligne par heure."""
    return _lire(DO / '1960' / f'office_{annee}.tsv')


@lru_cache(maxsize=None)
def office_1955(annee: int) -> list[dict]:
    return _lire(DO / '1955' / f'office_{annee}.tsv')


@lru_cache(maxsize=None)
def office_1954(annee: int) -> list[dict]:
    return _lire(DO / '1954' / f'office_{annee}.tsv')


@lru_cache(maxsize=None)
def messe_1954(annee: int) -> list[dict]:
    return _lire(DO / '1954' / f'messe_{annee}.tsv')


def _comme_1954(lignes: list[dict], fichier: str, cle: str) -> list[dict]:
    """Les fichiers de 1939 ne gardent que les lignes qui diffèrent de celles de 1954."""
    propres = {(l['date'], l[cle]): l for l in _lire(DO / '1939' / fichier)}
    assert propres.keys() <= {(l['date'], l[cle]) for l in lignes}
    return [propres.get((l['date'], l[cle]), l) for l in lignes]


@lru_cache(maxsize=None)
def office_1939(annee: int) -> list[dict]:
    return _comme_1954(office_1954(annee), f'office_{annee}.tsv', 'heure')


@lru_cache(maxsize=None)
def messe_1939(annee: int) -> list[dict]:
    return _comme_1954(messe_1954(annee), f'messe_{annee}.tsv', 'messe')


@lru_cache(maxsize=None)
def memoires_1906(annee: int) -> list[dict]:
    """Titres des mémoires de laudes et de vêpres, une ligne par heure."""
    return _lire(DO / '1906' / f'memoires_{annee}.tsv')


@lru_cache(maxsize=None)
def calendrier_1906() -> dict[str, str]:
    """Calendrier d'un bréviaire de 1906 : MM-JJ, ou le jour mobile tel qu'imprimé -> texte latin."""
    return {ligne['jour']: ligne['texte'] or '' for ligne in _lire(REFERENCE / 'breviaire_1906' / 'calendrier.tsv')}


@lru_cache(maxsize=None)
def vepres_1906() -> dict[str, str]:
    """Ce que le même bréviaire dit des vêpres, à la fin d'un office : MM-JJ -> texte latin."""
    return {ligne['jour']: ligne['texte'] for ligne in _lire(REFERENCE / 'breviaire_1906' / 'vepres.tsv')}


@lru_cache(maxsize=None)
def calendrier_1939() -> dict[str, str]:
    """Calendrier du missel de janvier 1939 : celui de 1957, hors les jours que son fichier donne."""
    return calendrier_1957() | {ligne['jour']: ligne['texte'] or '' for ligne in _lire(REFERENCE / 'missel_1939' / 'calendrier.tsv')}


@lru_cache(maxsize=None)
def calendrier_1957() -> dict[str, str]:
    """Calendrier du missel de 1957, encore celui d'avant le décret : MM-JJ -> texte latin."""
    return {ligne['jour']: ligne['texte'] or '' for ligne in _lire(REFERENCE / 'missel_1957' / 'calendrier.tsv')}


@lru_cache(maxsize=None)
def messe(annee: int) -> list[dict]:
    """Messes de 1960 : une ligne par messe."""
    return _lire(DO / '1960' / f'messe_{annee}.tsv')


@lru_cache(maxsize=None)
def messe_1955(annee: int) -> list[dict]:
    return _lire(DO / '1955' / f'messe_{annee}.tsv')


@lru_cache(maxsize=None)
def semaines() -> list[tuple[str, str, int]]:
    """(date ISO, code de semaine DO, jour ; 0 = dimanche) de 2000 à 2050."""
    return [(l['date'], l['semaine'], int(l['jour'])) for l in _lire(DO / 'semaines_2000_2050.tsv')]


def classe_1960(rang: str) -> int:
    """'II. classis' -> 2"""
    return {'I': 1, 'II': 2, 'III': 3, 'IV': 4}[re.search(r'\b(I{1,3}|IV)\. classis', rang)[1]]
