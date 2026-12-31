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
ANNEES_MEMOIRES_1954 = (2024, 2026, 2038)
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
def office_1954() -> list[dict]:
    """Ce que le décret de 1955 garde et que la version de 1955 de Divinum Officium n'a plus (voir README)."""
    return _lire(DO / '1954' / 'office_2026.tsv')


@lru_cache(maxsize=None)
def memoires_1954(annee: int) -> list[dict]:
    """Titres des mémoires de laudes et de vêpres, une ligne par heure."""
    return _lire(DO / '1954' / f'memoires_{annee}.tsv')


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
