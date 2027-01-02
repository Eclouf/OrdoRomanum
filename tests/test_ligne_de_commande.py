# -*- encoding:utf-8 -*-
"""
    Commandes existantes, en texte et en JSON.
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


def test_calendar(lancer):
    sortie = lancer('calendar', '2025')
    assert '2025-04-20  I   Blanc   Dimanche de Pâques' in sortie
    assert '2025-12-13  III Rouge   Sainte Lucie' in sortie


def test_rubriques_de_1955(lancer):
    sortie = lancer('calendar', '2025', '--rubriques', '1955')
    assert 'rubriques de 1955' in sortie and '2025-08-01  D. maj.    Blanc   Saint Pierre aux Liens' in sortie
    fete = json.loads(lancer('ordinarium', '2025-12-01', '--rubriques', '1955', '--format', 'json'))
    assert fete['title'] == 'Saint André, Apôtre' and fete['transferred_from'] == '2025-11-30'
    assert 'Laudes et vêpres : ' in lancer('ordinarium', '2025-12-01', '--rubriques', '1955', '--simple')
    # CN II, 15 : la messe de l'Épiphanie, sans Credo ; en 1960, celle du premier dimanche
    assert 'Ecce, advénit' in lancer('ordinarium', '2026-01-12', '--rubriques', '1955')


def test_rubriques_de_1954(lancer):
    sortie = lancer('calendar', '2026', '--rubriques', '1954')
    assert 'rubriques de 1954' in sortie and '2026-01-16  Semid.     Rouge   Saint Marcel' in sortie
    simple = lancer('ordinarium', '2026-08-18', '--rubriques', '1954', '--simple')
    assert 'pas encore' not in simple and 'à vêpres, 4e jour dans l’octave de l’Assomption' in simple
    detail = lancer('ordinarium', '2026-07-09', '--rubriques', '1954')
    assert 'Suffrage' in detail and 'MATINES (1 nocturne, 9 psaumes, 3 leçons)' in detail


def test_rubriques_de_1939(lancer):
    sortie = lancer('calendar', '2026', '--rubriques', '1939')
    assert 'rubriques de 1939' in sortie and '2026-10-09  Semid.     Rouge   Saints Denis' in sortie
    assert 'Gaudeamus omnes' in lancer('ordinarium', '2026-08-22', '--rubriques', '1939')


def test_rubriques_de_1906(lancer):
    sortie = lancer('calendar', '2026', '--rubriques', '1906')
    assert 'rubriques de 1906' in sortie and '2026-05-15  Double     Blanc   Saint Jean-Baptiste de la Salle' in sortie
    simple = lancer('ordinarium', '2026-12-26', '--rubriques', '1906', '--simple')
    assert 'ne le sont pas encore' in simple and 'Mémoires à vêpres : Saint Jean, Apôtre et Évangéliste' in simple


def test_calendar_json(lancer):
    jours = json.loads(lancer('calendar', '2024', '--diocese', 'strasbourg', '--format', 'json'))['days']
    assert len(jours) == 366 and all(j['title'] and j['degree'] and j['color'] for j in jours)
    assert jours[-19]['title'].startswith('Sainte Odile')


def test_search(lancer):
    trouves = json.loads(lancer('--format', 'json', 'search', 'odile'))
    assert [r['type'] for r in trouves] == ['diocese', 'sanctoral']
    assert trouves[1]['file'] == 'Sanctoral/12/12-13.txt'


def test_stats(lancer):
    dossiers = json.loads(lancer('--format', 'json', 'stats'))['directories']
    assert dossiers['Sanctoral']['file_count'] >= 365 and dossiers['Diocèses']['file_count'] >= 23


def test_format_avant_ou_apres_la_commande(lancer):
    avant, apres = lancer('--format', 'json', 'temporal', '2025-04-20'), lancer('temporal', '2025-04-20', '--format', 'json')
    assert json.loads(avant) == json.loads(apres)


def test_ordinarium_json(lancer):
    fete = json.loads(lancer('--format', 'json', 'ordinarium', '2025-09-28'))
    assert '16e Dimanche' in fete['title'] and fete['vespers_of'] == 'tomorrow'  # saint Michel


def test_ordinarium_heures(lancer):
    sortie = lancer('ordinarium', '2026-12-30')
    assert 'MATINES (1 nocturne, 9 psaumes, 3 leçons)' in sortie and 'Ps. 25 – Misericórdia tua' in sortie
    assert 'MESSE\n' in sortie and 'Introït' in sortie
    jour = json.loads(lancer('ordinarium', '2026-12-30', '--format', 'json'))
    assert len(jour['hours']['hours']) == 8 and jour['masses'] and jour['summary']


def test_ordinarium_simple(lancer):
    sortie = lancer('ordinarium', '2026-05-31', '--simple')
    assert 'symbole de saint Athanase' in sortie and len(sortie.splitlines()) < 10


def test_ordinarium_transfert(lancer):
    assert 'Fête transférée du: 2024-03-25' in lancer('ordinarium', '2024-04-08')


def test_ordinarium_diocese(lancer):
    # Le titre propre au diocèse : le martyrologe du jour nomme aussi sainte Odile
    assert "Patronne de l'Alsace" in lancer('ordinarium', '2025-12-13', '--country', 'fr', '--diocese', 'strasbourg')


def test_dioceses(lancer):
    assert lancer('dioceses').split() == ['fr:', 'strasbourg', 'it:', 'florence']


@pytest.mark.parametrize('commande', [('ordinarium', '2025-01-01'), ('calendar', '2025')])
def test_diocese_inconnu(lancer, commande):
    with pytest.raises(SystemExit, match='Calendrier inconnu : FR / paris. Disponibles : fr : strasbourg'):
        lancer(*commande, '--diocese', 'paris')


def test_menu_interactif(monkeypatch, capsys):
    """Un diocèse inconnu ne ferme pas le menu."""
    reponses = iter(['9', '2025-12-13', '', 'paris', '', '', '', '10', '', '0'])
    monkeypatch.setattr('builtins.input', lambda *_: next(reponses))
    monkeypatch.setattr('sys.argv', ['commandlines.py'])
    commandlines.main()
    sortie = capsys.readouterr().out
    assert 'Calendrier inconnu : FR / paris' in sortie and 'it: florence' in sortie
    assert 'Erreur dans le mode interactif' not in sortie
