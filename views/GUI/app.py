# -*- encoding:utf-8 -*-
"""
    L'application : une fenêtre Qt qui interroge le moteur directement, sans serveur ni page web.

    À gauche le calendrier (semaine, mois, année ou liste) ou les résultats de la recherche, à droite le jour choisi.
    Le calcul d'une année prend jusqu'à une seconde : il se fait à part (`Calcul`), et seule la dernière demande s'affiche.
"""
import sys
import traceback
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF, QObject, QSettings, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QIcon, QKeySequence, QPageLayout, QPageSize, QPdfWriter, QTextDocument
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListView, QMainWindow,
                               QMenu, QMessageBox, QSplitter, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from views import donnees, recherche
from views.GUI import style, textes
from views.GUI.calendrier import JOUR, Annee, Case, Grille, Saut, Semaine, mois, semaine
from views.GUI.liste import Jours, Ligne
from views.GUI.panneau import Panneau
from views.GUI.style import Choix, Icone, bouton

PREMIER, DERNIER = date(donnees.ANNEES[0], 1, 1), date(donnees.ANNEES[-1], 12, 31)
TAILLES = range(8, 19)      # corps du texte, en points
SEMAINE, MOIS, ANNEE, LISTE = VUES = ['Semaine', 'Mois', 'Année', 'Liste']
THEMES = {'systeme': Qt.ColorScheme.Unknown, 'clair': Qt.ColorScheme.Light, 'sombre': Qt.ColorScheme.Dark}


def _demande(cle: tuple, **suite) -> dict:
    return dict(zip(('rubrics', 'country', 'diocese'), cle)) | suite


@lru_cache(maxsize=60)
def jour_entier(cle: tuple, quand: date) -> dict:
    return donnees.jour(_demande(cle, date=quand.isoformat()))


@lru_cache(maxsize=800)
def textes_du_jour(cle: tuple, quand: str) -> list[tuple[str, str, str]]:
    return recherche.index(donnees.jour(_demande(cle, date=quand)))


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
        self.date, self.jours, self.jour = date.today(), {}, None
        self.cle = None                 # (rubriques, pays, diocèse) de self.jours
        self.demande = self.quete = 0   # dernière demande d'un jour, dernière recherche
        self.resultats, self.cherchee, self.annee_cherchee = [], None, 0
        self.resumes, self.a_ouvrir, self.muet = {}, False, False
        self.taille = reglages.value('taille', 11, int)
        self.theme = theme if (theme := reglages.value('theme', 'systeme')) in THEMES else 'systeme'
        self.lundi = reglages.value('lundi', False, bool)
        self.vue = vue if (vue := reglages.value('vue', MOIS)) in VUES else MOIS
        self.setWindowTitle('Ordo Romanum')
        self._construire()
        self._menus()
        self.resize(1380, 860)
        if geometrie := reglages.value('geometrie'):
            self.restoreGeometry(geometrie)
        if volets := reglages.value('volets'):
            self.volets.restoreState(volets)
        self.panneau.setVisible(reglages.value('panneau', True, bool))
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._colorer)
        self._choisir_le_theme(self.theme)
        self._annoncer('Ouverture de l’ordo…')
        self.calcul.lancer(lambda: (donnees.rubriques({}), donnees.calendriers({})), self._ouvrir)

    # --- Construction ---

    def _construire(self) -> None:
        self.panneau = Panneau(self.reglages.value('simple', True, bool), self.reglages.value('onglet', textes.MESSE))
        self.panneau.avance.connect(self._avancer)
        self.panneau.ferme.connect(lambda: self._montrer_le_panneau(False))
        self.panneau.change.connect(lambda: self.actions_de_mode[self.panneau.simple].setChecked(True))
        gauche = QWidget()
        colonne = QVBoxLayout(gauche)
        colonne.setContentsMargins(0, 0, 0, 0)
        colonne.addLayout(self._barre_du_calendrier())
        colonne.addWidget(self._vues(), 1)
        self.volets = QSplitter()
        self.volets.addWidget(gauche)
        self.volets.addWidget(self.panneau)
        self.volets.setChildrenCollapsible(False)
        self.volets.setHandleWidth(12)
        self.volets.setSizes([880, 470])
        self.volets.setStretchFactor(0, 2)
        self.volets.setStretchFactor(1, 1)
        centre = QWidget()
        centre.setObjectName('centre')
        pile = QVBoxLayout(centre)
        pile.setContentsMargins(16, 12, 16, 14)
        pile.setSpacing(12)
        pile.addLayout(self._barre_du_haut())
        pile.addWidget(self.volets, 1)
        self.setCentralWidget(centre)

    def _barre_du_haut(self) -> QHBoxLayout:
        self.recherche, self.rubriques, self.calendrier = QLineEdit(), QComboBox(), QComboBox()
        self.recherche.setPlaceholderText('Rechercher : saint Joseph, 25 décembre, mars 2028, violet, Quatre-Temps…')
        self.recherche.setAccessibleName('Rechercher dans l’ordo')
        self.recherche.setClearButtonEnabled(True)
        self.recherche.setMaximumWidth(620)
        self.recherche.setFixedHeight(36)
        self.loupe = self.recherche.addAction(QIcon(), QLineEdit.ActionPosition.LeadingPosition)
        self.attente = QTimer(self, singleShot=True, interval=180)      # une recherche par mot, pas par lettre
        self.attente.timeout.connect(self.chercher)
        self.recherche.textChanged.connect(self._taper)
        self.recherche.returnPressed.connect(self._valider_la_recherche)
        self.bouton_imprimer = Icone('imprimer', 'Imprimer le jour', lambda: self.imprimer(False))
        self.bouton_menu = Icone('menu', 'Menu (F10)')
        self.bouton_menu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        rangee = QHBoxLayout()
        rangee.setSpacing(8)
        rangee.addWidget(self.recherche, 1)
        rangee.addStretch()
        for nom, champ in (('Rubriques', self.rubriques), ('Calendrier', self.calendrier)):
            etiquette = QLabel(nom)
            etiquette.setObjectName('etiquette')
            champ.setAccessibleName(nom)
            champ.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
            rangee.addWidget(etiquette)
            rangee.addWidget(champ)
        rangee.addWidget(self.bouton_imprimer)
        rangee.addWidget(self.bouton_menu)
        self.rubriques.currentIndexChanged.connect(self._changer_de_rubriques)
        self.calendrier.currentIndexChanged.connect(lambda _: self._recalculer())
        return rangee

    def _barre_du_calendrier(self) -> QHBoxLayout:
        self.saut = Saut(self)
        self.saut.choisi.connect(self._sauter_au_mois)
        self.avant, self.apres = (Icone(dessin, '', lambda sens=sens: self._sauter(sens)) for dessin, sens in (('avant', -1), ('apres', 1)))
        self.periode = bouton('', lambda: self.saut.ouvrir(self.date.year, self.periode), 'Choisir un mois et une année')
        self.periode.setObjectName('periode')
        self.annonce = QLabel()
        self.annonce.setObjectName('annonce')
        self.annonce.setWordWrap(True)
        self.choix_de_vue = Choix('Vue', VUES, self.vue)
        self.choix_de_vue.choisi.connect(self.changer_de_vue)
        self.partout = QCheckBox('Aussi dans les textes')
        self.partout.setToolTip('Chercher aussi dans la messe, l’office et le martyrologe de chaque jour')
        self.partout.toggled.connect(lambda _: self.chercher())
        self.retour = bouton('Fermer', self._fermer_la_recherche, 'Revenir au calendrier (Échap)')
        rangee = QHBoxLayout()
        rangee.setSpacing(6)
        for champ in (bouton('Aujourd’hui', self.aujourd_hui), self.avant, self.apres, self.periode):
            rangee.addWidget(champ)
        rangee.addWidget(self.annonce, 1)
        for champ in (self.partout, self.retour, self.choix_de_vue):
            rangee.addWidget(champ)
        return rangee

    def _vues(self) -> QStackedWidget:
        self.semaine, self.mois, self.annee = Semaine('Semaine', Case), Grille('Mois', Case), Annee()
        for vue in (self.semaine, self.mois, self.annee):
            vue.choisi.connect(self._cliquer)
            vue.deplace.connect(self._avancer)
            vue.tourne.connect(self._sauter)
            vue.ouvre.connect(lambda: self._montrer_le_panneau(True))
        self.annee.mois_choisi.connect(self._ouvrir_le_mois)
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
        self.liste.clicked.connect(lambda _: self._montrer_le_panneau(True))
        self.liste.activated.connect(lambda _: self._fermer_la_recherche())
        self.cadre = QFrame()                       # la liste seule est sur une carte : les autres vues ont les leurs
        self.cadre.setObjectName('carte')
        QVBoxLayout(self.cadre).addWidget(self.liste)
        self.pages = QStackedWidget()
        for page in (self.semaine, self.mois, self.annee, self.cadre):
            self.pages.addWidget(page)
        return self.pages

    def _menus(self) -> None:
        def action(menu: QMenu, texte: str, suite, *raccourcis, coche: bool | None = None) -> QAction:
            a = QAction(texte, self)
            a.setShortcuts([QKeySequence(r) for r in raccourcis])
            a.triggered.connect(lambda _=False: suite())
            if coche is not None:
                a.setCheckable(True)
                a.setChecked(coche)
            menu.addAction(a)
            self.addAction(a)                       # le raccourci vaut dans toute la fenêtre, menu fermé
            return a

        def un_seul(actions) -> None:
            groupe = QActionGroup(self)
            for a in actions:
                groupe.addAction(a)

        menu = QMenu(self)
        self.bouton_menu.setMenu(menu)
        ouvrir = QAction(self, shortcut='F10')
        ouvrir.triggered.connect(self.bouton_menu.showMenu)
        self.addAction(ouvrir)
        aller, affichage = QMenu('&Aller', menu), QMenu('A&ffichage', menu)
        action(menu, 'Imprimer le &jour…', lambda: self.imprimer(False), QKeySequence.StandardKey.Print)
        action(menu, 'Imprimer la &liste…', lambda: self.imprimer(True), 'Ctrl+Shift+P')
        action(menu, '&Enregistrer le jour en PDF…', lambda: self.enregistrer(False), QKeySequence.StandardKey.Save)
        action(menu, 'Enregistrer la li&ste en PDF…', lambda: self.enregistrer(True), 'Ctrl+Shift+S')
        menu.addSeparator()
        menu.addMenu(aller)
        menu.addMenu(affichage)
        menu.addSeparator()
        action(menu, 'À &propos', self._a_propos)
        action(menu, '&Quitter', self.close, 'Ctrl+Q')
        action(aller, '&Rechercher', self._ecrire_la_recherche, QKeySequence.StandardKey.Find)
        action(aller, '&Aujourd’hui', self.aujourd_hui, 'Ctrl+T')
        aller.addSeparator()
        action(aller, '&Veille', lambda: self._avancer(-1), 'Alt+Left')
        action(aller, '&Lendemain', lambda: self._avancer(1), 'Alt+Right')
        action(aller, 'Période &précédente', lambda: self._sauter(-1), 'Alt+Up')
        action(aller, 'Période &suivante', lambda: self._sauter(1), 'Alt+Down')
        aller.addSeparator()
        action(aller, '&Heure précédente', lambda: self.panneau.onglets.tourner(-1), 'Ctrl+PgUp')
        action(aller, 'Heure s&uivante', lambda: self.panneau.onglets.tourner(1), 'Ctrl+PgDown')
        self.actions_de_vue = {v: action(affichage, v, lambda v=v: self.changer_de_vue(v), f'Ctrl+{n}', coche=v == self.vue)
                               for n, v in enumerate(VUES, 1)}
        un_seul(self.actions_de_vue.values())
        affichage.addSeparator()
        self.actions_de_mode = {simple: action(affichage, texte, lambda simple=simple: self.panneau.changer_de_mode(simple), raccourci,
                                               coche=self.panneau.simple == simple)
                                for texte, simple, raccourci in (('Mode simpl&e', True, 'Ctrl+5'), ('Mode &détaillé', False, 'Ctrl+6'))}
        un_seul(self.actions_de_mode.values())
        affichage.addSeparator()
        self.action_du_panneau = action(affichage, '&Panneau du jour', lambda: self._montrer_le_panneau(self.panneau.isHidden()), 'F9',
                                        coche=self.reglages.value('panneau', True, bool))
        action(affichage, 'Semaine commençant le l&undi', self._changer_de_semaine, coche=self.lundi)
        affichage.addSeparator()
        action(affichage, 'Texte plus &grand', lambda: self._agrandir(1), QKeySequence.StandardKey.ZoomIn, 'Ctrl+=')
        action(affichage, 'Texte plus pe&tit', lambda: self._agrandir(-1), QKeySequence.StandardKey.ZoomOut)
        affichage.addSeparator()
        un_seul([action(affichage, texte, lambda cle=cle: self._choisir_le_theme(cle), coche=cle == self.theme)
                 for cle, texte in (('systeme', 'Couleurs du s&ystème'), ('clair', 'Couleurs &claires'), ('sombre', 'Couleurs s&ombres'))])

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
        self.pages.currentWidget().setFocus()

    def _changer_de_rubriques(self, _=None) -> None:
        """Les calendriers propres sont ceux de 1960."""
        propres = self.rubriques.currentIndex() == 0
        if not propres:
            self.calendrier.blockSignals(True)
            self.calendrier.setCurrentIndex(0)
            self.calendrier.blockSignals(False)
        self.calendrier.setEnabled(propres)
        self._recalculer()

    def _recalculer(self) -> None:
        self.aller(self.date)
        if self.recherche.text().strip():
            self.chercher()

    def _cle(self) -> tuple:
        return (self.rubriques.currentData(), *self.calendrier.currentData().split('/'))

    def aller(self, jour: date) -> None:
        if not PREMIER <= jour <= DERNIER or self.rubriques.currentIndex() < 0:
            return
        self.date = jour
        self.demande += 1
        numero, cle = self.demande, self._cle()
        sept = [d for d in semaine(jour, self.lundi) if d] if self.vue == SEMAINE else [jour]
        annees = sorted({d.year for d in (*sept, jour)})
        if cle != self.cle or any(date(a, 1, 1) not in self.jours for a in annees):
            self._annoncer(f'Calcul de l’année {jour.year}…')

        def calculer() -> tuple | None:
            if numero != self.demande:              # dépassée avant d'avoir commencé
                return None
            return ({date.fromisoformat(j['date']): j for a in annees for j in donnees.annee(_demande(cle, year=a))['days']},
                    jour_entier(cle, jour), {d: jour_entier(cle, d)['summary'] for d in sept})

        def montrer(resultat) -> None:
            if numero != self.demande:
                return
            if isinstance(resultat, Exception):
                return self._refuser(resultat)
            jours, self.jour, self.resumes = resultat
            if cle != self.cle or jours.keys() != self.jours.keys():        # sinon, les mêmes jours : rien à redessiner
                self.jours = jours
            self.cle = cle
            self._annoncer('')
            self._montrer_la_vue()
            self.setWindowTitle(f"{self.jour['title']} – Ordo Romanum")
            self.setWindowIcon(style.logo(self.jour['color']))
            self.panneau.montrer(self.jour)

        self.calcul.lancer(calculer, montrer)

    def aujourd_hui(self) -> None:
        self._oublier_la_recherche()
        self.aller(date.today())

    def _cliquer(self, jour: date) -> None:
        self._montrer_le_panneau(True)
        self.aller(jour)

    def _avancer(self, jours: int) -> None:
        self.aller(self.date + timedelta(jours))

    def _sauter(self, sens: int) -> None:
        """Semaine, mois ou année voisine ; pendant une recherche, la même dans l'année voisine."""
        if self.recherche.text().strip():
            if self.annee_cherchee + sens in donnees.ANNEES:
                self.annee_cherchee += sens
                self.chercher()
        elif self.vue == SEMAINE:
            self._avancer(7 * sens)
        elif self.vue == ANNEE:
            self._sauter_au_mois(self.date.year + sens, self.date.month)
        else:
            n = self.date.year * 12 + self.date.month - 1 + sens
            self._sauter_au_mois(n // 12, n % 12 + 1)

    def _sauter_au_mois(self, annee: int, numero: int) -> None:
        if annee in donnees.ANNEES:
            self.aller(date(annee, numero, 1))

    def _ouvrir_le_mois(self, numero: int) -> None:
        self.date = self.date if self.date.month == numero else date(self.date.year, numero, 1)
        self.changer_de_vue(MOIS)

    def changer_de_vue(self, vue: str) -> None:
        self._oublier_la_recherche()
        self.vue = vue
        self.choix_de_vue.choisir(vue)
        self.actions_de_vue[vue].setChecked(True)
        self.aller(self.date)
        self._montrer_la_vue()
        (self.liste if vue == LISTE else self.pages.currentWidget()).setFocus()

    def _changer_de_semaine(self) -> None:
        self.lundi = not self.lundi
        self.aller(self.date)

    def _montrer_le_panneau(self, visible: bool) -> None:
        self.panneau.setVisible(visible)
        self.action_du_panneau.setChecked(visible)

    def _choisir(self, index, _=None) -> None:
        if index.isValid() and (jour := date.fromisoformat(index.data(JOUR)['date'])) != self.date:
            self.aller(jour)

    # --- Recherche ---

    def _ecrire_la_recherche(self) -> None:
        self.recherche.setFocus()
        self.recherche.selectAll()

    def _taper(self, texte: str) -> None:
        if self.muet:
            return
        if texte.strip():
            self.annee_cherchee = 0
            self.attente.start()
        else:
            self._fermer_la_recherche()

    def _oublier_la_recherche(self) -> None:
        self.attente.stop()
        self.quete += 1
        self.cherchee = None
        self.muet = True                # `blockSignals` laisserait la croix d'effacement affichée
        self.recherche.clear()
        self.muet = False

    def _fermer_la_recherche(self) -> None:
        """Retour au calendrier, sur le jour choisi."""
        if self.cherchee or self.attente.isActive():
            self._oublier_la_recherche()
            self._annoncer('')
            self.aller(self.date)
            self._montrer_la_vue()

    def _valider_la_recherche(self) -> None:
        """Entrée : une date s'ouvre dans le calendrier ; sinon, le premier résultat."""
        if self.attente.isActive():
            self.attente.stop()
            self.chercher()
        if self.cherchee:
            self.a_ouvrir = True
            self._ouvrir_le_premier()

    def _ouvrir_le_premier(self) -> None:
        if not self.resultats or not self.a_ouvrir:
            return
        self.a_ouvrir = False
        self.aller(date.fromisoformat(self.resultats[0]['date']))
        if self.cherchee.mots:
            self.liste.setFocus()
        else:
            self._oublier_la_recherche()
            self._montrer_la_vue()
            self.pages.currentWidget().setFocus()

    def chercher(self) -> None:
        texte = self.recherche.text().strip()
        if not texte or self.rubriques.currentIndex() < 0:
            return
        self.quete += 1
        self.a_ouvrir = False
        numero, cle, partout = self.quete, self._cle(), self.partout.isChecked()
        lue = recherche.lire(texte, self.date.year, date.today())
        if not self.annee_cherchee:
            self.annee_cherchee = lue.annee
        lue = recherche.replace(lue, annee=self.annee_cherchee)
        self.cherchee, self.resultats = lue, []
        if lue.annee not in donnees.ANNEES:
            self._montrer_la_vue()
            return self._annoncer(f'L’ordo va de {donnees.ANNEES[0]} à {donnees.ANNEES[-1]}.')
        self._annoncer('Recherche…')

        def par_les_noms() -> tuple | None:
            if numero != self.quete:
                return None
            jours = donnees.annee(_demande(cle, year=lue.annee))['days']
            trouves, corrigee = recherche.trouver(jours, lue), None
            if not trouves and not partout and (corrigee := recherche.corriger(jours, lue)):
                trouves = recherche.trouver(jours, corrigee)
            return trouves, ' '.join(corrigee.mots) if trouves and corrigee else '', lue.dates(jours)

        def montrer(resultat) -> None:
            if numero != self.quete:
                return
            if isinstance(resultat, Exception):
                return self._refuser(resultat)
            self.resultats, corrige, jours = resultat
            self._annoncer(f'Rien pour « {texte} » : voici « {corrige} ».' if corrige else '' if self.resultats or partout else
                           'Aucun jour de ce nom cette année-là.' if lue.mots else 'Cette date n’existe pas.')
            self._montrer_la_vue()
            if partout and lue.mots:
                deja = {j['date'] for j in self.resultats}
                continuer([j for j in jours if j['date'] not in deja])
            self._ouvrir_le_premier()

        def continuer(reste: list[dict]) -> None:
            """Les textes se cherchent par quinze jours : la fenêtre peut demander autre chose entre-temps."""
            if not reste:
                self._annoncer('' if self.resultats else 'Rien non plus dans les textes cette année-là.')
                return self._ouvrir_le_premier()
            self._annoncer(f"Recherche dans les textes : {textes.MOIS[int(reste[0]['date'][5:7]) - 1]}…")

            def lire_les_textes() -> list[dict]:
                return [j | {'extrait': e} for j in reste[:15] if numero == self.quete
                        and (e := recherche.dans_les_textes(textes_du_jour(cle, j['date']), lue))]

            def ajouter(trouves) -> None:
                if numero != self.quete:
                    return
                if isinstance(trouves, Exception):
                    return self._refuser(trouves)
                self.resultats = self.resultats + trouves
                if trouves:
                    self._montrer_la_vue()
                continuer(reste[15:])

            self.calcul.lancer(lire_les_textes, ajouter)

        self.calcul.lancer(par_les_noms, montrer)

    # --- Affichage ---

    def _choisis(self) -> tuple[str, list[dict]]:
        """La période affichée et ses jours ; pendant une recherche, ses résultats."""
        if self.cherchee:
            n = len(self.resultats)
            return f"{n or 'Aucun'} jour{'s' if n > 1 else ''} en {self.cherchee.annee}", self.resultats
        d = self.date
        if self.vue == SEMAINE:
            sept = [x for x in semaine(d, self.lundi) if x]
            return textes.periode(sept[0], sept[-1]), [self.jours[x] for x in sept if x in self.jours]
        if self.vue == ANNEE:
            return str(d.year), [j for x, j in self.jours.items() if x.year == d.year]
        return f'{textes.MOIS[d.month - 1].capitalize()} {d.year}', [j for x, j in self.jours.items() if (x.year, x.month) == (d.year, d.month)]

    def _montrer_la_vue(self) -> None:
        titre, jours = self._choisis()
        en_liste = bool(self.cherchee) or self.vue == LISTE
        self.periode.setText(titre)
        self.periode.setEnabled(not self.cherchee)
        self.periode.setToolTip('' if self.cherchee else 'Choisir un mois et une année')
        for champ in (self.partout, self.retour):
            champ.setVisible(bool(self.cherchee))
        self.choix_de_vue.setVisible(not self.cherchee)
        quoi = 'Année' if self.cherchee or self.vue == ANNEE else 'Semaine' if self.vue == SEMAINE else 'Mois'
        for b, sens in ((self.avant, 'précédent'), (self.apres, 'suivant')):
            b.setToolTip(f"{quoi} {sens}{'e' if quoi != 'Mois' else ''}")
            b.setAccessibleName(b.toolTip())
        self.pages.setCurrentIndex(VUES.index(LISTE) if en_liste else VUES.index(self.vue))
        if en_liste:
            self._montrer_la_liste(jours)
        elif self.jours and self.date in self.jours:
            if self.vue == MOIS:
                self.mois.montrer(mois(self.date.year, self.date.month, self.lundi), self.jours, self.date)
            elif self.vue == ANNEE:
                self.annee.montrer(self.date.year, self.jours, self.date, self.lundi)
            else:
                self.semaine.montrer_la_semaine(semaine(self.date, self.lundi), self.jours, self.date, self.resumes)

    def _montrer_la_liste(self, jours: list[dict]) -> None:
        """Le changement de liste ne choisit pas un autre jour."""
        avec_mois = bool(self.cherchee)
        if jours != self.modele.jours or avec_mois != self.modele.avec_mois:
            self.modele.montrer(jours, avec_mois)
        if (rang := self.modele.rang(self.date)) is not None:
            self.liste.setCurrentIndex(self.modele.index(rang))
            QTimer.singleShot(0, self, lambda: self.liste.scrollTo(self.liste.currentIndex()))      # une fois la liste mise en page

    def _titre_de_la_liste(self) -> str:
        titre = f'« {self.recherche.text().strip()} » : {self._choisis()[0].lower()}' if self.cherchee else self._choisis()[0]
        precisions = [*([f'rubriques {self.rubriques.currentText()}'] if self.rubriques.currentIndex() else []),
                      *([self.calendrier.currentText()] if self.calendrier.currentIndex() else [])]
        return ('Ordo de l’année ' if self.vue == ANNEE and not self.cherchee else '') + titre + (
            f" ({', '.join(precisions)})" if precisions else '')

    def _agrandir(self, sens: int) -> None:
        if self.taille + sens in TAILLES:
            self.taille += sens
            self._colorer()

    def _choisir_le_theme(self, theme: str) -> None:
        self.theme = theme
        QGuiApplication.styleHints().setColorScheme(THEMES[theme])
        self._colorer()

    def _colorer(self, _=None) -> None:
        """Couleurs et polices, selon le thème et la taille choisis."""
        systeme_sombre = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        c = self.couleurs = textes.SOMBRE if self.theme == 'sombre' or self.theme == 'systeme' and systeme_sombre else textes.CLAIR
        QApplication.setPalette(style.palette(c))
        self.setStyleSheet(style.feuille(c, self.taille))
        self.loupe.setIcon(style.icone('chercher', c['doux']))
        for i in (self.avant, self.apres, self.bouton_imprimer, self.bouton_menu, *self.saut.icones):
            i.colorer(c)
        self.ligne.couleurs = c
        for vue in (self.semaine, self.mois):
            vue.couleurs, vue.taille = c, self.taille
            vue.viewport().update()
        self.annee.colorer(c, self.taille)
        self.liste.scheduleDelayedItemsLayout()
        self.panneau.colorer(c, self.taille)
        if self.jour:
            self._montrer_la_vue()

    def keyPressEvent(self, evenement) -> None:
        if evenement.key() == Qt.Key.Key_Escape:
            self._fermer_la_recherche()
        else:
            super().keyPressEvent(evenement)

    def _annoncer(self, texte: str) -> None:
        self.annonce.setText(texte)

    def _refuser(self, erreur: Exception) -> None:
        self.cle = None
        if not isinstance(erreur, (donnees.Refus, ValueError)):
            traceback.print_exception(erreur)
        self._annoncer('')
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
                                     else textes.page_du_jour(self.jour, self.panneau.simple)) + '</body>')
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
        quoi = self.date.isoformat()
        if liste:
            quoi = f'recherche-{self.cherchee.annee}' if self.cherchee else f'semaine-{self.date}' if self.vue == SEMAINE \
                else quoi[:4 if self.vue == ANNEE else 7]
        nom = f'ordo-{quoi}.pdf'
        chemin, _ = QFileDialog.getSaveFileName(self, 'Enregistrer en PDF', nom, 'PDF (*.pdf)')
        if chemin:
            try:
                Path(chemin).write_bytes(self.pdf(liste))
            except OSError as e:
                QMessageBox.warning(self, 'Ordo Romanum', f'Le fichier n’a pas pu être enregistré.\n\n{e.strerror}')

    # --- Fermeture ---

    def closeEvent(self, evenement) -> None:
        self.demande += 1                           # plus rien à afficher
        self.quete += 1
        self.calcul.fil.waitForDone()
        for cle, valeur in (('simple', self.panneau.simple), ('taille', self.taille), ('onglet', self.panneau.onglet), ('vue', self.vue),
                            ('theme', self.theme), ('lundi', self.lundi), ('panneau', not self.panneau.isHidden()),
                            ('geometrie', self.saveGeometry()), ('volets', self.volets.saveState())):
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
    application.setStyle('Fusion')              # le même dessin partout ; les couleurs sont dans style.py
    application.setApplicationName('Ordo Romanum')
    application.setWindowIcon(style.logo(None))     # jusqu'au premier jour affiché
    fenetre = Fenetre(QSettings('Eclouf', 'OrdoRomanum'))
    fenetre.show()
    return application.exec()
