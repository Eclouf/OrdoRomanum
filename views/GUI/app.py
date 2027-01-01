# -*- encoding:utf-8 -*-
"""
    L'application : une fenêtre Qt qui interroge le moteur directement, sans serveur ni page web.

    Le calcul d'une année prend jusqu'à une seconde : il se fait à part (`Calcul`), et seule la dernière demande s'affiche.
"""
import sys
import traceback
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QBuffer, QEvent, QIODevice, QMarginsF, QObject, QSettings, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import (QAction, QActionGroup, QColor, QIcon, QKeySequence, QPageLayout, QPageSize, QPainter, QPalette, QPdfWriter,
                           QPixmap, QTextDocument)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListView,
                               QMainWindow, QMessageBox, QPushButton, QRadioButton, QSpinBox, QSplitter, QTabBar, QTextBrowser,
                               QVBoxLayout, QWidget)

from views import donnees
from views.GUI import textes
from views.GUI.liste import JOUR, Jours, Ligne

ICONE = Path(__file__).resolve().parent / 'resources' / 'ordo200x200.png'
PREMIER, DERNIER = date(donnees.ANNEES[0], 1, 1), date(donnees.ANNEES[-1], 12, 31)
TAILLES = range(8, 19)      # corps du texte, en points
TOUTE_L_ANNEE = 12


class Calcul(QObject):
    """Un seul calcul à la fois, hors du fil de la fenêtre ; la suite revient dans celui-ci."""
    _fini = Signal(object, object)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self.fil = QThreadPool(self)
        self.fil.setMaxThreadCount(1)
        self._fini.connect(self._suivre, Qt.ConnectionType.QueuedConnection)

    def lancer(self, calcul, suite) -> None:
        """`suite` reçoit le résultat, ou l'exception."""
        def travail() -> None:
            try:
                resultat = calcul()
            except Exception as e:
                resultat = e
            self._fini.emit(suite, resultat)
        self.fil.start(travail)

    def _suivre(self, suite, resultat) -> None:
        suite(resultat)


class Fenetre(QMainWindow):
    def __init__(self, reglages: QSettings) -> None:
        super().__init__()
        self.reglages, self.calcul = reglages, Calcul(self)
        self.date, self.jours, self.jour = date.today(), [], None
        self.cle = None                 # (année, rubriques, calendrier) de self.jours
        self.demande = 0
        self.simple = reglages.value('simple', True, bool)
        self.taille = reglages.value('taille', 11, int)
        self.onglet = reglages.value('onglet', textes.MESSE)
        self.pages = {}
        self.setWindowTitle('Ordo Romanum')
        self._construire()
        self._menus()
        self.resize(1240, 820)
        if geometrie := reglages.value('geometrie'):
            self.restoreGeometry(geometrie)
        if partage := reglages.value('partage'):
            self.partage.restoreState(partage)
        self._colorer()
        self._annoncer('Ouverture de l’ordo…')
        self.calcul.lancer(lambda: (donnees.rubriques({}), donnees.calendriers({})), self._ouvrir)

    # --- Construction ---

    def _construire(self) -> None:
        self.rubriques, self.calendrier, self.recherche = QComboBox(), QComboBox(), QLineEdit()
        self.recherche.setPlaceholderText('saint Joseph, Avent…')
        self.recherche.setClearButtonEnabled(True)
        barre = self.addToolBar('Choix')
        barre.setObjectName('choix')
        barre.setMovable(False)
        barre.toggleViewAction().setVisible(False)      # elle porte les seuls réglages : on ne la ferme pas
        choix = QWidget()
        rangee = QHBoxLayout(choix)
        rangee.setContentsMargins(6, 4, 6, 4)
        for nom, champ, place in (('&Rubriques', self.rubriques, 0), ('&Calendrier', self.calendrier, 0),
                                  ('Rec&herche dans l’année', self.recherche, 1)):
            etiquette = QLabel(nom)
            etiquette.setBuddy(champ)
            if isinstance(champ, QComboBox):
                champ.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
            rangee.addWidget(etiquette)
            rangee.addWidget(champ, place)
            rangee.addSpacing(10)
        barre.addWidget(choix)
        self.partage = QSplitter()
        self.partage.addWidget(self._colonne_des_jours())
        self.partage.addWidget(self._panneau_du_jour())
        self.partage.setChildrenCollapsible(False)
        self.partage.setSizes([520, 700])
        self.setCentralWidget(self.partage)
        self.rubriques.currentIndexChanged.connect(self._changer_de_rubriques)
        self.calendrier.currentIndexChanged.connect(lambda _: self.aller(self.date))
        self.recherche.textChanged.connect(lambda _: self._montrer_la_liste())

    def _bouton(self, texte: str, action, nom: str = '', largeur: int = 0) -> QPushButton:
        bouton = QPushButton(texte)
        bouton.clicked.connect(lambda _=False: action())
        bouton.setToolTip(nom)
        bouton.setAccessibleName(nom or texte)
        if largeur:
            bouton.setFixedWidth(largeur)
        return bouton

    def _colonne_des_jours(self) -> QWidget:
        self.mois, self.annee, self.titre_liste = QComboBox(), QSpinBox(), QLabel()
        self.mois.addItems([m.capitalize() for m in textes.MOIS] + ['Toute l’année'])
        self.mois.setMaxVisibleItems(13)
        self.mois.setAccessibleName('Mois')
        self.annee.setRange(donnees.ANNEES[0], donnees.ANNEES[-1])
        self.annee.setKeyboardTracking(False)           # l'année se calcule une fois écrite, pas à chaque chiffre
        self.annee.setAccessibleName('Année')
        self.titre_liste.setWordWrap(True)
        self.liste, self.modele = QListView(), Jours(self)
        self.liste.setModel(self.modele)
        self.ligne = Ligne(self.liste)
        self.liste.setItemDelegate(self.ligne)
        self.liste.setResizeMode(QListView.ResizeMode.Adjust)
        self.liste.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.liste.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)     # sinon la largeur change en cours de calcul
        self.liste.setMouseTracking(True)
        self.liste.setAccessibleName('Jours')
        self.liste.selectionModel().currentChanged.connect(self._choisir)
        rangee = QHBoxLayout()
        rangee.addWidget(self._bouton('‹', lambda: self._sauter(-1), 'Mois précédent', 32))
        rangee.addWidget(self.mois)
        rangee.addWidget(self.annee)
        rangee.addWidget(self._bouton('›', lambda: self._sauter(1), 'Mois suivant', 32))
        rangee.addStretch()
        rangee.addWidget(self._bouton('Aujourd’hui', self.aujourd_hui))
        self.mois.activated.connect(self._choisir_le_mois)
        self.annee.valueChanged.connect(self._choisir_l_annee)
        colonne = QWidget()
        pile = QVBoxLayout(colonne)
        pile.addLayout(rangee)
        pile.addWidget(self.titre_liste)
        pile.addWidget(self.liste, 1)
        colonne.setMinimumWidth(330)
        return colonne

    def _panneau_du_jour(self) -> QWidget:
        self.quand, self.titre, self.traits, self.memoires = QLabel(), QLabel(), QLabel(), QLabel()
        for etiquette in (self.quand, self.titre, self.traits, self.memoires):
            etiquette.setWordWrap(True)
            etiquette.setTextFormat(Qt.TextFormat.PlainText)
            etiquette.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.onglets, self.texte = QTabBar(), QTextBrowser()
        self.onglets.setExpanding(False)
        self.onglets.setDrawBase(False)
        self.onglets.setUsesScrollButtons(True)
        self.onglets.setAccessibleName('Parties du jour')
        self.onglets.currentChanged.connect(self._montrer_l_onglet)
        self.texte.setOpenLinks(False)
        self.modes = QButtonGroup(self)
        rangee = QHBoxLayout()
        rangee.addWidget(self._bouton('‹ Veille', lambda: self._avancer(-1), 'Jour précédent'))
        rangee.addWidget(self._bouton('Lendemain ›', lambda: self._avancer(1), 'Jour suivant'))
        rangee.addStretch()
        for nom, simple in (('Simple', True), ('Détaillé', False)):
            bouton = QRadioButton(nom, checked=self.simple == simple)
            self.modes.addButton(bouton, int(simple))
            rangee.addWidget(bouton)
        self.modes.idClicked.connect(lambda simple: self.changer_de_mode(bool(simple)))
        panneau = QWidget()
        pile = QVBoxLayout(panneau)
        pile.addLayout(rangee)
        self.pastille, couleur = QLabel(), QHBoxLayout()
        couleur.addWidget(self.pastille)
        couleur.addWidget(self.traits, 1)
        pile.addWidget(self.quand)
        pile.addWidget(self.titre)
        pile.addLayout(couleur)
        pile.addWidget(self.memoires)
        pile.addSpacing(4)
        pile.addWidget(self.onglets)
        pile.addWidget(self.texte, 1)
        panneau.setMinimumWidth(400)
        return panneau

    def _menus(self) -> None:
        def action(menu, texte: str, suite, *raccourcis) -> QAction:
            a = QAction(texte, self)
            a.setShortcuts([QKeySequence(r) for r in raccourcis])
            a.triggered.connect(lambda _=False: suite())
            menu.addAction(a)
            return a

        fichier, aller, affichage, aide = (self.menuBar().addMenu(m) for m in ('&Fichier', '&Aller', 'Aff&ichage', 'Ai&de'))
        action(fichier, 'Imprimer le &jour…', lambda: self.imprimer(False), QKeySequence.StandardKey.Print)
        action(fichier, 'Imprimer la &liste…', lambda: self.imprimer(True), 'Ctrl+Shift+P')
        fichier.addSeparator()
        action(fichier, '&Enregistrer le jour en PDF…', lambda: self.enregistrer(False), QKeySequence.StandardKey.Save)
        action(fichier, 'Enregistrer la li&ste en PDF…', lambda: self.enregistrer(True), 'Ctrl+Shift+S')
        fichier.addSeparator()
        action(fichier, '&Quitter', self.close, 'Ctrl+Q')
        action(aller, '&Aujourd’hui', self.aujourd_hui, 'Ctrl+T')
        action(aller, '&Veille', lambda: self._avancer(-1), 'Alt+Left')
        action(aller, '&Lendemain', lambda: self._avancer(1), 'Alt+Right')
        action(aller, 'Mois &précédent', lambda: self._sauter(-1), 'Alt+Up')
        action(aller, 'Mois &suivant', lambda: self._sauter(1), 'Alt+Down')
        aller.addSeparator()
        action(aller, '&Heure précédente', lambda: self._tourner(-1), 'Ctrl+PgUp')
        action(aller, 'Heure s&uivante', lambda: self._tourner(1), 'Ctrl+PgDown')
        aller.addSeparator()
        action(aller, '&Rechercher', self.recherche.setFocus, QKeySequence.StandardKey.Find)
        groupe = QActionGroup(self)
        self.actions_de_mode = {}
        for texte, simple, raccourci in (('Mode &simple', True, 'Ctrl+1'), ('Mode &détaillé', False, 'Ctrl+2')):
            a = action(affichage, texte, lambda simple=simple: self.changer_de_mode(simple), raccourci)
            a.setCheckable(True)
            a.setChecked(self.simple == simple)
            groupe.addAction(a)
            self.actions_de_mode[simple] = a
        affichage.addSeparator()
        action(affichage, 'Texte plus &grand', lambda: self._agrandir(1), QKeySequence.StandardKey.ZoomIn, 'Ctrl+=')
        action(affichage, 'Texte plus &petit', lambda: self._agrandir(-1), QKeySequence.StandardKey.ZoomOut)
        action(aide, 'À &propos', self._a_propos)

    # --- Navigation ---

    def _ouvrir(self, resultat) -> None:
        if isinstance(resultat, Exception):
            return self._refuser(resultat)
        rubriques, calendriers = resultat
        for boite, choix, cle in ((self.rubriques, [(r['name'], r['id']) for r in rubriques], 'rubriques'),
                                  (self.calendrier, [(c['name'], f"{c['country']}/{c['diocese']}") for c in calendriers], 'calendrier')):
            boite.blockSignals(True)
            for nom, valeur in choix:
                boite.addItem(nom, valeur)
            boite.setCurrentIndex(max(0, boite.findData(self.reglages.value(cle, ''))))
            boite.blockSignals(False)
        self._changer_de_rubriques()
        self.liste.setFocus()

    def _changer_de_rubriques(self, _=None) -> None:
        """Les calendriers propres sont ceux de 1960."""
        propres = self.rubriques.currentIndex() == 0
        if not propres:
            self.calendrier.blockSignals(True)
            self.calendrier.setCurrentIndex(0)
            self.calendrier.blockSignals(False)
        self.calendrier.setEnabled(propres)
        self.aller(self.date)

    def aller(self, jour: date) -> None:
        if not PREMIER <= jour <= DERNIER or self.rubriques.currentIndex() < 0:
            return
        self.date = jour
        self.demande += 1
        numero, rubriques = self.demande, self.rubriques.currentData()
        pays, diocese = self.calendrier.currentData().split('/')
        choix, cle = {'rubrics': rubriques, 'country': pays, 'diocese': diocese}, (jour.year, rubriques, pays, diocese)
        if cle != self.cle:
            self._annoncer(f'Calcul de l’année {jour.year}…')

        def calculer() -> tuple:
            if numero != self.demande:              # dépassée avant d'avoir commencé
                return None, None
            return donnees.annee(choix | {'year': jour.year})['days'], donnees.jour(choix | {'date': jour.isoformat()})

        def montrer(resultat) -> None:
            if numero != self.demande:
                return
            if isinstance(resultat, Exception):
                return self._refuser(resultat)
            self.jours, self.jour = resultat
            self.cle = cle
            self.statusBar().clearMessage()
            self._montrer_la_liste()
            self._montrer_le_jour()

        self.calcul.lancer(calculer, montrer)

    def aujourd_hui(self) -> None:
        self._vider_la_recherche()
        self.aller(date.today())

    def _avancer(self, jours: int) -> None:
        self.aller(self.date + timedelta(jours))

    def _sauter(self, sens: int) -> None:
        """Mois voisin, ou année voisine quand la liste montre toute l'année."""
        self._vider_la_recherche()
        if self.mois.currentIndex() == TOUTE_L_ANNEE:
            self.annee.setValue(self.annee.value() + sens)
            return
        n = self.date.year * 12 + self.date.month - 1 + sens
        if PREMIER.year <= n // 12 <= DERNIER.year:
            self.aller(date(n // 12, n % 12 + 1, 1))

    def _choisir_le_mois(self, mois: int) -> None:
        self._vider_la_recherche()
        if mois == TOUTE_L_ANNEE or mois == self.date.month - 1:
            self._montrer_la_liste()
        else:
            self.aller(date(self.date.year, mois + 1, 1))

    def _choisir_l_annee(self, annee: int) -> None:
        self.aller(date(annee, self.date.month, 1))

    def _choisir(self, index, _=None) -> None:
        if index.isValid() and (jour := date.fromisoformat(index.data(JOUR)['date'])) != self.date:
            self.aller(jour)

    def _tourner(self, sens: int) -> None:
        self.onglets.setCurrentIndex((self.onglets.currentIndex() + sens) % max(1, self.onglets.count()))

    def _vider_la_recherche(self) -> None:
        self.recherche.blockSignals(True)
        self.recherche.clear()
        self.recherche.blockSignals(False)

    # --- Affichage ---

    def _choisis(self) -> tuple[str, list[dict], bool]:
        """Titre de la liste, ses jours, et si elle dépasse un mois."""
        cherche, annee = textes.sans_accent(self.recherche.text().strip()), self.date.year
        if cherche:
            jours = [j for j in self.jours if cherche in textes.sans_accent(' '.join([j['title'], *(c['title'] for c in j['commemorations'])]))]
            return f"{len(jours)} jour{'s' if len(jours) > 1 else ''} en {annee}", jours, True
        if self.mois.currentIndex() == TOUTE_L_ANNEE:
            return f'Ordo de l’année {annee}', self.jours, True
        return f'{textes.MOIS[self.date.month - 1].capitalize()} {annee}', [
            j for j in self.jours if j['date'].startswith(f'{self.date:%Y-%m}')], False

    def _titre_de_la_liste(self) -> str:
        precisions = [*([f'rubriques {self.rubriques.currentText()}'] if self.rubriques.currentIndex() else []),
                      *([self.calendrier.currentText()] if self.calendrier.currentIndex() else [])]
        return self._choisis()[0] + (f" ({', '.join(precisions)})" if precisions else '')

    def _montrer_la_liste(self) -> None:
        if not self.jours:
            return
        if self.mois.currentIndex() != TOUTE_L_ANNEE:
            self.mois.setCurrentIndex(self.date.month - 1)
        self.annee.blockSignals(True)
        self.annee.setValue(self.date.year)
        self.annee.blockSignals(False)
        _, jours, avec_mois = self._choisis()
        self.titre_liste.setText(self._titre_de_la_liste())
        if jours != self.modele.jours or avec_mois != self.modele.avec_mois:
            self.modele.montrer(jours, avec_mois)
        self.statusBar().showMessage('' if jours else 'Aucune fête ni mémoire de ce nom cette année-là.')
        if (rang := self.modele.rang(self.date)) is not None:
            self.liste.setCurrentIndex(self.modele.index(rang))
            self._suivre_le_jour()

    def _suivre_le_jour(self) -> None:
        """Le jour choisi reste visible, une fois la liste mise en page."""
        QTimer.singleShot(0, self, lambda: self.liste.scrollTo(self.liste.currentIndex()))

    def _montrer_le_jour(self) -> None:
        if not self.jour:
            return
        quand, dites = textes.date_longue(date.fromisoformat(self.jour['date'])), textes.memoires(self.jour)
        self.quand.setText(quand.capitalize())
        self.titre.setText(self.jour['title'])
        self.pastille.setPixmap(self._dessiner_la_pastille(textes.TONS.get(self.jour['color'], self.couleurs['survol'])))
        self.traits.setText('  ·  '.join(textes.traits(self.jour)))
        self.memoires.setText(f'Mémoires : {dites}')
        self.memoires.setVisible(bool(dites))
        self.setWindowTitle(f"{self.jour['title']} – Ordo Romanum")
        self.pages = textes.onglets(self.jour, self.simple)
        self.onglets.blockSignals(True)
        while self.onglets.count():
            self.onglets.removeTab(0)
        for nom in self.pages:
            self.onglets.addTab(nom)
        voulu = self.onglet if self.onglet in self.pages else next(iter(self.pages))
        self.onglets.setCurrentIndex(list(self.pages).index(voulu))
        self.onglets.blockSignals(False)
        self._afficher(voulu)

    def _dessiner_la_pastille(self, ton: str) -> QPixmap:
        echelle = self.devicePixelRatioF()
        image = QPixmap(round(16 * echelle), round(16 * echelle))
        image.setDevicePixelRatio(echelle)
        image.fill(Qt.GlobalColor.transparent)
        peintre = QPainter(image)
        peintre.setRenderHint(QPainter.RenderHint.Antialiasing)
        peintre.setPen(QColor(self.couleurs['doux']))
        peintre.setBrush(QColor(ton))
        peintre.drawEllipse(1, 1, 13, 13)
        peintre.end()
        return image

    def _montrer_l_onglet(self, rang: int) -> None:
        if rang >= 0:
            self.onglet = self.onglets.tabText(rang).replace('&', '')
            self._afficher(self.onglet)

    def _afficher(self, nom: str) -> None:
        self.texte.document().setDefaultStyleSheet(textes.feuille(self.couleurs, self.taille))
        self.texte.setHtml(f'<body>{self.pages[nom]}</body>')

    def changer_de_mode(self, simple: bool) -> None:
        self.simple = simple
        self.modes.button(int(simple)).setChecked(True)
        self.actions_de_mode[simple].setChecked(True)
        self._montrer_le_jour()

    def _agrandir(self, sens: int) -> None:
        if self.taille + sens in TAILLES:
            self.taille += sens
            self._colorer()

    def _colorer(self) -> None:
        """Couleurs et polices, selon le thème clair ou sombre du système et la taille choisie."""
        fond = self.palette().color(QPalette.ColorRole.Base)
        self.couleurs = (textes.SOMBRE if fond.lightness() < 128 else textes.CLAIR) | {'fond': fond.name()}
        self.ligne.couleurs = self.couleurs
        police = self.font()
        police.setPointSizeF(self.taille - 1)
        self.liste.setFont(police)
        self.texte.document().setDocumentMargin(14)
        doux, serif = self.couleurs['doux'], f'font-family: {textes.SERIF}; font-weight: 600'
        self.quand.setStyleSheet(f'color: {doux}; font-size: {self.taille}pt')
        self.titre.setStyleSheet(f'{serif}; font-size: {self.taille * 1.8:.0f}pt')
        self.titre_liste.setStyleSheet(f'{serif}; font-size: {self.taille * 1.3:.0f}pt')
        for etiquette in (self.traits, self.memoires):
            etiquette.setStyleSheet(f'font-size: {self.taille}pt')
        self.liste.scheduleDelayedItemsLayout()
        self._suivre_le_jour()
        self._montrer_le_jour()

    def changeEvent(self, evenement: QEvent) -> None:
        super().changeEvent(evenement)
        if evenement.type() == QEvent.Type.PaletteChange and hasattr(self, 'couleurs') \
                and self.palette().color(QPalette.ColorRole.Base).name() != self.couleurs['fond']:
            self._colorer()

    def _annoncer(self, texte: str) -> None:
        self.statusBar().showMessage(texte)

    def _refuser(self, erreur: Exception) -> None:
        self.cle = None
        if not isinstance(erreur, (donnees.Refus, ValueError)):
            traceback.print_exception(erreur)
        self.statusBar().clearMessage()
        QMessageBox.warning(self, 'Ordo Romanum', f'L’ordo n’a pas pu être calculé.\n\n{erreur.args[-1] if erreur.args else erreur}')

    def _a_propos(self) -> None:
        QMessageBox.about(self, 'Ordo Romanum', '<h3>Ordo Romanum</h3><p>Ce qu’il faut dire à l’office et à la messe, chaque jour, selon les '
                          'rubriques choisies.</p><p>Une partie des données vient de Divinum Officium (licence MIT).</p>')

    # --- Impression ---

    def document(self, liste: bool) -> QTextDocument:
        """Toujours en clair, à une taille de papier."""
        document = QTextDocument(self)
        document.setDefaultStyleSheet(textes.feuille(textes.CLAIR, 10))
        document.setHtml('<body>' + (textes.page_de_la_liste(self._titre_de_la_liste(), self._choisis()[1]) if liste
                                     else textes.page_du_jour(self.jour, self.simple)) + '</body>')
        return document

    def pdf(self, liste: bool) -> bytes:
        tampon = QBuffer()
        tampon.open(QIODevice.OpenModeFlag.WriteOnly)
        ecrivain = QPdfWriter(tampon)
        ecrivain.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        ecrivain.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)      # Qt met les siennes, de 2 cm
        ecrivain.setTitle(self._titre_de_la_liste() if liste else self.jour['title'])
        self.document(liste).print_(ecrivain)
        del ecrivain
        return bytes(tampon.data())

    def imprimer(self, liste: bool) -> None:
        if self.jour:
            imprimante = QPrinter(QPrinter.PrinterMode.HighResolution)
            imprimante.setFullPage(True)            # mêmes marges que le PDF
            if QPrintDialog(imprimante, self).exec():
                self.document(liste).print_(imprimante)

    def enregistrer(self, liste: bool) -> None:
        if not self.jour:
            return
        nom = f"ordo-{self.date.isoformat()[:4 if liste and self.mois.currentIndex() == TOUTE_L_ANNEE else 7 if liste else 10]}.pdf"
        chemin, _ = QFileDialog.getSaveFileName(self, 'Enregistrer en PDF', nom, 'PDF (*.pdf)')
        if chemin:
            try:
                Path(chemin).write_bytes(self.pdf(liste))
            except OSError as e:
                QMessageBox.warning(self, 'Ordo Romanum', f'Le fichier n’a pas pu être enregistré.\n\n{e.strerror}')

    # --- Fermeture ---

    def closeEvent(self, evenement) -> None:
        self.demande += 1                           # plus rien à afficher
        self.calcul.fil.waitForDone()
        for cle, valeur in (('simple', self.simple), ('taille', self.taille), ('onglet', self.onglet),
                            ('geometrie', self.saveGeometry()), ('partage', self.partage.saveState())):
            self.reglages.setValue(cle, valeur)
        if self.rubriques.currentIndex() >= 0:
            self.reglages.setValue('rubriques', self.rubriques.currentData())
            self.reglages.setValue('calendrier', self.calendrier.currentData())
        super().closeEvent(evenement)


def lancer() -> int:
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Eclouf.OrdoRomanum')     # son icône dans la barre des tâches
    application = QApplication(sys.argv[:1])
    application.setApplicationName('Ordo Romanum')
    application.setWindowIcon(QIcon(str(ICONE)))
    fenetre = Fenetre(QSettings('Eclouf', 'OrdoRomanum'))
    fenetre.show()
    return application.exec()
