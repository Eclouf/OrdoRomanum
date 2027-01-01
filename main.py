# -*- encoding:utf-8 -*-
"""
    Ordo Romanum.

    python main.py          application de bureau
    python main.py --web    l'ordo en pages web, dans le navigateur
"""
import argparse
import sys
import threading
import webbrowser


def ouvrir_dans_le_navigateur(port: int) -> None:
    from views.web import serveur
    server, adresse = serveur.demarrer(port)
    print(f'Ordo Romanum : {adresse}  (Ctrl+C pour arrêter)')
    webbrowser.open(adresse)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        server.shutdown()


def avertir(message: str) -> None:
    """Dans une boîte sous Windows : lancée d'un double-clic, l'application n'a pas de terminal où l'écrire."""
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, 'Ordo Romanum', 0x30)


def main() -> None:
    from views.web.serveur import PORT
    parser = argparse.ArgumentParser(description='Ordo Romanum')
    parser.add_argument('--web', action='store_true', help="afficher l'ordo dans le navigateur")
    parser.add_argument('--port', type=int, default=PORT, help='port du serveur local, avec --web')
    args = parser.parse_args()
    if args.web:
        return ouvrir_dans_le_navigateur(args.port)
    try:
        from views.GUI import app
    except ImportError as e:
        message = (f"L'application ne peut pas s'ouvrir : il manque PySide6 à ce Python ({e}).\n\nPour l'installer :\n"
                   f'"{sys.executable}" -m pip install -r requirements.txt')
        avertir(message)
        sys.exit(message)
    sys.exit(app.lancer())


if __name__ == '__main__':
    main()
