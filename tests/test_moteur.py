# -*- encoding:utf-8 -*-
"""
    Ordo calculé comparé à Divinum Officium, rubriques 1960.
    Les cas marqués xfail sont faux aujourd'hui : les étapes 1 à 3 doivent les corriger.
"""
from datetime import datetime

import pytest

from references import classe_1960, ordo


def office(ordination, jour: str) -> dict:
    return ordination.office('FR', '', '', datetime.fromisoformat(jour))


# Nombre de jours dont la classe concorde. Il ne doit jamais baisser :
# relever ces valeurs à chaque progrès, jusqu'à l'année entière.
PLANCHER = {2008: 268, 2024: 245, 2025: 297, 2026: 246, 2038: 250}


@pytest.mark.parametrize('annee', PLANCHER)
def test_concordance_ne_baisse_pas(ordination, annee):
    justes = sum(office(ordination, jour).get('degree') == classe_1960(ligne['rang'])
                 for jour, ligne in ordo('1960', annee).items())
    assert justes >= PLANCHER[annee], f'{justes} jours concordants'


@pytest.mark.parametrize('jour, classe, extrait', [
    ('2025-08-14', 2, "Vigile de l'Assomption"),
    ('2025-08-15', 1, 'Assomption'),
    ('2025-09-21', 2, 'Dimanche après la Pentecôte'),
    ('2025-09-28', 2, 'Dimanche après la Pentecôte'),
])
def test_dates_deja_justes(ordination, jour, classe, extrait):
    fete = office(ordination, jour)
    assert extrait in fete['title']
    assert fete['degree'] == classe == classe_1960(ordo('1960', int(jour[:4]))[jour]['rang'])


@pytest.mark.xfail(reason='étapes 1 à 3', raises=AssertionError)
@pytest.mark.parametrize('jour, extrait', [
    ('2025-04-20', 'Pâques'),
    ('2025-04-18', 'Vendredi'),
    ('2025-11-30', 'Avent'),
    ('2024-12-08', 'Conception'),
    ('2024-04-08', 'Annonciation'),
    ('2008-03-31', 'Annonciation'),
    ('2008-04-01', 'Joseph'),
    ('2025-09-14', 'Croix'),
    ('2026-08-10', 'Laurent'),
    ('2026-11-01', 'Toussaint'),
    ('2026-11-02', 'Défunts'),
])
def test_dates_a_corriger(ordination, jour, extrait):
    assert extrait.lower() in (office(ordination, jour).get('title') or '').lower()
