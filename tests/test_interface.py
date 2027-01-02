# -*- encoding:utf-8 -*-
"""Pages et données servies par views/web ; la fenêtre : test_fenetre.py."""
import io
import json
import re
import urllib.request
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

import pytest

from views import donnees
from views.web import serveur


def demander(chemin: str, methode: str = 'GET') -> tuple[str, dict, bytes]:
    """Interroge l'application WSGI sans réseau ; validator() vérifie qu'elle respecte la norme."""
    environ = {'PATH_INFO': chemin.partition('?')[0], 'QUERY_STRING': chemin.partition('?')[2], 'REQUEST_METHOD': methode,
               'SCRIPT_NAME': '', 'wsgi.input': io.BytesIO()}
    setup_testing_defaults(environ)
    recu = {}

    def start_response(statut, entetes, exc_info=None):
        recu.update(statut=statut, entetes=dict(entetes))
        return lambda _: None

    reponse = validator(serveur.application)(environ, start_response)
    corps = b''.join(reponse)
    reponse.close()
    return recu['statut'], recu['entetes'], corps


def lire(chemin: str):
    statut, _, corps = demander(chemin)
    assert statut == '200 OK', corps.decode()
    return json.loads(corps)


# --- Pages ------------------------------------------------------------------------------------

@pytest.mark.parametrize('chemin, type_', [
    ('/', 'text/html'), ('/ordo.css', 'text/css'), ('/ordo.js', 'text/javascript'), ('/ordo.png', 'image/png'),
    *((f'/icone-{c}.svg', 'image/svg+xml') for c in ('blanc', 'rouge', 'vert', 'violet', 'noir', 'rose'))])
def test_fichiers(chemin, type_):
    statut, entetes, corps = demander(chemin)
    assert statut == '200 OK' and entetes['Content-Type'].startswith(type_)
    assert len(corps) == int(entetes['Content-Length']) > 500


def test_page_complete():
    """Chaque élément que le script cherche existe dans la page, et rien ne vient d'Internet."""
    page, script, style = (demander(c)[2].decode('utf-8') for c in ('/', '/ordo.js', '/ordo.css'))
    assert set(re.findall(r"\$\('([\w-]+)'\)", script)) <= set(re.findall(r'id="([\w-]+)"', page))
    assert not re.search(r'https?://|@import', page + script + style)
    assert 'innerHTML' not in script


@pytest.mark.parametrize('chemin', ['/../config.py', '/serveur.py', '/api/', '/index.html/..'])
def test_rien_d_autre_n_est_servi(chemin):
    assert demander(chemin)[0] == '404 Not Found'


def test_methodes():
    assert demander('/', 'HEAD')[2] == b''
    assert demander('/', 'POST')[0] == '405 Method Not Allowed'


# --- Données ----------------------------------------------------------------------------------

def test_calendriers():
    assert [c['name'] for c in lire('/api/calendriers')] == [
        'Calendrier universel', 'France – Strasbourg', 'Italie', 'Italie – Florence']


def test_annee():
    jours = lire('/api/annee?year=2024')['days']
    assert len(jours) == 366 and all(j['title'] and j['color'] and j['degree'] for j in jours)
    propre = lire('/api/annee?year=2026&country=fr&diocese=strasbourg')['days']
    assert next(j for j in propre if j['date'] == '2026-12-14')['title'].startswith('Sainte Odile')


def test_jour():
    jour = lire('/api/jour?date=2026-12-14&country=fr&diocese=strasbourg')
    assert (jour['degree'], jour['color'], jour['transferred_from']) == (1, 'Blanc', '2026-12-13')
    saint_marcel = lire('/api/jour?date=2026-01-16')                # le rang ne redit pas la classe
    assert (saint_marcel['degree'], saint_marcel['rank']) == (3, None)
    assert jour['commemorations'][0]['title'] == jour['vespers']['commemorations'][0]

    jour = lire('/api/jour?date=2026-03-15')
    laudes = jour['office']['hours'][1]
    assert (laudes['name'], laudes['form']) == ('Laudes', 'Laudes II')
    assert laudes['parts'][0]['name'] == 'Psaumes' and laudes['parts'][0]['source'] == 'propre'
    messe = jour['masses'][0]
    assert messe['parts'][0] == {'name': 'Introït', 'source': 'propre', 'lines': [{'text': 'Lætáre, Jerúsalem: et convéntum fácite'}]}
    assert [l['label'] for l in jour['summary']][:3] == ['Messe', 'Matines', 'Laudes'] and jour['mass_notes'] == []
    assert jour['notes'].startswith('Orgues') and jour['martyrology']

    vepres = lire('/api/jour?date=2026-08-29')['vespers']
    assert vepres == {'of': 'tomorrow', 'text': 'Premières vêpres : 14e Dimanche après la Pentecôte',
                      'commemorations': []}


def test_rubriques_de_1955():
    assert [r['id'] for r in lire('/api/rubriques')] == ['1960', '1955', '1954', '1939', '1906']
    jours = lire('/api/annee?year=2025&rubrics=1955')['days']
    assert len(jours) == 365 and all(j['title'] and j['color'] and j['rank'] and j['degree'] is None for j in jours)
    jour = lire('/api/jour?date=2025-04-11&rubrics=1955')
    assert (jour['title'], jour['rank']) == ('Les Sept Douleurs de la Bienheureuse Vierge Marie', 'Double majeur')
    assert [h['id'] for h in jour['office']['hours']] == ['matines', 'laudes', 'prime', 'tierce', 'sexte', 'none', 'vepres', 'complies']
    assert jour['masses'][0]['name'] == 'Messe' and jour['summary'][0]['label'] == 'Messe'
    assert jour['vespers']['commemorations'][0] == 'Vendredi dans la semaine de la Passion' and jour['martyrology']
    # Sans précision, 1960 : les adresses déjà enregistrées gardent leur sens
    assert lire('/api/jour?date=2025-04-11') == lire('/api/jour?date=2025-04-11&rubrics=1960')


def test_rubriques_de_1954():
    jours = lire('/api/annee?year=2026&rubrics=1954')['days']
    assert len(jours) == 365 and all(j['title'] and j['color'] and j['degree'] is None for j in jours)
    jour = lire('/api/jour?date=2026-08-18&rubrics=1954')
    assert (jour['title'], jour['rank']) == ('4e jour dans l’octave de l’Assomption', 'Semi-double')
    assert [h['id'] for h in jour['office']['hours']] == ['matines', 'laudes', 'prime', 'tierce', 'sexte', 'none', 'vepres', 'complies']
    assert jour['masses'] and jour['summary'][0]['label'] == 'Messe' and jour['martyrology']
    laudes = lire('/api/jour?date=2026-07-09&rubrics=1954')['office']['hours'][1]       # RB XXXV, 1
    assert 'Suffrage' in [p['name'] for p in laudes['parts']]


def test_rubriques_de_1939():
    jours = lire('/api/annee?year=2026&rubrics=1939')['days']
    assert len(jours) == 365 and all(j['title'] and j['color'] and j['degree'] is None for j in jours)
    jour = lire('/api/jour?date=2026-08-22&rubrics=1939')           # avant le Cœur Immaculé de Marie (1944)
    assert (jour['title'], jour['rank']) == ('Octave de l’Assomption', 'Double majeur')
    assert len(jour['office']['hours']) == 8 and jour['summary'][0]['label'] == 'Messe' and jour['martyrology']
    assert jour['masses'][0]['parts'][0]['lines'][0]['text'].startswith('Gaudeamus omnes in Domino')


def test_rubriques_de_1906():
    """Le calendrier, les mémoires et les vêpres ; les textes des heures et de la messe viendront ensuite."""
    jours = lire('/api/annee?year=2026&rubrics=1906')['days']
    assert len(jours) == 365 and all(j['title'] and j['color'] and j['degree'] is None for j in jours)
    jour = lire('/api/jour?date=2026-12-27&rubrics=1906')
    assert (jour['title'], jour['rank']) == ('Saint Jean, Apôtre et Évangéliste', 'Double de 2e classe')
    assert [c['title'] for c in jour['commemorations']] == ['3e jour dans l’octave de la Nativité', '2e jour dans l’octave de saint Étienne']
    assert jour['office']['hours'] == jour['masses'] == [] and 'ne le sont pas encore' in jour['office']['notices'][0]
    assert [l['label'] for l in jour['summary']] == ['Vêpres', 'Mémoires à vêpres'] and jour['martyrology']


def test_messe_d_un_diocese():
    """Le propre manque : ce que la fiche dit de la messe reste affiché."""
    jour = lire('/api/jour?date=2026-12-14&country=fr&diocese=strasbourg')
    assert jour['office']['notices'] and jour['masses'][0]['parts'][0]['source'].startswith('du commun')
    fiche = demander_fiche('2026-12-14')
    assert [l['label'] for l in jour['mass_notes']] == fiche


def demander_fiche(jour: str) -> list[str]:
    from datetime import datetime
    messe = donnees.ordination().office('fr', 'strasbourg', '', datetime.fromisoformat(jour))['mass']
    return [nom for nom, cle in (('À noter', 'notes'), ('Messe', 'title'), ('Gloria', 'gloria'), ('Credo', 'credo'),
                                 ('Préface', 'preface')) if str(messe.get(cle) or '').strip(' .:\n')]


def test_tous_les_jours_s_affichent():
    """Aucun jour ne laisse passer un champ technique, un essai ou un séparateur vide."""
    for j in lire('/api/annee?year=2026')['days']:
        jour = lire(f"/api/jour?date={j['date']}")
        assert jour['title'] == j['title']
        assert jour['masses'] and jour['summary']
        textes = [l['text'] for l in jour['mass_notes'] + jour['summary']] + [jour['vespers']['text'], jour['notes']]
        assert not [t for t in textes if re.search(r"\btest\b|\{'|None", t)], j['date']


@pytest.mark.parametrize('chemin, message', [
    ('/api/annee?year=1850', '1900 et 2100'), ('/api/annee?year=abc', '1900 et 2100'), ('/api/annee', '1900 et 2100'),
    ('/api/jour?date=2026-02-31', 'illisible'), ('/api/jour?date=1492-01-01', '1900 et 2100'),
    ('/api/jour?date=2026-01-01&rubrics=1888', 'Rubriques inconnues'),
    ('/api/annee?year=2026&rubrics=1955&country=fr&diocese=strasbourg', 'seul le calendrier universel'),
    ('/api/jour?date=2026-01-01&country=fr&diocese=paris', 'Disponibles : fr : strasbourg'),
])
def test_demandes_refusees(chemin, message):
    statut, _, corps = demander(chemin)
    assert statut == '400 Bad Request' and message in json.loads(corps)['error']


# --- Serveur ----------------------------------------------------------------------------------

def test_serveur_local():
    premier, adresse = serveur.demarrer(0)
    second, autre = serveur.demarrer(premier.server_port)  # port déjà pris : un autre est choisi
    try:
        assert adresse.startswith('http://127.0.0.1:') and autre != adresse
        for a in (adresse, autre):
            with urllib.request.urlopen(a, timeout=10) as reponse:
                assert b'Ordo Romanum' in reponse.read()
    finally:
        for s in (premier, second):
            s.shutdown()
            s.server_close()
