# -*- encoding:utf-8 -*-
"""Les fichiers de référence sont complets et distinguent bien les six rubriques."""
from datetime import date, timedelta

import pytest

from references import ANNEES, ANNEES_1960, RUBRIQUES, classe_1960, ordo, semaines


def jours(debut: int, fin: int) -> list[str]:
    premier, dernier = date(debut, 1, 1), date(fin, 12, 31)
    return [(premier + timedelta(n)).isoformat() for n in range((dernier - premier).days + 1)]


@pytest.mark.parametrize('rubrique, annee', [
    (r, a) for r in RUBRIQUES for a in (ANNEES_1960 if r == '1960' else ANNEES)])
def test_ordo_complet(rubrique, annee):
    lignes = ordo(rubrique, annee)
    assert list(lignes) == jours(annee, annee)
    assert all(l['titre'] and l['rang'] for l in lignes.values())
    if rubrique == '1960':
        assert all(classe_1960(l['rang']) for l in lignes.values())


def test_semaines_completes():
    assert [s[0] for s in semaines()] == jours(2000, 2050)


# Dates citées dans le plan : (rubrique, date, titre attendu)
CAS = [
    ('1960', '2025-03-09', 'Dominica I in Quadr'),
    ('1960', '2024-04-08', 'In Annuntiatione Beatæ Mariæ Virginis'),
    ('1960', '2008-03-31', 'In Annuntiatione Beatæ Mariæ Virginis'),
    ('1960', '2008-04-01', 'S. Joseph Sponsi B.M.V. Confessoris'),
    ('1960', '2024-12-08', 'In Conceptione Immaculata Beatæ Mariæ Virginis'),
    ('1906', '2026-07-05', 'Pretiosissimi Sanguinis Domini Nostri Jesu Christi'),
    ('1939', '2026-07-01', 'Pretiosissimi Sanguinis Domini Nostri Jesu Christi'),
    ('1954', '2026-05-01', 'Ss. Philippi et Jacobi Apostolorum'),
    ('1955', '2026-05-01', 'S. Joseph Opificis'),
    ('1954', '2026-11-05', 'Quinta die infra Octavam Omnium Sanctorum'),
    ('1955', '2026-11-05', 'Feria Quinta infra Hebd XXIII post Octavam Pentecostes I. Novembris'),
]


@pytest.mark.parametrize('rubrique, jour, titre', CAS)
def test_cas_du_plan(rubrique, jour, titre):
    assert ordo(rubrique, int(jour[:4]))[jour]['titre'] == titre


def test_commemoraison_du_dimanche():
    assert ordo('1960', 2024)['2024-12-08']['autre'] == 'Commemoratio: Dominica II Adventus'
