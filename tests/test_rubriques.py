# -*- encoding:utf-8 -*-
"""
    Règles de 1960 sur des célébrations inventées, sans fiche ni fichier de référence :
    surtout les cas que l'ordo universel ne montre pas (fêtes propres). « RG » : Rubriques générales.
"""
from datetime import date, timedelta

import pytest

from controllers import Rubriques1960 as R

MARDI, SAMEDI, DIMANCHE = date(2026, 7, 7), date(2026, 7, 11), date(2026, 7, 12)


def c(ident, classe=3, nature=R.FETE, **options):
    return R.Celebration(ident, options.pop('titre', ident), classe, nature, **options)


FERIE = c('ferie', 4, R.FERIE)
DIMANCHE_VERT = c('sun_pentecost_7', 2, R.DIMANCHE, mobile=True)


def resoudre(jour, *celebrations):
    j = R.resoudre(jour, list(celebrations))
    return j.office.ident, [m.celebration.ident for m in j.commemoraisons]


@pytest.mark.parametrize('jour, celebrations, office, commemoraisons', [
    # RG 91 : à classe égale, la fête propre passe avant l'universelle en 3e classe, après elle en 2e
    (MARDI, [FERIE, c('07-07'), c('propre/07-07', particuliere=True)], 'propre/07-07', ['07-07']),
    (MARDI, [FERIE, c('07-07', 2), c('propre/07-07', 2, particuliere=True)], '07-07', ['propre/07-07']),
    # RG 95 : le même saint dans les deux calendriers n'est pas commémoré avec lui-même
    (MARDI, [FERIE, c('07-07', titre='Saint X'), c('propre/07-07', 2, titre='Saint X')], 'propre/07-07', []),
    # RG 111 b : le dimanche de 2e classe n'admet qu'une fête de 2e classe
    (DIMANCHE, [DIMANCHE_VERT, c('07-12')], 'sun_pentecost_7', []),
    (DIMANCHE, [DIMANCHE_VERT, c('07-12', 2)], 'sun_pentecost_7', ['07-12']),
    # RG 111 a : un jour de 1re classe n'admet qu'une commémoraison privilégiée
    (DIMANCHE, [DIMANCHE_VERT, c('propre/07-12', 1, particuliere=True), c('07-12', 2)],
     'propre/07-12', ['sun_pentecost_7']),
    # RG 16 a et 112 b : une fête du Seigneur prend la place du dimanche, sans le commémorer
    (DIMANCHE, [DIMANCHE_VERT, c('08-06', 2)], '08-06', []),
    # RG 111 d : deux commémoraisons au plus
    (MARDI, [FERIE, c('07-07', memoires=tuple(c(f'm{n}', 5, R.MEMOIRE) for n in (1, 2, 3)))], '07-07', ['m1', 'm2']),
    # Une mémoire propre se fait à la férie
    (MARDI, [FERIE, c('propre/07-07', 5, R.MEMOIRE, particuliere=True)], 'ferie', ['propre/07-07']),
    # RG 78 et 112 d : la Vierge le samedi, qui exclut la mémoire d'une autre fête de la Vierge
    (SAMEDI, [FERIE, c('sat_bmv', 4, R.SAMEDI)], 'sat_bmv', []),
    (SAMEDI, [FERIE, c('sat_bmv', 4, R.SAMEDI), c('m', 5, R.MEMOIRE, titre='Notre-Dame de X')], 'sat_bmv', []),
    # RG 110 : l'inséparable ne compte pas, et ne suit que sa fête
    (MARDI, [FERIE, c('02-22', 2, memoires=(c('paul', 5, R.MEMOIRE, inseparable=True),)), c('m')],
     '02-22', ['paul', 'm']),
])
def test_occurrence(jour, celebrations, office, commemoraisons):
    assert resoudre(jour, *celebrations) == (office, commemoraisons)


def annee(fetes: dict) -> R.Annee:
    """Année 2026 faite de féries, de dimanches verts et des fêtes données."""
    return R.Annee(2026, lambda j: [DIMANCHE_VERT if j.weekday() == 6 else FERIE, *fetes.get(j, ())])


def test_transfert_au_premier_jour_libre():
    """RG 96 : ni sur une 1re, ni sur une 2e classe."""
    titulaire, autre = c('titulaire', 1, particuliere=True), c('universelle', 1)
    a = annee({MARDI: [titulaire, autre], MARDI + timedelta(1): [c('07-08', 2)], MARDI + timedelta(2): [c('07-09')]})
    assert a.journee(MARDI).office.ident == 'universelle'
    assert a.journee(MARDI + timedelta(1)).office.ident == '07-08'
    transferee = a.journee(MARDI + timedelta(2))
    assert (transferee.office.ident, transferee.transferee_du) == ('titulaire', MARDI)
    # Une fête de 3e classe ne se commémore pas un jour de 1re classe
    assert not transferee.commemoraisons


def test_fete_de_2e_classe_jamais_transferee():
    a = annee({DIMANCHE: [c('07-12', 2)]})
    assert a.journee(DIMANCHE + timedelta(1)).office.ident == 'ferie'


@pytest.mark.parametrize('empechee, office, commemoraisons', [(False, '07-07', ['romain']), (True, 'ferie', ['romain'])])
def test_vigile_omise_garde_les_memoires(empechee, office, commemoraisons):
    """RG 33 : la vigile tombe si sa fête n'est que commémorée ; la mémoire inscrite ce jour-là demeure."""
    vigile = c('07-07', 3, R.VIGILE, memoires=(c('romain', 5, R.MEMOIRE),))
    lendemain = [c('07-08', 2)] + ([c('propre/07-08', 1, particuliere=True)] if empechee else [])
    j = annee({MARDI: [vigile], MARDI + timedelta(1): lendemain}).journee(MARDI)
    assert (j.office.ident, [m.celebration.ident for m in j.commemoraisons]) == (office, commemoraisons)


@pytest.mark.parametrize('jour, aujourdhui, demain, du_lendemain, commemoraisons', [
    # Table de concurrence de 1960
    (MARDI, FERIE, c('07-08', 1), True, []),
    (MARDI, c('07-07', 1), c('07-08', 1), False, ['07-08']),
    (MARDI, c('07-07', 2), c('07-08', 1), True, []),
    (MARDI, c('07-07', 2), c('07-08', 2), False, []),  # RG 37 : pas de premières vêpres en 2e classe
    (SAMEDI, c('07-11', 2), DIMANCHE_VERT, False, ['sun_pentecost_7']),
    (SAMEDI, c('07-11', 3), DIMANCHE_VERT, True, []),
    (SAMEDI, c('sat_bmv', 4, R.SAMEDI), DIMANCHE_VERT, True, []),
])
def test_concurrence(jour, aujourdhui, demain, du_lendemain, commemoraisons):
    v = R.vepres(R.resoudre(jour, [aujourdhui]), R.resoudre(jour + timedelta(1), [demain]))
    assert (v.du_lendemain, [m.celebration.ident for m in v.commemoraisons]) == (du_lendemain, commemoraisons)
    assert v.office is (demain if du_lendemain else aujourdhui)
