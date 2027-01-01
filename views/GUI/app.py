# -*- encoding:utf-8 -*-
"""
    Fenêtre de l'application : elle affiche les pages de views/web, servies par cet ordinateur.
"""
import ctypes
import sys
import webbrowser
from pathlib import Path

import toga
from toga.style.pack import Pack

from views.web import serveur

RESSOURCES = Path(__file__).resolve().parent / 'resources'


def preparer_affichage_web() -> None:
    """
    Charge la bibliothèque de l'affichage web de Windows (WebView2) par son chemin complet : le Python du Microsoft
    Store ne la trouve pas seul, et la fenêtre reste alors vide derrière un message d'erreur.
    """
    if sys.platform == 'win32' and toga.backend == 'toga_winforms':
        import WebView2
        ctypes.WinDLL(str(WebView2.webview_runtime_dir / 'WebView2Loader.dll'))


class OrdoApp(toga.App):
    def __init__(self):
        super().__init__('Ordo Romanum', 'com.eclouf.ordoromanum', icon=RESSOURCES / 'ordo200x200.png',
                         author='Eclouf', description="Ordo liturgique romain, rubriques de 1960")

    def startup(self):
        self.serveur, self.adresse = serveur.demarrer()
        try:
            preparer_affichage_web()
            self.pages = toga.WebView(url=self.adresse, style=Pack(flex=1))
        except Exception as e:
            # Affichage web absent de ce système (Linux sans WebKit) : la fenêtre garde le serveur en marche
            print(f'Affichage web indisponible ({e}) : ouverture dans le navigateur.')
            self.pages = toga.Label(f"L'ordo est ouvert dans le navigateur : {self.adresse}\n"
                                    "Laissez cette fenêtre ouverte.", style=Pack(margin=20))
            webbrowser.open(self.adresse)
        self.commands.add(toga.Command(
            self.ouvrir_navigateur, 'Ouvrir dans le navigateur', group=toga.Group.FILE,
            tooltip="Affiche l'ordo dans le navigateur, par exemple pour l'imprimer"))
        self.main_window = toga.MainWindow(size=(1240, 820))
        self.main_window.content = self.pages
        self.main_window.show()

    def ouvrir_navigateur(self, commande, **_):
        webbrowser.open(self.adresse)

    def on_exit(self):
        self.serveur.shutdown()
        self.serveur.server_close()
        return True
