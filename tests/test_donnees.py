# -*- encoding:utf-8 -*-
"""Aucune donnée du projet ne doit se perdre au cours de la restructuration."""
import hashlib
import json
from datetime import date, datetime, timedelta

import pytest

from controllers.ControllerManager import ControllerManager
from references import RACINE, REFERENCE

MARTYROLOGES = json.loads((REFERENCE / 'projet' / 'martyrologes.json').read_text(encoding='utf-8'))
MODELES = RACINE / 'models' / 'fr'


def empreinte(texte: str) -> str:
    return hashlib.sha256(' '.join(texte.split()).encode('utf-8')).hexdigest()


def fete(jour: str) -> dict:
    return ControllerManager.get_sanctoral_ctrl().get_fest(datetime.fromisoformat(f'2025-{jour}'))


def test_chaque_jour_a_sa_fiche_sanctorale():
    jours = [(date(2025, 1, 1) + timedelta(n)).strftime('%m-%d') for n in range(365)]
    assert not [j for j in jours if not (fete(j) or {}).get('title')]


def test_nombre_de_martyrologes_proteges():
    assert len(MARTYROLOGES) == 40


@pytest.mark.parametrize('jour', MARTYROLOGES)
def test_martyrologe_intact(jour):
    assert empreinte(fete(jour)['martyrology'][0]) == MARTYROLOGES[jour]


def test_les_autres_martyrologes_viennent_de_do():
    do = json.loads((RACINE / 'models' / 'do' / '1960' / 'martyrologe.json').read_text(encoding='utf-8'))
    autres = [j for j in do if j not in MARTYROLOGES and j != '02-29']
    assert len(autres) == 325
    assert not [j for j in autres if fete(j)['martyrology'][0].splitlines() != do[j]['texte']]


def test_fiches_diocesaines_conservees():
    assert len(list((MODELES / 'fr' / 'diocese' / 'strasbourg').rglob('*.txt'))) == 17
    assert len(list((MODELES / 'it').rglob('*.txt'))) == 6
