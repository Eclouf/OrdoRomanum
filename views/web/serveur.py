# -*- encoding:utf-8 -*-
"""
    L'ordo en pages web : `application` est une application WSGI, sans autre dépendance que Python.

    La fenêtre de l'application (views/GUI/app.py) et `python main.py --web` l'affichent depuis cet ordinateur.
    Un hébergeur web peut servir la même : views.web.serveur:application
"""
import json
import os
import threading
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

STATIQUES = Path(__file__).resolve().parent / 'static'
FICHIERS = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/ordo.css': ('ordo.css', 'text/css; charset=utf-8'),
    '/ordo.js': ('ordo.js', 'text/javascript; charset=utf-8'),
    '/ordo.png': ('ordo.png', 'image/png'),
}
ANNEES = range(1900, 2101)
PAYS = {'fr': 'France', 'it': 'Italie'}
PORT = 19620  # toujours le même si possible : le navigateur retient le calendrier choisi par adresse

_verrou = threading.Lock()


class Refus(Exception):
    """Demande impossible à satisfaire : (code HTTP, message pour l'utilisateur)"""


# --- Données ----------------------------------------------------------------------------------

def ordination(rubriques: str = ''):
    with _verrou:
        from controllers import Rubriques  # long à charger : la fenêtre s'ouvre avant
        return Rubriques.ordination(rubriques)


def rubriques(_: dict) -> list[dict]:
    from controllers.Rubriques import RUBRIQUES
    return [{'id': ident, 'name': nom} for ident, nom in RUBRIQUES.items()]


def calendriers(_: dict) -> list[dict]:
    """Calendriers au choix. Un pays sans fête propre n'apparaît que par ses diocèses."""
    ctrl = ordination().diocese_ctrl
    choix = [{'country': '', 'diocese': '', 'name': 'Calendrier universel'}]
    for pays, dioceses in ctrl.liste().items():
        nom = PAYS.get(pays, pays.upper())
        if ctrl.a_des_fetes(pays):
            choix.append({'country': pays, 'diocese': '', 'name': nom})
        choix += [{'country': pays, 'diocese': d, 'name': f'{nom} – {d.title()}'} for d in dioceses]
    return choix


@lru_cache(maxsize=32)
def _annee(rubriques: str, pays: str, diocese: str, annee: int) -> list[dict]:
    return ordination(rubriques).annee(pays, diocese, '', annee)


def annee(demande: dict) -> dict:
    try:
        numero = int(demande.get('year', ''))
    except ValueError:
        numero = 0
    if numero not in ANNEES:
        raise Refus(400, f"L'année doit être comprise entre {ANNEES[0]} et {ANNEES[-1]}.")
    return {'year': numero, 'days': _annee(demande.get('rubrics', ''), demande.get('country', ''), demande.get('diocese', ''),
                                              numero)}


def jour(demande: dict) -> dict:
    """Tout ce que l'on sait d'un jour, prêt à afficher : les champs vides sont omis."""
    from controllers.Ordinarium import separer_memoires
    pays, diocese = demande.get('country', ''), demande.get('diocese', '')
    try:
        quand = date.fromisoformat(demande.get('date', ''))
    except ValueError:
        raise Refus(400, 'Date illisible.') from None
    if quand.year not in ANNEES:
        raise Refus(400, f"L'année doit être comprise entre {ANNEES[0]} et {ANNEES[-1]}.")
    ordo = ordination(demande.get('rubrics', ''))
    fete = ordo.office(pays, diocese, '', datetime(quand.year, quand.month, quand.day))
    messe = fete['mass']

    def lignes(*paires) -> list[dict]:
        return [{'label': nom, 'text': texte} for nom, valeur in paires if (texte := str(valeur or '').strip(' .:\n'))]

    return {
        'date': quand.isoformat(),
        **{k: fete[k] for k in ('title', 'degree', 'commemorations', 'transferred_from')},
        'rank': fete.get('rank'),
        'color': getattr(fete['color'], 'label', None),
        'category': getattr(fete.get('category'), 'label', None),
        'summary': ordo.abrege(pays, diocese, '', quand),
        'office': ordo.heures(pays, diocese, '', quand),
        'masses': ordo.messes(pays, diocese, '', quand),
        # Saisi dans les fiches ; le reste de la messe se calcule, sauf pour une fête dont le propre manque
        'mass_notes': lignes(('À noter', messe.get('notes')), *([
            ('Messe', messe.get('title')), ('Gloria', messe.get('gloria')), ('Credo', messe.get('credo')),
            ('Préface', messe.get('preface'))] if ordo.sans_propre(pays, diocese, '', quand) else [])),
        'vespers': {'of': fete['vespers_of'], 'text': separer_memoires(fete['vespers'])[0].strip(' .'),
                    'commemorations': fete['vespers_commemorations']},
        'notes': str(fete.get('note') or '').strip(' .\n'),
        'martyrology': [ligne.strip() for texte in fete['martyrology'] or [] for ligne in texte.splitlines()
                        if ligne.strip()],
    }


API = {'/api/rubriques': rubriques, '/api/calendriers': calendriers, '/api/annee': annee, '/api/jour': jour}


# --- WSGI -------------------------------------------------------------------------------------

def _repondre(chemin: str, requete: str) -> tuple[int, str, bytes]:
    if chemin in FICHIERS:
        nom, type_ = FICHIERS[chemin]
        return 200, type_, (STATIQUES / nom).read_bytes()
    code = 200
    if chemin not in API:
        code, contenu = 404, {'error': 'Page inconnue.'}
    else:
        try:
            contenu = API[chemin]({k: v[0] for k, v in parse_qs(requete).items()})
        except Refus as e:
            code, contenu = e.args[0], {'error': e.args[1]}
        except ValueError as e:  # pays ou diocèse inconnu : le message liste ceux qui existent
            code, contenu = 400, {'error': str(e)}
    return code, 'application/json; charset=utf-8', json.dumps(contenu, ensure_ascii=False).encode('utf-8')


def application(environ, start_response):
    if environ['REQUEST_METHOD'] not in ('GET', 'HEAD'):
        start_response('405 Method Not Allowed', [
            ('Allow', 'GET, HEAD'), ('Content-Type', 'text/plain'), ('Content-Length', '0')])
        return [b'']
    code, type_, corps = _repondre(environ.get('PATH_INFO') or '/', environ.get('QUERY_STRING', ''))
    start_response({200: '200 OK', 400: '400 Bad Request', 404: '404 Not Found'}[code], [
        ('Content-Type', type_), ('Content-Length', str(len(corps))), ('Cache-Control', 'no-cache'),
        ('X-Content-Type-Options', 'nosniff'), ('Content-Security-Policy', "default-src 'self'")])
    return [b'' if environ['REQUEST_METHOD'] == 'HEAD' else corps]


# --- Serveur de cet ordinateur ----------------------------------------------------------------

class _Serveur(ThreadingMixIn, WSGIServer):
    daemon_threads = True
    # Sous Windows, cette option laisserait deux programmes partager le même port
    allow_reuse_address = os.name != 'nt'


class _Silencieux(WSGIRequestHandler):
    def log_message(self, *_):
        pass


def demarrer(port: int = PORT) -> tuple[WSGIServer, str]:
    """
    Sert l'ordo à cet ordinateur seulement, en arrière-plan. Rend le serveur et son adresse ; server.shutdown() l'arrête.
    Port occupé (l'application est déjà ouverte) : un autre est choisi.
    """
    try:
        serveur = make_server('127.0.0.1', port, application, _Serveur, _Silencieux)
    except OSError:
        serveur = make_server('127.0.0.1', 0, application, _Serveur, _Silencieux)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    return serveur, f'http://127.0.0.1:{serveur.server_port}/'
