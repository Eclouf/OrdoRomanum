# -*- encoding:utf-8 -*-
"""
    Commandes existantes. Les cas marqués xfail sont cassés aujourd'hui : étape 4.
    build-indexes n'est pas lancée : elle écrit dans models/index.
"""
import json

import pytest

import commandlines


@pytest.fixture
def lancer(monkeypatch, capsys):
    def _lancer(*arguments: str) -> str:
        monkeypatch.setattr('sys.argv', ['commandlines.py', *arguments])
        commandlines.main()
        return capsys.readouterr().out
    return _lancer


def a_corriger(raison: str, erreur=AssertionError):
    return pytest.mark.xfail(reason=f'étape 4 : {raison}', raises=erreur)


@pytest.mark.parametrize('arguments, extrait', [
    (('sanctoral', '2025-08-15'), 'Assomption'),
    (('ordinarium', '2025-08-15'), 'Assomption'),
    (('temporal', '2025-01-12'), ''),
    (('category', '3'), 'Pape'),
    (('search', 'saint'), 'résultats trouvés'),
    (('stats',), 'Temporal'),
])
def test_commande(lancer, arguments, extrait):
    sortie = lancer(*arguments)
    assert sortie.strip() and extrait in sortie
    assert "Erreur lors de l'exécution" not in sortie


def test_sanctoral_json(lancer):
    assert 'Assomption' in json.loads(lancer('--format', 'json', 'sanctoral', '2025-08-15'))['title']


@a_corriger('liturgical_year renvoie un tuple, erreur avalée par main()')
def test_calendar(lancer):
    assert '2025-04-20' in lancer('calendar', '2025')


@a_corriger('le sanctoral est rangé par mois, la recherche ne descend pas')
def test_search_sanctoral(lancer):
    assert 'sanctoral' in {r['type'] for r in json.loads(lancer('--format', 'json', 'search', 'saint'))}


@a_corriger('même cause que search')
def test_stats_sanctoral(lancer):
    assert json.loads(lancer('--format', 'json', 'stats'))['directories']['Sanctoral']['file_count'] >= 365


@a_corriger("l'aide place --format après la commande", SystemExit)
def test_format_apres_la_commande(lancer):
    json.loads(lancer('temporal', '2025-04-20', '--format', 'json'))


def test_ordinarium_json(lancer):
    fete = json.loads(lancer('--format', 'json', 'ordinarium', '2025-09-28'))
    assert '16e Dimanche' in fete['title'] and fete['vespers_of'] == 'tomorrow'  # saint Michel


def test_ordinarium_transfert(lancer):
    assert 'Fête transférée du: 2024-03-25' in lancer('ordinarium', '2024-04-08')


@a_corriger('fiches diocésaines jamais trouvées')
def test_ordinarium_diocese(lancer):
    # Le titre propre au diocèse : le martyrologe du jour nomme aussi sainte Odile
    assert "Patronne de l'Alsace" in lancer('ordinarium', '2025-12-13', '--country', 'fr', '--diocese', 'strasbourg')
