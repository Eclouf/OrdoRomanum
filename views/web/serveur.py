# -*- encoding:utf-8 -*-
"""
    L'ordo en pages web : `application` est une application WSGI, sans autre dépendance que Python.

    `python main.py --web` l'affiche dans le navigateur, depuis cet ordinateur ; la fenêtre (views/GUI) s'en passe.
    Un hébergeur web peut servir la même : views.web.serveur:application
"""
import json
import os
import threading
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from views.donnees import Refus, annee, calendriers, jour, rubriques

STATIQUES = Path(__file__).resolve().parent / 'static'
LOGOS = STATIQUES.parents[1] / 'GUI' / 'resources' / 'logos'     # un par couleur liturgique, les mêmes que dans la fenêtre
FICHIERS = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/ordo.css': ('ordo.css', 'text/css; charset=utf-8'),
    '/ordo.js': ('ordo.js', 'text/javascript; charset=utf-8'),
    '/ordo.png': ('ordo.png', 'image/png'),
    **{f'/{logo.name}': (logo, 'image/svg+xml') for logo in LOGOS.glob('icone-*.svg')},
}
PORT = 19620  # toujours le même si possible : le navigateur retient le calendrier choisi par adresse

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
