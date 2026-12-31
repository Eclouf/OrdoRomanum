# -*- encoding:utf-8 -*-
"""
    Messe du jour (1960) : chaque partie de chaque messe, comparée aux messes complètes de Divinum Officium.
    Mêmes conventions que test_office.py : textes coupés à 32 caractères, comparés par leur début.
"""
import re
from datetime import date

import pytest

from controllers import Messe1960
from controllers.Messe1960 import PREFACES, anniversaire_du_pape, messes
from references import ANNEES_OFFICE, messe
from test_office import meme_debut, normaliser

PARTIES = {'graduel': 'chants', 'communicantes': 'canon'}  # nom de colonne -> code du moteur, s'ils diffèrent
PREFACES_DE_REFERENCE = {
    'Nat': 'de Nativitate', 'Epi': 'de Epiphania', 'Quad': 'de Quadragesima', 'Quad5': 'de Sancta Cruce',
    'Chrismatis': 'de Missa Chrismatis', 'Pasch': 'Paschalis', 'Asc': 'de Ascensione', 'Cord': 'de sacratissimo Cord',
    'Regis': 'de D.N. Iesu Christi', 'Spiritu': 'de Spiritu', 'Trinitate': 'de sanctissima Trinitate', 'Maria': 'de Beata Maria',
    'Joseph': 'de S. Ioseph', 'Apostolis': 'de Apostolis', 'Communis': 'Communis', 'Defunctorum': 'Defunctorum'}

# Seuls écarts admis, avec leur raison. Ne rien ajouter sans vérifier le texte des rubriques.
HORS_DES_RUBRIQUES = {'de Adventu', 'de S. Ioannis Baptistæ', 'de Sanctissimo Sacramento', 'in Dedicatione Ecclesiae'}  # RG 484-499
CREDO = 'RG 476 b et d : pas de Credo aux fêtes de 2e classe des saints, ni en 3e classe'
GRADUEL = 'De la Septuagésime à Pâques, Divinum Officium omet le graduel de cette messe et ne garde que le trait'
PEUPLE = 'La page de Divinum Officium laisse vide cette oraison, que son fichier donne'
JEUDI_SAINT = 'La page de Divinum Officium coupe la fin de la messe du soir'
ECARTS = {
    **{(jour, 'credo'): CREDO for jour in ('02-11', '08-10', '09-12')},
    ('07-16', 'preface'): 'RG 483 : une commémoraison n’apporte pas sa préface',
    ('09-24', 'preface'): 'RG 483 : une commémoraison n’apporte pas sa préface',
    ('2027-04-25', 'preface'): 'RG 483 : une commémoraison n’apporte pas sa préface',
    ('2024-01-31', 'graduel'): GRADUEL, ('2027-01-27', 'graduel'): GRADUEL,
    ('2024-02-20', 'peuple'): PEUPLE, ('2027-02-16', 'peuple'): PEUPLE, ('2038-03-16', 'peuple'): PEUPLE,
    ('10-07', 'memoires'): 'Messe des Papes pour saint Marc, comme à laudes ; la messe de Divinum Officium prend le commun des pontifes',
    ('2024-05-18', 'memoires'): 'Divinum Officium fête le couronnement de 2025 dès 2024',
    ('2026-10-18', 'memoires'): 'RG 453 : collecte pour la Propagation de la foi, avant-dernier dimanche d’octobre',
    ('2027-04-25', 'memoires'): 'RG 109 f et 111 b : les litanies majeures, privilégiées, passent avant saint Marc',
    ('2027-11-06', 'graduel'): 'Messe de la Vierge de la Trinité à l’Avent, et non celle d’après Noël',
    ('2027-11-06', 'offertoire'): 'Messe de la Vierge de la Trinité à l’Avent, et non celle d’après Noël',
    **{(jour, partie): JEUDI_SAINT for jour in ('2024-03-28', '2026-04-02', '2027-03-25', '2038-04-22')
       for partie in ('communicantes', 'communion', 'postcommunion')},
}


def partie(m: Messe1960.Messe, code: str):
    return next((p for p in m.parties if p.code == code), None)


def memes_chants(lignes, reference: str) -> bool:
    """Les versets de l'Allelúja, tous et dans l'ordre ; le graduel et le trait parmi les autres textes."""
    textes = reference.split(' / ')
    allelujas = [t[2:] for t in textes if t.startswith('A:')]
    trouves = [l.texte for l in lignes if l.psaume == 'Allelúja']
    if len(allelujas) != len(trouves) or not all(map(meme_debut, trouves, allelujas)):
        return False
    restant = iter(t.removeprefix('A:') for t in textes)
    return all(any(meme_debut(l.texte, t) for t in restant) for l in lignes)


def memes_memoires(lignes, reference: str) -> bool:
    attendues = [m.split('|')[1:] for m in reference.split(' / ')]
    trouvees = [[re.sub(r'^\w+\. ', '', t) for t in l.texte.split(' — ')] for l in lignes]
    return len(attendues) == len(trouvees) and all(
        len(t) == 3 and all(map(meme_debut, t, a)) for t, a in zip(trouvees, attendues))


def meme_partie(m: Messe1960.Messe, colonne: str, reference: str) -> bool:
    p = partie(m, PARTIES.get(colonne, colonne))
    if colonne in ('gloria', 'credo'):
        return bool(p.texte) == (reference == 'oui')
    if colonne == 'communicantes':  # « memóriam venerántes » : texte ordinaire
        return bool(p) != normaliser(reference).startswith('memoriam')
    if colonne == 'preface':
        nom = next(nom for nom, texte in PREFACES.items() if texte == p.lignes[0].note)
        return meme_debut(reference, PREFACES_DE_REFERENCE[nom]) or reference in HORS_DES_RUBRIQUES and nom in ('Communis', 'Trinitate', 'Apostolis')
    if not p or not reference:
        return not p and not reference
    if colonne in ('epitre', 'evangile'):
        return normaliser(p.lignes[0].note) == normaliser(reference)
    if colonne == 'lecons':
        return all(normaliser(l.psaume.split(';')[0]) in normaliser(reference) for l in p.lignes)
    if colonne == 'graduel':
        return memes_chants(p.lignes, reference)
    if colonne == 'memoires':
        return memes_memoires(p.lignes, reference)
    return meme_debut(p.texte, reference)


@pytest.mark.parametrize('annee', ANNEES_OFFICE)
def test_chaque_partie(ordination, annee):
    ecarts, utiles = [], set()
    for ligne in messe(annee):
        jour = date.fromisoformat(ligne['date'])
        m = messes(ordination.journee('', '', '', jour))[int(ligne['messe']) - 1]
        if m.nom in ('Action liturgique', 'Vigile pascale'):
            continue  # cérémonies à part : voir test_triduum
        for colonne in list(ligne)[2:]:
            if meme_partie(m, colonne, ligne[colonne]):
                continue
            cle = next((c for c in ((ligne['date'], colonne), (ligne['date'][5:], colonne)) if c in ECARTS), None)
            utiles.add(cle)
            if not cle:
                ecarts.append((ligne['date'], ligne['messe'], colonne, ligne[colonne], partie(m, PARTIES.get(colonne, colonne))))
    assert not ecarts, f'{len(ecarts)} écarts, dont {ecarts[:5]}'
    inutiles = {c for c in ECARTS if c[0].startswith(str(annee))} - utiles
    assert not inutiles, f'écarts devenus inutiles : {inutiles}'


def lire(ordination, jour: str, n: int = 0) -> dict:
    """code -> texte ou note de la première ligne"""
    m = messes(ordination.journee('', '', '', date.fromisoformat(jour)))[n]
    return {p.code: p.texte or p.lignes[0].note for p in m.parties}


def test_plusieurs_messes(ordination):
    def noms(jour):
        return [m.nom for m in messes(ordination.journee('', '', '', date.fromisoformat(jour)))]

    assert noms('2026-12-25') == ['À minuit', 'À l’aurore', 'Du jour']
    assert noms('2026-11-02') == ['Première messe', 'Deuxième messe', 'Troisième messe']
    assert noms('2026-04-02') == ['Messe chrismale', 'Messe du soir, In Cena Domini']
    assert noms('2026-05-12') == ['Messe', 'Messe des Rogations']  # RG 346
    assert noms('2026-01-14') == ['Messe']


def test_triduum(ordination):
    assert 'introit' not in lire(ordination, '2026-04-03')
    vigile = lire(ordination, '2026-04-04')
    assert vigile['gloria'] and vigile['credo'] == 'Ne se dit pas' and 'offertoire' not in vigile  # RG 476 a


@pytest.mark.parametrize('jour, attendue', [
    ('2026-01-19', 'commune'),                # RG 494 b : la férie qui reprend la messe du dimanche
    ('2026-01-18', 'de la Sainte Trinité'), ('2026-11-29', 'de la Sainte Trinité'),
    ('2026-02-12', 'commune'),                # les Servites de Marie ne sont pas une fête de la Vierge
    ('2026-02-02', 'de Noël'),                # RG 484 a
    ('2026-05-05', 'de Pâques'), ('2026-09-03', 'des Apôtres'),  # saints Pie V et Pie X
    ('2026-12-27', 'de Noël'), ('2026-10-25', 'du Christ Roi'),
])
def test_preface(ordination, jour, attendue):
    assert lire(ordination, jour)['preface'] == attendue


def test_propagation_de_la_foi(ordination):
    m = messes(ordination.journee('', '', '', date(2026, 10, 18)))[0]
    assert partie(m, 'memoires').lignes[0].note == 'Pour la propagation de la foi'


def test_anniversaire_du_pape():
    """RG 449 et 450 : 18 mai, remis au lendemain à la Pentecôte, à l'Ascension ou à la Trinité."""
    assert anniversaire_du_pape(2024) is None and anniversaire_du_pape(2026) == date(2026, 5, 18)
    pentecote = next(a for a in range(2026, 2100) if (date(a, 5, 18) - Messe1960.paques(a)).days == 49)
    assert anniversaire_du_pape(pentecote) == date(pentecote, 5, 19)


def test_presentation(ordination):
    """Aucune ligne vide, aucun reste technique ; un Allelúja pour chaque messe qui en a un."""
    for jour in ('2026-07-01', '2026-11-22', '2026-12-19', '2026-05-23'):
        for m in Messe1960.presenter(messes(ordination.journee('', '', '', date.fromisoformat(jour)))):
            lignes = [l for p in m['parts'] for l in p['lines']]
            assert all(any(l.values()) for l in lignes)
            assert not [l for l in lignes if re.search(r'None|[{$@_]', str(list(l.values())))]
    precieux_sang = messes(ordination.journee('', '', '', date(2026, 7, 1)))[0]
    assert [l.psaume for l in partie(precieux_sang, 'chants').lignes] == ['Graduel', 'Allelúja']
    vigile = messes(ordination.journee('', '', '', date(2026, 5, 23)))[0]
    assert [l.psaume for l in partie(vigile, 'chants').lignes] == ['Allelúja', 'Trait']
