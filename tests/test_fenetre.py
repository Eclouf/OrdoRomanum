# -*- encoding:utf-8 -*-
"""Application de bureau : la fenêtre, conduite comme par l'utilisateur mais sans s'ouvrir à l'écran."""
import subprocess
import sys
import time
from datetime import date, timedelta
from html import unescape

import pytest

pytest.importorskip('PySide6')
from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from references import RACINE  # noqa: E402
from views import donnees  # noqa: E402
from views.GUI import app, textes  # noqa: E402


@pytest.fixture(scope='module')
def qt():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ouvrir(qt, tmp_path):
    """Ouvre la fenêtre ; une seconde retrouve les réglages que la première a laissés."""
    ouvertes = []

    def ouvrir(**reglages):
        r = QSettings(str(tmp_path / 'reglages.ini'), QSettings.Format.IniFormat)
        for cle, valeur in reglages.items():
            r.setValue(cle, valeur)
        fenetre = app.Fenetre(r)
        ouvertes.append(fenetre)
        fenetre.show()
        attendre(fenetre)
        return fenetre

    yield ouvrir
    for fenetre in ouvertes:
        fenetre.close()


def attendre(fenetre) -> None:
    """Jusqu'à ce que le jour et la recherche demandés soient affichés."""
    limite = time.monotonic() + 30
    while True:
        QApplication.processEvents()
        if fenetre.cle and fenetre.jour and fenetre.jour['date'] == fenetre.date.isoformat() and fenetre.cle == fenetre._cle() \
                and not fenetre.attente.isActive() and not fenetre.annonce.text().endswith('…') and not fenetre.calcul.fil.activeThreadCount():
            break
        assert time.monotonic() < limite, 'rien ne s’affiche'
        time.sleep(.005)
    for _ in range(5):
        QApplication.processEvents()


def aller(fenetre, jour: str) -> None:
    fenetre.aller(date.fromisoformat(jour))
    attendre(fenetre)


def choisir(fenetre, boite, nom: str) -> None:
    boite.setCurrentText(nom)
    attendre(fenetre)


def chercher(fenetre, texte: str) -> list[str]:
    fenetre.recherche.setText(texte)
    attendre(fenetre)
    return [j['date'] for j in fenetre.modele.jours]


def cliquer(vue, jour: str) -> None:
    """Un clic au milieu de la case du jour."""
    d, m = date.fromisoformat(jour), vue.modele
    case = next(m.index(r, c) for r, rangee in enumerate(m.dates) for c, x in enumerate(rangee) if x == d)
    QTest.mouseClick(vue.viewport(), Qt.MouseButton.LeftButton, pos=vue.visualRect(case).center())


HEURES = ['Messe', 'Matines', 'Laudes', 'Prime', 'Tierce', 'Sexte', 'None', 'Vêpres', 'Complies', 'Martyrologe']


def test_ouverture(ouvrir):
    f = ouvrir()
    assert f.date == date.today() and f.panneau.quand.text().lower() == textes.date_longue(date.today())
    assert [f.rubriques.itemText(n) for n in range(f.rubriques.count())] == ['de 1960', 'de 1955', 'de 1954', 'de 1939', 'de 1906']
    assert f.calendrier.count() == 4 and f.panneau.onglets.noms == ['Messe et office', 'Martyrologe']
    assert f.vue == app.MOIS and f.mois.currentIndex().data(app.JOUR)['date'] == date.today().isoformat()


def test_logo_de_la_couleur_du_jour(ouvrir):
    f = ouvrir()
    jours = {j['color']: j['date'] for j in donnees.annee({'rubrics': '1960', 'year': 2026})['days']}
    assert jours.keys() == textes.TONS.keys()
    for couleur, jour in jours.items():
        aller(f, jour)
        image = f.windowIcon().pixmap(64, 64).toImage()
        assert image.pixelColor(image.rect().center()).name() == textes.TONS[couleur], couleur


def test_modes_et_heures(ouvrir):
    f = ouvrir()
    p = f.panneau
    choisir(f, f.rubriques, 'de 1939')
    aller(f, '2026-08-22')
    assert p.titre.text() == 'Octave de l’Assomption' and p.traits.text() == 'Blanc  ·  Double majeur'
    assert p.memoires.text().startswith('Mémoires : Vigile de saint Barthélemy, Apôtre (à laudes seulement) ; Saints')
    assert 'Gaudeamus omnes in Domino' in p.texte.toPlainText()
    p.modes.bouton('Détaillé').click()
    attendre(f)
    assert p.onglets.noms == HEURES and f.actions_de_mode[False].isChecked()
    boutons = [b.geometry() for b in p.onglets.groupe.buttons()]                # sur deux rangées, sans se recouvrir
    assert not any(a.intersects(b) for n, a in enumerate(boutons) for b in boutons[:n]) and all(p.onglets.rect().contains(b) for b in boutons)
    p.onglets.bouton('Vêpres').click()
    assert 'Premières vêpres : 13e dimanche après la Pentecôte' in p.texte.toPlainText().replace('\xa0', ' ')
    f._avancer(1)                                                               # l'heure choisie reste d'un jour à l'autre
    attendre(f)
    assert f.date == date(2026, 8, 23) and p.onglets.courant == 'Vêpres'


def test_rubriques_sans_heures(ouvrir):
    """1906 n'a pas encore les heures : une seule page, même au mode détaillé, et le choix du mode s'efface."""
    f = ouvrir()
    p = f.panneau
    p.changer_de_mode(False)
    choisir(f, f.rubriques, 'de 1906')
    aller(f, '2026-12-26')
    assert p.onglets.noms == ['Office', 'Martyrologe'] and p.modes.isHidden()
    assert 'ne le sont pas encore' in p.texte.toPlainText() and 'Mémoires à vêpres' in p.texte.toPlainText()
    choisir(f, f.rubriques, 'de 1939')
    attendre(f)
    assert p.onglets.noms == HEURES and not p.modes.isHidden()


def test_calendrier_propre(ouvrir):
    f = ouvrir()
    choisir(f, f.calendrier, 'France – Strasbourg')
    aller(f, '2026-12-14')
    assert f.panneau.titre.text().startswith('Sainte Odile') and 'fête transférée du dimanche 13 décembre 2026' in f.panneau.traits.text()
    assert f.periode.text() == 'Décembre 2026' and f._titre_de_la_liste() == 'Décembre 2026 (France – Strasbourg)'
    choisir(f, f.rubriques, 'de 1955')                                          # les calendriers propres sont ceux de 1960
    assert f.calendrier.currentIndex() == 0 and not f.calendrier.isEnabled()


def test_mois(ouvrir):
    f = ouvrir()
    aller(f, '2027-03-19')
    semaines = f.mois.modele.dates
    assert len(semaines) == 5 and semaines[0] == [None] + [date(2027, 3, n) for n in range(1, 7)]       # du dimanche au samedi
    cliquer(f.mois, '2027-03-28')
    attendre(f)
    assert f.panneau.titre.text() == 'Dimanche de Pâques'
    for touche, jour in ((Qt.Key.Key_Left, '2027-03-27'), (Qt.Key.Key_Up, '2027-03-20'), (Qt.Key.Key_PageDown, '2027-04-01'),
                         (Qt.Key.Key_Right, '2027-04-02'), (Qt.Key.Key_Down, '2027-04-09')):
        QTest.keyClick(f.mois, touche)
        attendre(f)
        assert f.date.isoformat() == jour
    f._changer_de_semaine()
    attendre(f)
    assert f.mois.modele.dates[0][3] == date(2027, 4, 1)                        # du lundi au dimanche


def test_semaine(ouvrir):
    f = ouvrir()
    f.changer_de_vue(app.SEMAINE)
    aller(f, '2027-01-01')
    sept = [date(2026, 12, 27) + timedelta(n) for n in range(7)]                # à cheval sur deux années
    assert f.semaine.sept == sept and f.periode.text() == '27 déc. 2026 – 2 janv. 2027' and all(f.semaine.resumes[d] for d in sept)
    assert [j['title'] for j in f._choisis()[1]][1::5] == ['Les Saints Innocents', 'Bienheureuse Vierge Marie le samedi']
    assert f.semaine.modele.rowCount() == 1
    f.semaine.resize(500, 600)                                                  # étroite, elle se lit en lignes
    assert f.semaine.modele.rowCount() == 7
    f._sauter(1)
    attendre(f)
    assert f.date == date(2027, 1, 8) and f.periode.text() == '3 – 9 janvier 2027'


def test_annee(ouvrir):
    f = ouvrir()
    f.changer_de_vue(app.ANNEE)
    aller(f, '2028-02-29')
    assert f.periode.text() == '2028' and sum(bool(d) for p in f.annee.petits for s in p.modele.dates for d in s) == 366
    cliquer(f.annee.petits[7], '2028-08-15')
    attendre(f)
    assert f.panneau.titre.text().startswith('Assomption')
    f._sauter(1)
    attendre(f)
    assert f.date == date(2029, 8, 1)
    f.annee.mois_choisi.emit(4)
    attendre(f)
    assert f.vue == app.MOIS and f.date == date(2029, 4, 1) and f.choix_de_vue.courant == app.MOIS and f.actions_de_vue[app.MOIS].isChecked()


def test_fenetre_etroite(ouvrir):
    """À la plus petite taille, aucun bouton n'est coupé."""
    f = ouvrir()
    f.changer_de_vue(app.SEMAINE)
    aller(f, '2027-01-01')
    f.resize(f.minimumSizeHint())
    for _ in range(5):
        QApplication.processEvents()
    for b in (f.periode, *(b for choix in (f.choix_de_vue, f.panneau.modes, f.panneau.onglets) for b in choix.groupe.buttons())):
        assert b.width() >= b.fontMetrics().horizontalAdvance(b.text()) + 4, b.text()


def test_choix_d_un_mois(ouvrir):
    f = ouvrir()
    f.saut.ouvrir(2027, f.periode)
    f.saut._tourner(-1)
    f.saut._choisir(5)
    attendre(f)
    assert f.date == date(2026, 5, 1) and f.saut.isHidden()


def test_liste(ouvrir):
    f = ouvrir()
    f.changer_de_vue(app.LISTE)
    aller(f, '2024-02-10')
    assert f.modele.rowCount() == 29
    QTest.keyClick(f.liste, Qt.Key.Key_Down)
    attendre(f)
    assert f.date == date(2024, 2, 11)


def test_panneau_masque(ouvrir):
    f = ouvrir()
    f.panneau.ferme.emit()
    assert f.panneau.isHidden() and not f.action_du_panneau.isChecked()
    aller(f, '2027-03-19')
    assert f.panneau.isHidden()
    cliquer(f.mois, '2027-03-20')                                               # un clic sur un jour le rouvre
    assert not f.panneau.isHidden() and f.action_du_panneau.isChecked()


def test_recherche(ouvrir):
    f = ouvrir()
    aller(f, '2027-06-01')
    assert chercher(f, 'saint joseph')[:2] == ['2027-03-19', '2027-05-01'] and f.periode.text() == '4 jours en 2027'
    assert f.date == date(2027, 6, 1)                                           # chercher ne change pas le jour affiché
    f._sauter(1)                                                                # la même recherche, l'année suivante
    attendre(f)
    assert f.modele.jours[0]['date'] == '2028-03-20' and f.periode.text().endswith('en 2028')
    QTest.keyClick(f.recherche, Qt.Key.Key_Return)
    attendre(f)
    assert f.date == date(2028, 3, 20) and f.cherchee
    QTest.keyClick(f.liste, Qt.Key.Key_Escape)
    attendre(f)
    assert f.recherche.text() == '' and f.pages.currentWidget() is f.mois and f.periode.text() == 'Mars 2028'


def test_recherche_d_une_date(ouvrir):
    """Entrée ouvre la date dans le calendrier, même avant la fin de la recherche."""
    f = ouvrir()
    f.changer_de_vue(app.SEMAINE)
    f.recherche.setText('25 décembre 2030')
    QTest.keyClick(f.recherche, Qt.Key.Key_Return)
    attendre(f)
    assert f.date == date(2030, 12, 25) and not f.cherchee and f.pages.currentWidget() is f.semaine
    assert chercher(f, '31 février') == [] and f.annonce.text() == 'Cette date n’existe pas.'


def test_recherche_sans_resultat(ouvrir):
    f = ouvrir()
    aller(f, '2027-06-01')
    assert chercher(f, 'telesfore') == ['2027-01-05'] and f.annonce.text() == 'Rien pour « telesfore » : voici « telesphore ».'
    assert chercher(f, 'xyzzy') == [] and f.annonce.text() == 'Aucun jour de ce nom cette année-là.'
    chercher(f, '')
    assert f.annonce.text() == '' and f.cherchee is None and f.periode.text() == 'Juin 2027'


def test_recherche_dans_les_textes(ouvrir):
    f = ouvrir()
    aller(f, '2027-07-01')
    assert chercher(f, 'gaudeamus omnes juillet') == []
    f.partout.click()
    attendre(f)
    assert [j['date'] for j in f.modele.jours] == ['2027-07-26'] and 'Messe : Gaudeámus omnes' in f.modele.index(0).data()
    f.changer_de_vue(app.MOIS)                                                  # changer de vue quitte la recherche
    attendre(f)
    assert not f.cherchee and f.recherche.text() == ''


def test_bornes(ouvrir):
    f = ouvrir()
    for vue in app.VUES:
        f.changer_de_vue(vue)
        aller(f, '1900-01-01')
        f._avancer(-1)
        f._sauter(-1)
        attendre(f)
        assert f.date == date(1900, 1, 1)
        aller(f, '2100-12-31')
        f._avancer(1)
        f._sauter(1)
        attendre(f)
        assert f.date == date(2100, 12, 31)
    assert chercher(f, 'noël 1900') and f.annee_cherchee == 1900
    f._sauter(-1)
    assert f.annee_cherchee == 1900


def test_seule_la_derniere_demande_s_affiche(ouvrir):
    f = ouvrir()
    for n in range(40):
        f.aller(date(2030 + n % 5, 1, 1) + timedelta(n))
    attendre(f)
    assert f.date == date(2034, 2, 9) and f.jour['date'] == '2034-02-09' and f.mois.modele.dates[0][3] == date(2034, 2, 1)
    for texte in ('joseph', 'marc', 'violet', 'noël'):
        f.recherche.setText(texte)
        f.chercher()
    attendre(f)
    assert f.modele.jours[0]['date'] == '2034-12-25'


def test_reglages_retrouves(ouvrir):
    f = ouvrir()
    choisir(f, f.rubriques, 'de 1954')
    f.panneau.changer_de_mode(False)
    f.panneau.onglets.bouton('Laudes').click()
    f._agrandir(1)
    f._choisir_le_theme('sombre')
    f._changer_de_semaine()
    f.changer_de_vue(app.ANNEE)
    f._montrer_le_panneau(False)
    f.close()
    g = ouvrir()
    assert (g.rubriques.currentText(), g.panneau.simple, g.panneau.onglet, g.taille) == ('de 1954', False, 'Laudes', f.taille)
    assert (g.theme, g.couleurs, g.lundi, g.vue, g.panneau.isHidden()) == ('sombre', textes.SOMBRE, True, app.ANNEE, True)
    g._choisir_le_theme('systeme')


def test_reglages_inconnus(ouvrir):
    """Un calendrier, un onglet ou une vue qui n'existe plus n'empêche pas l'ouverture."""
    f = ouvrir(rubriques='1700', calendrier='fr/paris', onglet='Aurore', simple=False, vue='Siècle', theme='bleu')
    assert f.rubriques.currentIndex() == f.calendrier.currentIndex() == 0 and f.panneau.onglets.courant == 'Messe'
    assert f.vue == app.MOIS and f.theme == 'systeme'


def test_erreur_annoncee(ouvrir, monkeypatch):
    f, messages = ouvrir(), []

    def refuser(_):
        raise donnees.Refus(400, 'Date illisible.')

    monkeypatch.setattr(QMessageBox, 'warning', lambda *a: messages.append(a[-1]))
    monkeypatch.setattr(donnees, 'jour', refuser)
    app.jour_entier.cache_clear()
    f._avancer(1)
    limite = time.monotonic() + 30
    while not messages and time.monotonic() < limite:
        QApplication.processEvents()
    assert 'Date illisible.' in messages[0] and '400' not in messages[0]
    monkeypatch.undo()
    f._avancer(1)
    attendre(f)


def test_pdf(ouvrir, tmp_path, monkeypatch):
    f, messages = ouvrir(), []
    aller(f, '2026-08-22')
    assert f.panneau.traits.text().startswith('Blanc  ·  2e classe')
    for vue, liste, nom in ((app.MOIS, False, 'ordo-2026-08-22.pdf'), (app.MOIS, True, 'ordo-2026-08.pdf'), (app.ANNEE, True, 'ordo-2026.pdf'),
                            (app.SEMAINE, True, 'ordo-semaine-2026-08-22.pdf')):
        f.changer_de_vue(vue)
        attendre(f)
        monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a: (str(tmp_path / a[2]), ''))
        f.enregistrer(liste)
        assert (tmp_path / nom).read_bytes().startswith(b'%PDF')
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a: (str(tmp_path / 'absent' / 'ordo.pdf'), ''))
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a: messages.append(a[-1]))
    f.enregistrer(False)
    assert 'pas pu être enregistré' in messages[0]


@pytest.mark.parametrize('rubriques', ['1960', '1939'])
def test_tous_les_textes_du_moteur_s_affichent(rubriques):
    """Mode détaillé : rien de ce que le moteur donne ne se perd dans la mise en forme."""
    def chaines(valeur) -> list[str]:
        if isinstance(valeur, dict):
            return [t for cle, v in valeur.items() if cle != 'id' for t in chaines(v)]
        return [t for v in valeur for t in chaines(v)] if isinstance(valeur, list) else [valeur] if valeur else []

    for n in range(0, 365, 4):
        jour = donnees.jour({'date': (date(2026, 1, 1) + timedelta(n)).isoformat(), 'rubrics': rubriques})
        for simple, cles in ((True, ('summary', 'mass_notes')), (False, ('office', 'masses', 'mass_notes', 'martyrology'))):
            page = unescape(' '.join(textes.onglets(jour, simple).values())).replace('\xa0', ' ').replace('<br>', '\n')
            assert not [t for cle in cles for t in chaines(jour[cle]) if t.replace('\xa0', ' ') not in page], jour['date']


def test_sans_pyside():
    """Sans PySide6 : un message qui dit quoi installer, et jamais le navigateur à la place."""
    code = ("import sys, webbrowser, main; sys.modules['PySide6'] = None; sys.argv = ['main.py']; main.avertir = print; "
            "webbrowser.open = lambda a: print('NAVIGATEUR'); main.main()")
    fin = subprocess.run([sys.executable, '-X', 'utf8', '-c', code], cwd=RACINE, capture_output=True, text=True, encoding='utf-8', timeout=60)
    assert fin.returncode == 1 and 'pip install -r requirements.txt' in fin.stdout and 'NAVIGATEUR' not in fin.stdout


def test_sans_serveur():
    """L'application ne charge ni le serveur ni les pages web."""
    code = "import sys; from views.GUI import app; print([m for m in sys.modules if m.startswith(('views.web', 'wsgiref', 'PySide6.QtWeb'))])"
    fin = subprocess.run([sys.executable, '-c', code], cwd=RACINE, capture_output=True, text=True, timeout=60)
    assert fin.stdout.strip() == '[]', fin.stderr
