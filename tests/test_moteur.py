# -*- encoding:utf-8 -*-
"""
    Ordo calculé comparé à Divinum Officium, rubriques 1960.
    Les cas marqués xfail sont faux aujourd'hui : l'étape 3 doit les corriger.
"""
from datetime import datetime

import pytest

from references import classe_1960, ordo


def office(ordination, jour: str) -> dict:
    return ordination.office('FR', '', '', datetime.fromisoformat(jour))


# Nombre de jours dont la classe concorde. Il ne doit jamais baisser :
# relever ces valeurs à chaque progrès, jusqu'à l'année entière.
PLANCHER = {2008: 359, 2024: 363, 2025: 362, 2026: 364, 2038: 362}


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
    ('2025-03-09', 1, '1e Dimanche de Carême'),
    ('2025-06-11', 1, 'Quatre-Temps de Pentecôte'),
    ('2024-11-17', 2, "6E DIMANCHE APRÈS L'ÉPIPHANIE"),
    ('2025-11-23', 2, '24e Dimanche après la Pentecôte'),
    ('2025-11-30', 1, '1ER DIMANCHE DE L’AVENT'),
    ('2025-12-17', 2, 'Quatre-Temps de l’Avent'),
    ('2025-04-18', 1, 'Vendredi Saint'),
    ('2025-04-20', 1, 'Pâques'),
    ('2026-03-19', 1, 'Saint Joseph'),
    ('2026-05-23', 1, 'Vigile de la Pentecôte'),
    ('2025-06-27', 1, 'Cœur de Jésus'),
    ('2026-06-12', 1, 'Cœur de Jésus'),
    ('2026-08-10', 2, 'Laurent'),
    ('2026-10-25', 1, 'Christ Roi'),
    ('2025-11-02', 2, 'Dimanche après la Pentecôte'),
    ('2026-11-02', 1, 'Défunts'),
    ('2026-11-30', 2, 'André'),
    ('2026-12-01', 3, "Mardi de la première semaine de l'Avent"),
    ('2026-12-03', 3, 'François Xavier'),
    ('2026-12-08', 1, 'Immaculée Conception'),
    ('2026-12-21', 2, 'Thomas'),
    ('2026-12-27', 2, "Dimanche dans l'Octave"),
    ('2025-01-05', 2, 'Nom de Jésus'),
    ('2024-01-02', 2, 'Nom de Jésus'),
])
def test_dates_deja_justes(ordination, jour, classe, extrait):
    fete = office(ordination, jour)
    assert extrait in fete['title']
    assert fete['degree'] == classe == classe_1960(ordo('1960', int(jour[:4]))[jour]['rang'])


@pytest.mark.xfail(reason='étape 3', raises=AssertionError)
@pytest.mark.parametrize('jour, extrait', [
    ('2024-12-08', 'Conception'),
    ('2024-04-08', 'Annonciation'),
    ('2008-03-31', 'Annonciation'),
    ('2008-04-01', 'Joseph'),
    ('2025-09-14', 'Croix'),
    ('2026-11-01', 'Toussaint'),
    ('2025-11-03', 'Défunts'),
    ('2025-12-18', 'Avent'),
])
def test_dates_a_corriger(ordination, jour, extrait):
    fete = office(ordination, jour)
    assert extrait.lower() in (fete.get('title') or '').lower()
    assert fete['degree'] == classe_1960(ordo('1960', int(jour[:4]))[jour]['rang'])
