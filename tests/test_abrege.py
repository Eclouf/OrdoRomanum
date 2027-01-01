# -*- encoding:utf-8 -*-
"""Mode simple : le jour en quelques lignes."""
import re
from datetime import date, timedelta

import pytest


@pytest.fixture
def abrege(ordination):
    def _abrege(jour: str, pays: str = '', diocese: str = '') -> dict:
        return {l['label']: l['text'] for l in ordination.abrege(pays, diocese, '', date.fromisoformat(jour))}
    return _abrege


def test_octave_de_noel(abrege):
    """L'exemple demandé pour ce mode."""
    jour = abrege('2026-12-30')
    assert jour['Matines'].startswith('De Noël, 1 nocturne, 9 psaumes') and '3 leçons propres (Rom 2), Te Deum' in jour['Matines']
    assert jour['Laudes et vêpres'].startswith('De Noël')
    assert jour['Petites heures'] == 'Antiennes et psaumes du mercredi, le reste de Noël.'
    assert jour['Complies'] == 'Du dimanche.'


def test_psaumes_qui_changent(abrege):
    trinite = abrege('2026-05-31')['Petites heures']
    assert 'à prime, psaume 53 au lieu du 117, symbole de saint Athanase' in trinite
    assert 'psaume 53' not in abrege('2026-06-14')['Petites heures']  # dimanche ordinaire
    assert 'à vêpres, psaumes 109, 112, 115, 125, 138' in abrege('2026-06-29')['Laudes et vêpres']
    assert 'le dernier 147' in abrege('2026-01-21')['Laudes et vêpres']
    assert 'second schéma' in abrege('2026-03-15')['Laudes']
    defunts = abrege('2026-11-02')
    assert 'à none, psaume 101' in defunts['Petites heures'] and defunts['Complies'] == 'Des défunts.'


def test_messe(abrege):
    assert abrege('2026-05-31')['Messe'] == \
        'Benedícta sit sancta Trínitas atque (du propre), Gloria, Credo, préface de la Sainte Trinité.'
    assert 'sans Gloria ni Credo' in abrege('2026-02-25')['Messe']
    assert 'mémoire : Saint Félix de Nole' in abrege('2026-01-14')['Messe']
    assert list(abrege('2026-12-25'))[:3] == ['À minuit', 'À l’aurore', 'Du jour']
    assert abrege('2026-04-03')['Action liturgique'].startswith('Pas de messe')


def test_vepres_du_lendemain(abrege):
    jour = abrege('2026-08-29')
    assert jour['Vêpres'].startswith('Premières vêpres de « 14e Dimanche après la Pentecôte »')
    assert jour['Mémoires'] == 'À laudes, Sainte Sabine, Martyre.'


@pytest.mark.parametrize('lieu', [('', ''), ('fr', 'strasbourg'), ('it', 'florence')])
def test_toute_l_annee(ordination, lieu):
    """Chaque jour tient en une dizaine de lignes, sans reste technique ni ponctuation orpheline."""
    for n in range(365):
        jour = date(2026, 1, 1) + timedelta(n)
        lignes = ordination.abrege(*lieu, '', jour)
        assert 5 <= len(lignes) <= 13, jour
        for l in lignes:
            assert l['label'] and re.fullmatch(r"[A-ZÀ-Ý0-9«].{4,298}\.", l['text']), (jour, l)
            assert not re.search(r'None|[{}\[\]$@_]|  | ,|, ,|\(\)|\.\.', l['text']), (jour, l)
