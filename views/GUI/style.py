# -*- encoding:utf-8 -*-
"""
    L'apparence de la fenêtre : couleurs claires ou sombres (voir textes.py), feuille de style, icônes, boutons.
"""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QButtonGroup, QGridLayout, QPushButton, QSizePolicy, QToolButton, QWidget

from views.GUI import textes

RESSOURCES = Path(__file__).resolve().parent / 'resources'
# Traits dans un carré de 24 ; la couleur vient du thème
DESSINS = {
    'avant': '<path d="m14.5 6-6 6 6 6"/>',
    'apres': '<path d="m9.5 6 6 6-6 6"/>',
    'chercher': '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/>',
    'imprimer': '<path d="M7 9V4h10v5M7 17H4V9h16v8h-3"/><path d="M7 14h10v6H7z"/>',
    'menu': '<path d="M4 7h16M4 12h16M4 17h16"/>',
    'fermer': '<path d="m6.5 6.5 11 11m0-11-11 11"/>',
}


def melange(ton: str, fond: str, part: float) -> QColor:
    a, b = QColor(ton), QColor(fond)
    return QColor(*(round(x * part + y * (1 - part)) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))


def sur(ton: QColor) -> QColor:
    """Encre noire ou blanche, selon le fond."""
    return QColor('#1e1b1c' if ton.red() * .299 + ton.green() * .587 + ton.blue() * .114 > 150 else '#ffffff')


def icone(nom: str, couleur: str) -> QIcon:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{couleur}" stroke-width="1.8" '
           f'stroke-linecap="round" stroke-linejoin="round">{DESSINS[nom]}</svg>')
    image = QPixmap(72, 72)                 # assez pour un écran à 300 %
    image.fill(Qt.GlobalColor.transparent)
    peintre = QPainter(image)
    QSvgRenderer(QByteArray(svg.encode())).render(peintre, QRectF(0, 0, 72, 72))
    peintre.end()
    return QIcon(image)


@lru_cache
def logo(couleur: str | None) -> QIcon:
    """Le logo dans la couleur liturgique du jour ; en rouge, la sienne, si elle est inconnue."""
    dessin = QSvgRenderer(str(RESSOURCES / 'logos' / f"icone-{(couleur if couleur in textes.TONS else 'Rouge').lower()}.svg"))
    resultat = QIcon()
    for cote in (16, 20, 24, 32, 40, 48, 64, 128, 256):     # de la barre de titre à la barre des tâches, selon l'écran
        image = QPixmap(cote, cote)
        image.fill(Qt.GlobalColor.transparent)
        peintre = QPainter(image)
        peintre.setRenderHint(QPainter.RenderHint.Antialiasing)
        dessin.render(peintre, QRectF(0, 0, cote, cote))
        peintre.end()
        resultat.addPixmap(image)
    return resultat


def palette(c: dict) -> QPalette:
    p, r = QPalette(), QPalette.ColorRole
    for role, cle in ((r.Window, 'fond'), (r.Base, 'surface'), (r.AlternateBase, 'survol'), (r.Button, 'surface'), (r.ToolTipBase, 'surface'),
                      (r.WindowText, 'encre'), (r.Text, 'encre'), (r.ButtonText, 'encre'), (r.ToolTipText, 'encre'), (r.PlaceholderText, 'doux'),
                      (r.Highlight, 'rubrique'), (r.HighlightedText, 'sur_rubrique'), (r.Link, 'rubrique')):
        p.setColor(role, QColor(c[cle]))
    for role in (r.WindowText, r.Text, r.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, melange(c['doux'], c['fond'], .6))
    return p


def feuille(c: dict, taille: int) -> str:
    """`taille` : corps du texte, en points ; celui des boutons reste d'un point plus petit."""
    fleche = (RESSOURCES / f"fleche-{'sombre' if c is textes.SOMBRE else 'clair'}.svg").as_posix()
    return f"""
        QWidget {{ font-size: {taille - 1}pt; }}
        QMainWindow, #centre {{ background: {c['fond']}; }}
        QToolTip {{ background: {c['surface']}; color: {c['encre']}; border: 1px solid {c['trait']}; padding: 5px; }}
        #carte, #saut {{ background: {c['surface']}; border: 1px solid {c['trait']}; border-radius: 12px; }}
        #saut {{ border-radius: 0; }}
        #periode {{ font-family: {textes.SERIF}; font-size: {taille * 1.4:.0f}pt; font-weight: 600; border: none; background: transparent;
                    padding: 2px 8px; text-align: left; }}
        #periode:disabled {{ color: {c['encre']}; }}
        #periode:hover {{ background: {c['survol']}; border-radius: 8px; }}
        #titre {{ font-family: {textes.SERIF}; font-size: {taille * 1.7:.0f}pt; font-weight: 600; }}
        #quand, #annonce, #etiquette, #legende {{ color: {c['doux']}; }}
        #quand, #traits, #memoires {{ font-size: {taille}pt; }}

        QLineEdit {{ background: {c['surface']}; border: 1px solid {c['trait']}; border-radius: 17px; padding: 0 8px;
                     font-size: {taille}pt; }}
        QLineEdit:focus {{ border: 2px solid {c['rubrique']}; padding: 0 7px; }}
        QComboBox {{ background: {c['surface']}; border: 1px solid {c['trait']}; border-radius: 8px; padding: 0 10px; min-height: 32px; }}
        QComboBox:hover, QComboBox:focus {{ border-color: {c['rubrique']}; }}
        QComboBox:disabled {{ background: transparent; }}
        QComboBox::drop-down {{ border: none; width: 26px; }}
        QComboBox::down-arrow {{ image: url("{fleche}"); width: 12px; height: 12px; }}
        QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['trait']}; outline: none; padding: 4px;
                                       selection-background-color: {c['choisi']}; selection-color: {c['encre']}; }}

        QPushButton, QToolButton {{ background: {c['surface']}; border: 1px solid {c['trait']}; border-radius: 8px; padding: 0 14px;
                                    min-height: 32px; }}
        QToolButton {{ padding: 0; min-width: 32px; }}
        QLineEdit QToolButton {{ min-width: 0; min-height: 0; border: none; background: transparent; }}
        QPushButton:hover, QToolButton:hover {{ background: {c['survol']}; }}
        QPushButton:focus, QToolButton:focus {{ border-color: {c['rubrique']}; }}
        QPushButton:pressed, QToolButton:pressed {{ background: {c['trait']}; }}
        QToolButton::menu-indicator {{ image: none; }}
        #nu {{ border: 1px solid transparent; background: transparent; }}
        #nu:hover {{ background: {c['survol']}; }}
        #nu:focus {{ border-color: {c['rubrique']}; }}
        #mois {{ font-family: {textes.SERIF}; font-size: {taille * 1.05:.0f}pt; font-weight: 600; border: 1px solid transparent;
                 background: transparent; padding: 0 6px; min-height: 26px; text-align: left; }}
        #mois:hover, #mois:focus {{ color: {c['rubrique']}; }}

        #choix, #souple {{ background: {c['survol']}; border-radius: 9px; }}
        #choix QPushButton, #souple QPushButton {{ background: transparent; border: 1px solid transparent; border-radius: 7px; padding: 0 12px; min-height: 28px; }}
        #souple QPushButton {{ padding: 0 5px; }}
        #choix QPushButton:hover, #souple QPushButton:hover {{ color: {c['rubrique']}; }}
        #choix QPushButton:checked, #souple QPushButton:checked {{ background: {c['surface']}; border-color: {c['trait']}; color: {c['rubrique']}; font-weight: 600; }}
        #choix QPushButton:focus, #souple QPushButton:focus {{ border-color: {c['rubrique']}; }}

        QAbstractItemView, QTextBrowser, QScrollArea, #defile {{ background: transparent; border: none; }}
        QListView {{ font-size: {taille}pt; }}
        QHeaderView, QHeaderView::section {{ background: transparent; border: none; color: {c['doux']}; }}
        QHeaderView::section {{ padding: 4px; }}
        QMenu {{ background: {c['surface']}; border: 1px solid {c['trait']}; padding: 6px; }}
        QMenu::item {{ padding: 7px 28px; border-radius: 6px; }}
        QMenu::item:selected {{ background: {c['choisi']}; }}
        QMenu::separator {{ height: 1px; background: {c['trait']}; margin: 5px 8px; }}
        QSplitter::handle {{ background: transparent; }}
        QScrollBar {{ background: transparent; border: none; }}
        QScrollBar:vertical {{ width: 12px; }}
        QScrollBar:horizontal {{ height: 12px; }}
        QScrollBar::handle {{ background: {melange(c['doux'], c['surface'], .4).name()}; border-radius: 4px; margin: 2px; }}
        QScrollBar::handle:vertical {{ min-height: 36px; }}
        QScrollBar::handle:horizontal {{ min-width: 36px; }}
        QScrollBar::handle:hover {{ background: {c['doux']}; }}
        QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; width: 0; height: 0; }}
    """


def bouton(texte: str, action, nom: str = '', discret: bool = False) -> QPushButton:
    b = QPushButton(texte)
    b.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)        # jamais moins large que son texte
    b.clicked.connect(lambda _=False: action())
    b.setToolTip(nom)
    b.setAccessibleName(nom or texte)
    if discret:
        b.setObjectName('nu')
    return b


class Icone(QToolButton):
    """Un bouton sans texte ; `colorer` le redessine quand le thème change."""

    def __init__(self, dessin: str, nom: str, action=None, discret: bool = False) -> None:
        super().__init__()
        self.dessin = dessin
        self.setToolTip(nom)
        self.setAccessibleName(nom)
        self.setIconSize(QSize(20, 20))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        if discret:
            self.setObjectName('nu')
        if action:
            self.clicked.connect(lambda _=False: action())

    def colorer(self, couleurs: dict) -> None:
        self.setIcon(icone(self.dessin, couleurs['encre']))


class Choix(QWidget):
    """Des boutons dont un seul est enfoncé ; `souple` : sur plusieurs rangées si la place manque."""
    choisi = Signal(str)

    def __init__(self, nom: str, noms: list[str] = (), courant: str = '', souple: bool = False) -> None:
        super().__init__()
        self.souple = souple
        self.setObjectName('souple' if souple else 'choix')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAccessibleName(nom)
        self.setSizePolicy(QSizePolicy.Policy.Preferred if souple else QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.grille = QGridLayout(self)
        self.grille.setContentsMargins(3, 3, 3, 3)
        self.grille.setSpacing(2)
        self.groupe, self.noms, self.courant, self.colonnes = QButtonGroup(self), [], '', 0
        self.groupe.buttonClicked.connect(lambda b: self._presser(b.text()))
        if noms:
            self.montrer(noms, courant)

    def montrer(self, noms: list[str], courant: str) -> None:
        if list(noms) != self.noms:
            for b in self.groupe.buttons():
                self.groupe.removeButton(b)
                self.grille.removeWidget(b)
                b.hide()
                b.deleteLater()
            self.noms = list(noms)
            for nom in noms:
                b = QPushButton(nom, self)
                b.setCheckable(True)
                self.groupe.addButton(b)
                b.show()
            self.colonnes = 0                   # à refaire, quoi que `show` ait déjà rangé
            self._ranger()
        self.choisir(courant)

    def choisir(self, nom: str) -> None:
        """Sans le signaler."""
        self.courant = nom
        self.bouton(nom).setChecked(True)

    def bouton(self, nom: str) -> QPushButton:
        return self.groupe.buttons()[self.noms.index(nom)]

    def tourner(self, sens: int) -> None:
        self._presser(self.noms[(self.noms.index(self.courant) + sens) % len(self.noms)])

    def _presser(self, nom: str) -> None:
        if nom != self.courant:
            self.choisir(nom)
            self.choisi.emit(nom)

    def _ranger(self) -> None:
        boutons = self.groupe.buttons()
        if not boutons:
            return
        larges, n = [b.sizeHint().width() for b in boutons], len(boutons)
        colonnes = n
        if self.souple:
            colonnes = next((k for k in range(n, 1, -1) if sum(max(larges[i::k]) for i in range(k)) + 2 * k + 6 <= self.width()), 1)
            colonnes = -(-n // -(-n // colonnes))           # aussi peu de rangées, mais égales : 5 et 5 plutôt que 7 et 3
        if colonnes == self.colonnes:
            return
        for k in range(self.grille.columnCount()):
            self.grille.setColumnStretch(k, 0)
        for rang, b in enumerate(boutons):
            self.grille.addWidget(b, rang // colonnes, rang % colonnes)
            self.grille.setColumnStretch(rang % colonnes, 1)
        self.colonnes = colonnes
        self.updateGeometry()

    def minimumSizeHint(self) -> QSize:
        return QSize(120, super().minimumSizeHint().height()) if self.souple else super().minimumSizeHint()

    def resizeEvent(self, evenement) -> None:
        super().resizeEvent(evenement)
        self._ranger()
