# -*- encoding:utf-8 -*-
"""
    Le jour choisi : son titre, ses mémoires, et ce qu'il faut dire, en abrégé ou heure par heure.
"""
from datetime import date

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QTextBrowser, QVBoxLayout

from views.GUI import textes
from views.GUI.style import Choix, Icone

SIMPLE, DETAILLE = 'Simple', 'Détaillé'


class Panneau(QFrame):
    avance = Signal(int)
    ferme = Signal()
    change = Signal()           # de mode

    def __init__(self, simple: bool, onglet: str) -> None:
        super().__init__()
        self.setObjectName('carte')
        self.simple, self.onglet = simple, onglet
        self.jour, self.pages, self.couleurs, self.taille = None, {}, textes.CLAIR, 11
        self.quand, self.titre, self.traits, self.memoires = (self._etiquette(n) for n in ('quand', 'titre', 'traits', 'memoires'))
        self.ruban = QFrame()
        self.ruban.setFixedWidth(7)
        self.icones = [Icone('avant', 'Jour précédent', lambda: self.avance.emit(-1), True),
                       Icone('apres', 'Jour suivant', lambda: self.avance.emit(1), True),
                       Icone('fermer', 'Masquer ce panneau', self.ferme.emit, True)]
        self.modes = Choix('Mode', [SIMPLE, DETAILLE], SIMPLE if simple else DETAILLE)
        self.modes.choisi.connect(lambda nom: self.changer_de_mode(nom == SIMPLE))
        self.onglets = Choix('Parties du jour', souple=True)
        self.onglets.choisi.connect(self._tourner_la_page)
        self.texte = QTextBrowser()
        self.texte.setOpenLinks(False)
        self.texte.setAccessibleName('Ce qu’il faut dire')
        haut, tete, noms, pile = QHBoxLayout(), QHBoxLayout(), QVBoxLayout(), QVBoxLayout(self)
        haut.addWidget(self.modes)
        haut.addStretch()
        for i in self.icones:
            haut.addWidget(i)
        for etiquette in (self.quand, self.titre, self.traits, self.memoires):
            noms.addWidget(etiquette)
        noms.setSpacing(4)
        tete.addWidget(self.ruban)
        tete.addSpacing(6)
        tete.addLayout(noms, 1)
        pile.setContentsMargins(18, 14, 14, 14)
        pile.setSpacing(12)
        pile.addLayout(haut)
        pile.addLayout(tete)
        pile.addWidget(self.onglets)
        pile.addWidget(self.texte, 1)

    @staticmethod
    def _etiquette(nom: str) -> QLabel:
        etiquette = QLabel()
        etiquette.setObjectName(nom)
        etiquette.setWordWrap(True)
        etiquette.setTextFormat(Qt.TextFormat.PlainText)
        etiquette.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return etiquette

    def minimumSizeHint(self) -> QSize:
        return super().minimumSizeHint().expandedTo(QSize(320, 0))

    def montrer(self, jour: dict | None) -> None:
        self.jour = jour or self.jour
        if not self.jour:
            return
        jour, dites = self.jour, textes.memoires(self.jour)
        self.quand.setText(textes.date_longue(date.fromisoformat(jour['date'])).capitalize())
        self.titre.setText(jour['title'])
        self.traits.setText('  ·  '.join(textes.traits(jour)))
        self.memoires.setText(f'Mémoires : {dites}')
        self.memoires.setVisible(bool(dites))
        self.ruban.setStyleSheet(f"background: {textes.TONS.get(jour['color'], self.couleurs['survol'])}; border-radius: 3px; "
                                 f"border: 1px solid {self.couleurs['doux']};")
        self.modes.setVisible(textes.detaillable(jour))
        self.pages = textes.onglets(jour, self.simple)
        voulu = self.onglet if self.onglet in self.pages else next(iter(self.pages))
        self.onglets.montrer(list(self.pages), voulu)
        self._afficher(voulu)

    def _tourner_la_page(self, nom: str) -> None:
        self.onglet = nom
        self._afficher(nom)

    def _afficher(self, nom: str) -> None:
        self.texte.document().setDocumentMargin(4)
        self.texte.document().setDefaultStyleSheet(textes.feuille(self.couleurs, self.taille))
        self.texte.setHtml(f'<body>{self.pages[nom]}</body>')

    def changer_de_mode(self, simple: bool) -> None:
        self.simple = simple
        self.modes.choisir(SIMPLE if simple else DETAILLE)
        self.montrer(None)
        self.change.emit()

    def colorer(self, couleurs: dict, taille: int) -> None:
        self.couleurs, self.taille = couleurs, taille
        for i in self.icones:
            i.colorer(couleurs)
        self.montrer(None)
