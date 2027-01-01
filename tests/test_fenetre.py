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
    """Jusqu'à ce que le jour demandé soit affiché."""
    limite = time.monotonic() + 30
    while True:
        QApplication.processEvents()
        if fenetre.cle and fenetre.jour and fenetre.jour['date'] == fenetre.date.isoformat() \
                and fenetre.cle[:2] == (fenetre.date.year, fenetre.rubriques.currentData()) and not fenetre.calcul.fil.activeThreadCount():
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


def noms(fenetre) -> list[str]:
    return [fenetre.onglets.tabText(n) for n in range(fenetre.onglets.count())]


HEURES = ['Messe', 'Matines', 'Laudes', 'Prime', 'Tierce', 'Sexte', 'None', 'Vêpres', 'Complies', 'Martyrologe']


def test_ouverture(ouvrir):
    f = ouvrir()
    assert f.date == date.today() and f.quand.text().lower() == textes.date_longue(date.today())
    assert [f.rubriques.itemText(n) for n in range(f.rubriques.count())] == ['de 1960', 'de 1955', 'de 1954', 'de 1939']
    assert f.calendrier.count() == 4 and noms(f) == ['Messe et office', 'Martyrologe']
    assert f.liste.currentIndex().row() == date.today().day - 1


def test_modes_et_heures(ouvrir):
    f = ouvrir()
    choisir(f, f.rubriques, 'de 1939')
    aller(f, '2026-08-22')
    assert f.titre.text() == 'Octave de l’Assomption' and f.traits.text() == 'Blanc  ·  Double majeur'
    assert f.memoires.text().startswith('Mémoires : Vigile de saint Barthélemy, Apôtre (à laudes seulement) ; Saints')
    assert 'Gaudeamus omnes in Domino' in f.texte.toPlainText()
    f.modes.button(0).click()
    assert noms(f) == HEURES and f.actions_de_mode[False].isChecked()
    f.onglets.setCurrentIndex(HEURES.index('Vêpres'))
    assert 'Premières vêpres : 13e dimanche après la Pentecôte' in f.texte.toPlainText().replace('\xa0', ' ')
    f._avancer(1)                                                               # l'heure choisie reste d'un jour à l'autre
    attendre(f)
    assert f.date == date(2026, 8, 23) and f.onglets.tabText(f.onglets.currentIndex()) == 'Vêpres'


def test_calendrier_propre(ouvrir):
    f = ouvrir()
    choisir(f, f.calendrier, 'France – Strasbourg')
    aller(f, '2026-12-14')
    assert f.titre.text().startswith('Sainte Odile') and 'fête transférée du dimanche 13 décembre 2026' in f.traits.text()
    assert f.titre_liste.text() == 'Décembre 2026 (France – Strasbourg)'
    choisir(f, f.rubriques, 'de 1955')                                          # les calendriers propres sont ceux de 1960
    assert f.calendrier.currentIndex() == 0 and not f.calendrier.isEnabled()


def test_liste(ouvrir):
    f = ouvrir()
    aller(f, '2024-02-10')
    assert f.modele.rowCount() == 29
    QTest.keyClick(f.liste, Qt.Key.Key_Down)
    attendre(f)
    assert f.date == date(2024, 2, 11)
    f.recherche.setText('odile')
    assert f.modele.rowCount() == 0
    f.recherche.setText('télesphore')                                           # avec ou sans accent, mémoires comprises
    sans = f.modele.jours
    f.recherche.setText('Telesphore')
    assert len(sans) == 1 and f.modele.jours == sans and f.titre_liste.text() == '1 jour en 2024'
    f.mois.setCurrentIndex(app.TOUTE_L_ANNEE)
    f.mois.activated.emit(app.TOUTE_L_ANNEE)
    assert f.recherche.text() == '' and f.modele.rowCount() == 366
    f._sauter(1)
    attendre(f)
    assert f.date.year == 2025 and f.modele.rowCount() == 365


def test_bornes(ouvrir):
    f = ouvrir()
    aller(f, '1900-01-01')
    f._avancer(-1)
    f._sauter(-1)
    assert f.date == date(1900, 1, 1)
    aller(f, '2100-12-31')
    f._avancer(1)
    f._sauter(1)
    assert f.date == date(2100, 12, 31)


def test_seule_la_derniere_demande_s_affiche(ouvrir):
    f = ouvrir()
    for n in range(40):
        f.aller(date(2030 + n % 5, 1, 1) + timedelta(n))
    attendre(f)
    assert f.date == date(2034, 2, 9) and f.jour['date'] == '2034-02-09' and f.modele.jours[0]['date'] == '2034-02-01'


def test_reglages_retrouves(ouvrir):
    f = ouvrir()
    choisir(f, f.rubriques, 'de 1954')
    f.changer_de_mode(False)
    f.onglets.setCurrentIndex(HEURES.index('Laudes'))
    f._agrandir(1)
    f.close()
    g = ouvrir()
    assert (g.rubriques.currentText(), g.simple, g.onglet, g.taille) == ('de 1954', False, 'Laudes', f.taille)


def test_reglages_inconnus(ouvrir):
    """Un calendrier ou un onglet qui n'existe plus n'empêche pas l'ouverture."""
    f = ouvrir(rubriques='1700', calendrier='fr/paris', onglet='Aurore', simple=False)
    assert f.rubriques.currentIndex() == f.calendrier.currentIndex() == f.onglets.currentIndex() == 0


def test_erreur_annoncee(ouvrir, monkeypatch):
    f, messages = ouvrir(), []

    def refuser(_):
        raise donnees.Refus(400, 'Date illisible.')

    monkeypatch.setattr(QMessageBox, 'warning', lambda *a: messages.append(a[-1]))
    monkeypatch.setattr(donnees, 'jour', refuser)
    f._avancer(1)
    while not messages:
        QApplication.processEvents()
    assert 'Date illisible.' in messages[0] and '400' not in messages[0]
    monkeypatch.undo()
    f._avancer(1)
    attendre(f)


def test_pdf(ouvrir, tmp_path, monkeypatch):
    f, messages = ouvrir(), []
    aller(f, '2026-08-22')
    assert f.traits.text().startswith('Blanc  ·  2e classe')
    for liste, nom in ((False, 'ordo-2026-08-22.pdf'), (True, 'ordo-2026-08.pdf')):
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
