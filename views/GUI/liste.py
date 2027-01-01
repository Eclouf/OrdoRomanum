# -*- encoding:utf-8 -*-
"""
    Liste des jours : la date, la couleur, la fête et ses mémoires, le rang.
"""
from datetime import date

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QListView, QStyle, QStyledItemDelegate

from views.GUI import textes

JOUR = Qt.ItemDataRole.UserRole
MARGE, INTERVALLE, PASTILLE = 10, 8, 13
COUPER = int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)


class Jours(QAbstractListModel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.jours, self.avec_mois = [], False

    def montrer(self, jours: list[dict], avec_mois: bool) -> None:
        """`avec_mois` : la liste dépasse un mois, chaque date s'écrit en entier."""
        self.beginResetModel()
        self.jours, self.avec_mois = jours, avec_mois
        self.endResetModel()

    def rang(self, jour: date) -> int | None:
        return next((n for n, j in enumerate(self.jours) if j['date'] == jour.isoformat()), None)

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.jours)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        jour = self.jours[index.row()]
        if role == JOUR:
            return jour
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):     # ce que lit un lecteur d'écran
            dites = textes.memoires(jour)
            return ', '.join(t for t in (textes.date_longue(date.fromisoformat(jour['date'])), jour['title'], jour['color'],
                                         textes.rang_court(jour), dites and f'mémoires : {dites}') if t)
        return None


class Ligne(QStyledItemDelegate):
    def __init__(self, parent: QListView) -> None:
        super().__init__(parent)
        self.couleurs = textes.CLAIR

    def _mesurer(self, option, jour: dict) -> dict:
        """Les polices et les rectangles d'une ligne, dont la hauteur dépend de la largeur de la liste."""
        largeur = self.parent().viewport().width()
        courant, gras, petit = QFont(option.font), QFont(option.font), QFont(option.font)
        gras.setWeight(QFont.Weight.DemiBold)
        petit.setPointSizeF(courant.pointSizeF() * .9)
        m = QFontMetrics(courant)
        gauche = MARGE + INTERVALLE + QFontMetrics(gras).horizontalAdvance('mer. 30 sept.' if self.parent().model().avec_mois else 'mer. 30')
        fete = gauche + PASTILLE + INTERVALLE
        rang = QFontMetrics(petit).horizontalAdvance(textes.rang_court(jour))
        place = max(60, largeur - fete - rang - INTERVALLE - MARGE)
        d = date.fromisoformat(jour['date'])
        titre = gras if textes.solennel(jour) or d.weekday() == 6 else courant
        haut = QFontMetrics(titre).boundingRect(QRect(0, 0, place, 10_000), COUPER, jour['title']).height()
        dites = textes.memoires(jour)
        bas = QFontMetrics(petit).boundingRect(QRect(0, 0, place, 10_000), COUPER, f'Mém. {dites}').height() if dites else 0
        return {'courant': courant, 'titre': titre, 'petit': petit, 'gras': gras, 'd': d, 'gauche': gauche, 'fete': fete, 'rang': rang,
                'place': place, 'haut': haut, 'bas': bas, 'dites': dites, 'ligne': m.height()}

    def sizeHint(self, option, index) -> QSize:
        m = self._mesurer(option, index.data(JOUR))
        return QSize(self.parent().viewport().width(), m['haut'] + m['bas'] + 13)

    def paint(self, painter: QPainter, option, index) -> None:
        jour, c, r = index.data(JOUR), self.couleurs, option.rect
        m = self._mesurer(option, jour)
        y, d, dimanche = r.top() + 6, m['d'], m['d'].weekday() == 6
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(r, QColor(c['choisi']))
            painter.fillRect(QRect(r.left(), r.top(), 3, r.height()), QColor(c['rubrique']))
        elif option.state & QStyle.StateFlag.State_MouseOver:
            painter.fillRect(r, QColor(c['survol']))
        painter.setPen(QColor(c['trait']))
        painter.drawLine(r.bottomLeft(), r.bottomRight())

        def ecrire(x: int, largeur: int, texte: str, police: QFont, couleur: str, haut: int = y, aligner=COUPER) -> None:
            painter.setFont(police)
            painter.setPen(QColor(c[couleur]))
            painter.drawText(QRect(x, haut, largeur, r.bottom() - haut), aligner, texte)

        quand = f'{textes.JOURS[d.weekday()][:3]}. {d.day}'
        if self.parent().model().avec_mois:
            quand += ' ' + textes.MOIS_COURTS[d.month - 1]
        police = QFont(m['gras'] if dimanche else m['courant'])
        police.setUnderline(d == date.today())
        ecrire(r.left() + MARGE, m['gauche'] - MARGE, quand, police, 'rubrique' if dimanche else 'doux')
        painter.setPen(QPen(QColor(c['doux']), 1))
        painter.setBrush(QColor(textes.TONS.get(jour['color'], c['survol'])))
        painter.drawEllipse(r.left() + m['gauche'], y + (m['ligne'] - PASTILLE) // 2, PASTILLE, PASTILLE)
        ecrire(r.left() + m['fete'], m['place'], jour['title'], m['titre'], 'encre')
        if m['dites']:
            ecrire(r.left() + m['fete'], m['place'], f"Mém. {m['dites']}", m['petit'], 'doux', y + m['haut'])
        ecrire(r.right() - MARGE - m['rang'], m['rang'] + 2, textes.rang_court(jour), m['petit'], 'doux')
        painter.restore()
