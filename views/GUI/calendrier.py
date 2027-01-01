# -*- encoding:utf-8 -*-
"""
    Les vues du calendrier : la semaine, le mois, l'année, et le choix d'un autre mois.

    Un calendrier ne sait que montrer des jours déjà calculés et signaler celui que l'on choisit.
"""
import calendar
from datetime import date, timedelta

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QTextLayout, QTextOption
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QScrollArea, QStyle,
                               QStyledItemDelegate, QTableView, QVBoxLayout, QWidget)

from views.donnees import ANNEES
from views.GUI import textes
from views.GUI.style import Icone, bouton, melange, sur

JOUR, DATE = Qt.ItemDataRole.UserRole, Qt.ItemDataRole.UserRole + 1
COLONNE_ETROITE = 118       # en dessous, la semaine se lit en lignes


def debut_de_semaine(jour: date, lundi: bool) -> date:
    return jour - timedelta(jour.weekday() if lundi else (jour.weekday() + 1) % 7)


def semaine(jour: date, lundi: bool) -> list[date | None]:
    """Les sept jours ; None hors des années calculées."""
    debut = debut_de_semaine(jour, lundi).toordinal()
    return [d if (d := date.fromordinal(debut + n)).year in ANNEES else None for n in range(7)]


def mois(annee: int, numero: int, lundi: bool) -> list[list[date | None]]:
    semaines = calendar.Calendar(0 if lundi else 6).monthdayscalendar(annee, numero)
    return [[date(annee, numero, j) if j else None for j in s] for s in semaines]


def resume(jour: dict) -> str:
    """Un jour en une phrase : bulle d'aide et lecteur d'écran."""
    dites = textes.memoires(jour)
    return ', '.join(t for t in (textes.date_longue(date.fromisoformat(jour['date'])), jour['title'], jour['color'], textes.rang_court(jour),
                                 dites and f'mémoires : {dites}') if t)


def ecrire(peintre: QPainter, place: QRectF, texte: str, police: QFont, couleur: str) -> float:
    """Écrit le texte sur autant de lignes qu'il en tient, la dernière coupée par « … » ; rend le bas du texte."""
    m = QFontMetricsF(police)
    if m.height() > place.height() or not texte:
        return place.top()
    mise = QTextLayout(texte, police)
    options = QTextOption()
    options.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    mise.setTextOption(options)
    peintre.setFont(police)
    peintre.setPen(QColor(couleur))
    y = place.top()
    mise.beginLayout()
    while (ligne := mise.createLine()).isValid():
        ligne.setLineWidth(place.width())
        debut, fin = ligne.textStart(), ligne.textStart() + ligne.textLength()
        derniere = y + 2 * m.height() > place.bottom()
        morceau = m.elidedText(texte[debut:], Qt.TextElideMode.ElideRight, place.width()) if derniere else texte[debut:fin]
        peintre.drawText(QPointF(place.left(), y + m.ascent()), morceau.rstrip())
        y += m.height()
        if derniere:
            break
    mise.endLayout()
    return y


class Cases(QAbstractTableModel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.dates, self.jours, self.lettres = [[]], {}, 0

    def montrer(self, dates: list[list[date | None]], jours: dict[date, dict]) -> None:
        self.beginResetModel()
        self.dates, self.jours = dates, jours
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.dates)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.dates[0])

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        quand = self.dates[index.row()][index.column()] if index.isValid() else None
        if role == DATE:
            return quand
        jour = self.jours.get(quand)
        if role == JOUR:
            return jour
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole, Qt.ItemDataRole.ToolTipRole) and jour:
            return resume(jour)
        return None

    def headerData(self, rang: int, sens, role: int = Qt.ItemDataRole.DisplayRole):
        if sens == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            if d := next((s[rang] for s in self.dates if s[rang]), None):
                nom = textes.JOURS[d.weekday()]
                return nom if not self.lettres else nom[0].upper() if self.lettres == 1 else f'{nom[:self.lettres]}.'
        return None

    def flags(self, index: QModelIndex):
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable if self.data(index, JOUR) else Qt.ItemFlag.NoItemFlags


class Grille(QTableView):
    """Une semaine ou un mois. Le jour choisi est celui de la fenêtre, pas une sélection du tableau."""
    choisi = Signal(date)       # d'un clic
    deplace = Signal(int)       # au clavier : tant de jours plus loin
    tourne = Signal(int)        # page précédente ou suivante
    ouvre = Signal()

    def __init__(self, nom: str, dessin: type[QStyledItemDelegate]) -> None:
        super().__init__()
        self.modele, self.dessin = Cases(self), dessin(self)
        self.setModel(self.modele)
        self.setItemDelegate(self.dessin)
        self.setAccessibleName(nom)
        self.couleurs, self.taille, self.jour, self.resumes = textes.CLAIR, 11, None, {}
        self.setShowGrid(False)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setMouseTracking(True)
        self.setCornerButtonEnabled(False)
        for entete in (self.horizontalHeader(), self.verticalHeader()):
            entete.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            entete.setHighlightSections(False)
            entete.setSectionsClickable(False)
        self.verticalHeader().hide()
        self.horizontalHeader().setMinimumSectionSize(16)
        self.clicked.connect(lambda index: index.data(DATE) and self.choisi.emit(index.data(DATE)))

    def montrer(self, dates: list[list[date | None]], jours: dict[date, dict], choisi: date, resumes: dict[date, list] = None) -> None:
        self.jour, self.resumes = choisi, resumes or {}
        if dates != self.modele.dates or jours is not self.modele.jours:
            self.modele.montrer(dates, jours)
        for r, rangee in enumerate(self.modele.dates):
            if choisi in rangee:
                self.setCurrentIndex(self.modele.index(r, rangee.index(choisi)))        # pour le clavier et les lecteurs d'écran
        self.viewport().update()

    def resizeEvent(self, evenement) -> None:
        """Le nom des jours s'abrège avec la largeur."""
        super().resizeEvent(evenement)
        case = self.width() / 7
        lettres = 1 if case < 50 else 3 if case < 9 * self.taille else 0
        if lettres != self.modele.lettres:
            self.modele.lettres = lettres
            self.modele.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, 6)

    def keyPressEvent(self, evenement) -> None:
        if not au_clavier(self, evenement):
            super().keyPressEvent(evenement)


def au_clavier(vue, evenement) -> bool:
    t = Qt.Key
    touche, seule = evenement.key(), evenement.modifiers() in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier)
    if not seule:
        return False
    if touche in (jours := {t.Key_Left: -1, t.Key_Right: 1, t.Key_Up: -7, t.Key_Down: 7}):
        vue.deplace.emit(jours[touche])
    elif touche in (t.Key_PageUp, t.Key_PageDown):
        vue.tourne.emit(1 if touche == t.Key_PageDown else -1)
    elif touche in (t.Key_Return, t.Key_Enter):
        vue.ouvre.emit()
    else:
        return False
    return True


class Semaine(Grille):
    """Sept colonnes, ou sept lignes quand la fenêtre est étroite."""

    def __init__(self, nom: str, dessin: type[QStyledItemDelegate]) -> None:
        super().__init__(nom, dessin)
        self.horizontalHeader().hide()
        self.sept, self.tout = [], ({}, None, {})

    def en_lignes(self) -> bool:
        return self.width() < 7 * COLONNE_ETROITE

    def montrer_la_semaine(self, sept: list[date | None], jours: dict, choisi: date, resumes: dict) -> None:
        self.sept, self.tout = sept, (jours, choisi, resumes)
        self.verticalHeader().setMinimumSectionSize(8 * self.taille if self.en_lignes() else 16)
        self.montrer([[d] for d in sept] if self.en_lignes() else [sept], *self.tout)

    def resizeEvent(self, evenement) -> None:
        super().resizeEvent(evenement)
        if self.sept and self.en_lignes() != (len(self.modele.dates) == 7):
            self.montrer_la_semaine(self.sept, *self.tout)


class Case(QStyledItemDelegate):
    """Un jour : la date, le rang, la fête, ses mémoires ; dans la semaine, l'abrégé de la messe et de l'office."""

    def sizeHint(self, option, index) -> QSize:
        return QSize(16, 16)

    def paint(self, p: QPainter, option, index) -> None:
        vue, jour = self.parent(), index.data(JOUR)
        if not jour:
            return
        c, t, d, seule = vue.couleurs, vue.taille, index.data(DATE), isinstance(vue, Semaine)
        ton = textes.TONS.get(jour['color'], c['survol'])
        r = QRectF(option.rect).adjusted(3, 3, -3, -3)
        choisi = d == vue.jour
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fond = QColor(c['surface']) if jour['color'] == 'Blanc' else melange(ton, c['surface'], .2 if c is textes.SOMBRE else .09)
        if option.state & QStyle.StateFlag.State_MouseOver:
            fond = melange(c['doux'], fond.name(), .09)
        p.setPen(QPen(QColor(c['rubrique']), 2) if choisi else QPen(QColor(c['trait']), 1))
        p.setBrush(fond)
        p.drawRoundedRect(r, 9, 9)
        # La couleur liturgique, cernée pour que le blanc et le noir se voient
        p.setPen(QPen(melange(c['doux'], c['surface'], .55), 1))
        p.setBrush(QColor(ton))
        p.drawRoundedRect(QRectF(r.left() + 6, r.top() + 8, 5, r.height() - 16), 2.5, 2.5)

        def police(ecart: float, gras: bool = False) -> QFont:
            f = QFont(vue.font())
            f.setPointSizeF(max(6.5, t + ecart))
            f.setWeight(QFont.Weight.DemiBold if gras else QFont.Weight.Normal)
            return f

        dedans = r.adjusted(16, 7, -5, -6)
        numero, petit = police(1 if not seule else 5, True), police(-2.5)
        m, mp = QFontMetricsF(numero), QFontMetricsF(petit)
        x, haut = dedans.left(), dedans.top()
        if d == date.today():
            large = max(m.height(), m.horizontalAdvance(str(d.day)) + 8)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c['rubrique']))
            rond = QRectF(x - 2, haut, large, m.height())
            p.drawRoundedRect(rond, m.height() / 2, m.height() / 2)
            p.setPen(QColor(c['sur_rubrique']))
            p.setFont(numero)
            p.drawText(rond, Qt.AlignmentFlag.AlignCenter, str(d.day))
            x += large + 4
        else:
            ecrire(p, QRectF(x, haut, dedans.width(), m.height() + 1), str(d.day), numero, c['rubrique' if d.weekday() == 6 else 'encre'])
            x += m.horizontalAdvance(str(d.day)) + 6
        base = haut + m.ascent() - mp.ascent()
        traits = [t for t in (jour['color'], textes.rang_court(jour)) if t]
        en_ligne = seule and vue.en_lignes()
        if seule:
            ecrire(p, QRectF(x, base, dedans.right() - x, mp.height() + 1),
                   ' · '.join([textes.JOURS[d.weekday()], *(traits if en_ligne else ())]), petit, c['doux'])
        elif (large := mp.horizontalAdvance(rang := textes.rang_court(jour))) <= dedans.right() - x:
            ecrire(p, QRectF(dedans.right() - large, base, large + 1, mp.height() + 1), rang, petit, c['doux'])
        y = haut + m.height() + 3

        def suite(texte: str, f: QFont, couleur: str, avant: float = 0) -> None:
            nonlocal y
            if texte:
                y = ecrire(p, QRectF(dedans.left(), y + avant, dedans.width(), dedans.bottom() - y - avant), texte, f, c[couleur])

        titre = police(0 if seule else -1, textes.solennel(jour) or d.weekday() == 6)
        mot = max(jour['title'].split(), key=len)           # on réduit un peu les lettres plutôt que de couper un mot
        while titre.pointSizeF() > t - 3 and QFontMetricsF(titre).horizontalAdvance(mot) > dedans.width():
            titre.setPointSizeF(titre.pointSizeF() - .5)
        suite(jour['title'], titre, 'encre')
        if seule and not en_ligne:
            suite(' · '.join(traits), petit, 'doux', 2)
        suite(f'Mém. {dites}' if (dites := textes.memoires(jour, not seule)) else '', petit, 'doux', 2)
        for abrege in vue.resumes.get(d, []):
            if y + mp.height() * 2 + 8 < dedans.bottom():
                suite(abrege['label'], police(-2, True), 'rubrique', 8)
                suite(abrege['text'], police(-2), 'encre')
        p.restore()


class Petite(QStyledItemDelegate):
    """Un jour de l'année : son numéro sur sa couleur."""

    def paint(self, p: QPainter, option, index) -> None:
        vue, jour = self.parent(), index.data(JOUR)
        if not jour:
            return
        c, d = vue.couleurs, index.data(DATE)
        cote = min(option.rect.width(), option.rect.height()) - 3
        r = QRectF(0, 0, cote, cote)
        r.moveCenter(QRectF(option.rect).center())
        ton = QColor(textes.TONS.get(jour['color'], c['survol']))
        solennel = textes.solennel(jour)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fond = ton if solennel else melange(ton.name(), c['surface'], {'Blanc': .84 if c is textes.SOMBRE else 1}.get(jour['color'], .72))
        p.setPen(QPen(QColor(c['trait' if c is textes.CLAIR else 'doux']), 1))
        p.setBrush(melange(c['doux'], fond.name(), .25) if option.state & QStyle.StateFlag.State_MouseOver else fond)
        p.drawRoundedRect(r, 5, 5)
        f = QFont(vue.font())
        f.setPixelSize(max(9, round(cote * .46)))
        f.setBold(solennel)
        f.setUnderline(d == date.today())
        p.setFont(f)
        p.setPen(sur(fond))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, str(d.day))
        if d == vue.jour:
            p.setPen(QPen(QColor(c['encre']), 2.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(-.5, -.5, .5, .5), 6, 6)
        p.restore()


class Annee(QScrollArea):
    """Douze petits mois, sur autant de colonnes que la place le permet."""
    choisi = Signal(date)
    deplace = Signal(int)
    tourne = Signal(int)
    ouvre = Signal()
    mois_choisi = Signal(int)
    TITRE, ENTETE, ECART = 30, 20, 20

    def __init__(self) -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        dedans = QWidget()
        dedans.setObjectName('defile')
        pile = QVBoxLayout(dedans)
        pile.setContentsMargins(4, 0, 4, 0)
        self.grille, self.petits, self.blocs = QGridLayout(), [], []
        self.grille.setSpacing(self.ECART // 2)
        for n, nom in enumerate(textes.MOIS, 1):
            bloc, petit = QWidget(), Grille(nom, Petite)
            titre = bouton(nom.capitalize(), lambda n=n: self.mois_choisi.emit(n), f'Ouvrir {nom}')
            titre.setObjectName('mois')
            petit.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            petit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            petit.horizontalHeader().setFixedHeight(self.ENTETE)
            petit.choisi.connect(self.choisi)
            colonne = QVBoxLayout(bloc)
            colonne.setContentsMargins(0, 0, 0, 0)
            colonne.setSpacing(0)
            colonne.addWidget(titre, 0, Qt.AlignmentFlag.AlignLeft)
            colonne.addWidget(petit, 0, Qt.AlignmentFlag.AlignLeft)
            self.petits.append(petit)
            self.blocs.append(bloc)
        self.legende = QLabel()
        self.legende.setObjectName('legende')
        pile.addLayout(self.grille)
        pile.addWidget(self.legende)
        pile.addStretch()
        self.setWidget(dedans)
        self.forme = None

    def montrer(self, annee: int, jours: dict[date, dict], choisi: date, lundi: bool) -> None:
        for n, petit in enumerate(self.petits, 1):
            petit.montrer(mois(annee, n, lundi), jours, choisi)
        self.forme = None
        self._ranger()
        if choisi in jours:
            self.setAccessibleName(f'Année {annee}. {resume(jours[choisi])}')
            self.ensureWidgetVisible(self.blocs[choisi.month - 1], 0, 0)

    def colorer(self, couleurs: dict, taille: int) -> None:
        for petit in self.petits:
            petit.couleurs, petit.taille = couleurs, taille
        self.legende.setText(' &nbsp; '.join(
            f'<span style="color: {couleurs["doux"] if nom in ("Blanc", "Noir") else ton}">{"○" if nom == "Blanc" else "●"}</span> {nom}'
            for nom, ton in textes.TONS.items()) + ' &nbsp; <b>1</b> : première classe')
        self.forme = None
        self._ranger()

    def _ranger(self) -> None:
        """Le nombre de colonnes qui donne les plus grandes cases, sans défiler si possible."""
        large, haut = self.viewport().width() - 8, self.viewport().height() - self.legende.sizeHint().height() - 10
        titre = self.blocs[0].layout().itemAt(0).widget().sizeHint().height()

        def case(colonnes: int) -> int:
            return min((large // colonnes - self.ECART) // 7, (haut * colonnes // 12 - titre - self.ENTETE - self.ECART // 2) // 6)

        colonnes = max((2, 3, 4, 6), key=case)
        cote = max(22, min(46, case(colonnes)))
        colonnes = min(colonnes, max(1, large // (7 * cote + self.ECART // 2)))
        if (colonnes, cote) == self.forme:
            return
        self.forme = colonnes, cote
        for k in range(6):
            self.grille.setColumnStretch(k, int(k < colonnes))
        for n, (bloc, petit) in enumerate(zip(self.blocs, self.petits)):
            self.grille.addWidget(bloc, n // colonnes, n % colonnes, Qt.AlignmentFlag.AlignTop)
            petit.setFixedSize(7 * cote, petit.modele.rowCount() * cote + self.ENTETE)
            petit.verticalHeader().setMinimumSectionSize(16)

    def resizeEvent(self, evenement) -> None:
        super().resizeEvent(evenement)
        self._ranger()

    def keyPressEvent(self, evenement) -> None:
        if not au_clavier(self, evenement):
            super().keyPressEvent(evenement)


class Saut(QFrame):
    """Petite fenêtre sous le titre : une année, un mois."""
    choisi = Signal(int, int)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName('saut')
        self.annee = ANNEES[0]
        self.titre, self.icones = QLabel(), [Icone('avant', 'Année précédente', lambda: self._tourner(-1), True),
                                             Icone('apres', 'Année suivante', lambda: self._tourner(1), True)]
        self.titre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        haut, grille, pile = QHBoxLayout(), QGridLayout(), QVBoxLayout(self)
        haut.addWidget(self.icones[0])
        haut.addWidget(self.titre, 1)
        haut.addWidget(self.icones[1])
        for n, nom in enumerate(textes.MOIS, 1):
            grille.addWidget(bouton(nom.capitalize(), lambda n=n: self._choisir(n), discret=True), (n - 1) // 3, (n - 1) % 3)
        pile.addLayout(haut)
        pile.addLayout(grille)

    def ouvrir(self, annee: int, sous: QWidget) -> None:
        self.annee = annee
        self._tourner(0)
        self.move(sous.mapToGlobal(sous.rect().bottomLeft()))
        self.show()

    def _tourner(self, sens: int) -> None:
        if self.annee + sens in ANNEES:
            self.annee += sens
        self.titre.setText(f'<b>{self.annee}</b>')

    def _choisir(self, numero: int) -> None:
        self.hide()
        self.choisi.emit(self.annee, numero)
