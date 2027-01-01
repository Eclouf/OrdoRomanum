# -*- encoding:utf-8 -*-
"""
    Ordo Romanum.

    python main.py          application dans sa fenêtre
    python main.py --web    même interface dans le navigateur
"""
import argparse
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


def main() -> None:
    from views.web.serveur import PORT
    parser = argparse.ArgumentParser(description='Ordo Romanum')
    parser.add_argument('--web', action='store_true', help='ouvrir dans le navigateur')
    parser.add_argument('--port', type=int, default=PORT, help='port du serveur local, avec --web')
    args = parser.parse_args()
    if not args.web:
        try:
            from views.GUI.app import OrdoApp
            app = OrdoApp()
        except Exception as e:
            # Toga absent, ou pas d'écran
            print(f'Fenêtre indisponible ({e}) : ouverture dans le navigateur.')
        else:
            app.main_loop()
            return
    ouvrir_dans_le_navigateur(args.port)


if __name__ == '__main__':
    main()
