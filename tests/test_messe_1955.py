# -*- encoding:utf-8 -*-
"""
    Messe du jour (1955), comparée aux messes de Divinum Officium, version « Reduced - 1955 ».

    `raison` range chaque écart sous le texte qui tranche ; un écart sans raison fait échouer le test.
    Sigles : voir controllers/Rubriques1955.py et tests/README.md.
"""
import re
from datetime import date, timedelta

import pytest

from controllers import Messe1955
from controllers import Rubriques1955 as R
from controllers.Messe1960 import presenter
from controllers.Office1960 import litanies_majeures, semaine
from references import ANNEES_1955, messe_1955
from test_messe import GRADUEL, JEUDI_SAINT, PARTIES, PEUPLE, meme_partie, partie
from test_office_1955 import MEMOIRES_SEULES
from test_rubriques_1955 import ECARTS as CALENDRIER

# Messes de saints papes au temps du carême, de Pâques ou de l'Ascension
PAPES = {'03-12', '04-11', '04-22', '04-26', '05-05', '05-19', '05-25'}
LACUNES = {('2024-01-31', 'graduel'): GRADUEL, ('2038-04-14', 'graduel'): 'Divinum Officium donne un trait au temps pascal',
           ('2024-02-20', 'peuple'): PEUPLE, ('2038-03-16', 'peuple'): PEUPLE,
           **{(jour, p): JEUDI_SAINT for jour in ('2024-03-28', '2026-04-02', '2038-04-22')
              for p in ('communicantes', 'communion', 'postcommunion')}}


# MR, 6 mai : « Munéribus nostris » ; Divinum Officium renvoie au commun d'un martyr
SAINT_JEAN = ('05-06', 'secrete')


def raison(j: R.Journee, colonne: str, reference: str) -> str | None:
    c, jour, fixe = j.office, j.jour.isoformat(), f'{j.jour:%m-%d}'
    for cause, jours in CALENDRIER.items():
        if jour in jours.split() and (cause not in MEMOIRES_SEULES or colonne == 'memoires'):
            return f'calendrier : {cause}'
    if (jour, colonne) in LACUNES:
        return LACUNES[jour, colonne]
    if (fixe, colonne) == SAINT_JEAN:
        return 'MR, 6 mai : secrète propre'
    if '01-07' <= fixe <= '01-12' and c.nature in (R.FERIE, R.SAMEDI) and colonne != 'memoires':
        return 'CN II, 15 : la messe de l’Épiphanie, sans Credo'
    if colonne == 'credo':
        if reference == 'oui' and c.nature == R.FETE and c.rite != R.PREMIERE and c.ident not in Messe1955.NATALICES:
            return 'CN V, 7 : ni aux Chaires, ni aux anges, ni aux saints sans être Docteurs'
        if reference == 'non' and c.rite == R.PREMIERE:
            return 'CN V, 7 : à toute fête de 1re classe'
    if colonne == 'preface':
        if fixe in PAPES:
            return 'MR, préface des Apôtres : aux messes des saints Papes, en tout temps'
        if c.ident == '06-24':
            return 'MR : pas de préface de saint Jean-Baptiste'
        if c.nature == R.FERIE and semaine(j.jour) == 'Pent02':
            return 'CN II, 18 : l’octave de la Fête-Dieu n’existe plus'
    if colonne == 'memoires':
        return _raison_des_memoires(j, reference)
    return None


def _raison_des_memoires(j: R.Journee, reference: str) -> str | None:
    if reference.startswith('Pro Papa'):
        return 'MR, messes diverses : ni l’élection ni le couronnement du Pape n’ajoutent d’oraison à la messe du jour'
    if j.jour == litanies_majeures(j.jour.year, avant_1960=True) or re.fullmatch('Pasc5', semaine(j.jour)) and j.jour.weekday() in (0, 1, 2):
        return 'MR, AV V : mémoire des Rogations'
    attendues = [m.split('|') for m in reference.split(' / ')]
    if any(not all(m) for m in attendues):
        return 'La page de Divinum Officium laisse vides la secrète et la postcommunion'
    if len(attendues) == 1 and len(j.commemoraisons) == 2 and ('Dominica' in attendues[0][0] or 'Feria' in attendues[0][0]):
        return 'CN III, 4 b : une mémoire outre celle du dimanche ; le calendrier de Divinum Officium l’a, non sa messe'
    if j.office.ident == '08-01':
        return 'MR, 1er août : mémoire de saint Paul'
    return None


@pytest.mark.parametrize('annee', ANNEES_1955)
def test_chaque_partie(ordo_1955, annee):
    sans_raison = []
    for ligne in messe_1955(annee):
        j = ordo_1955.journee('', '', '', date.fromisoformat(ligne['date']))
        m = Messe1955.messes(j)[int(ligne['messe']) - 1]
        if m.nom in ('Action liturgique', 'Vigile pascale'):
            continue
        for colonne in list(ligne)[2:]:
            if not meme_partie(m, colonne, ligne[colonne]) and not raison(j, colonne, ligne[colonne]):
                sans_raison.append((ligne['date'], colonne, ligne[colonne], partie(m, PARTIES.get(colonne, colonne))))
    assert sans_raison == []


# --- Cas choisis ------------------------------------------------------------------------------

def messes(ordo, jour: str):
    return Messe1955.messes(ordo.journee('', '', '', date.fromisoformat(jour)))


def lire(ordo, jour: str, n: int = 0) -> dict:
    """code -> texte ou note de la première ligne"""
    return {p.code: p.texte or p.lignes[0].note for p in messes(ordo, jour)[n].parties}


@pytest.mark.parametrize('jour, dit', [
    ('2026-01-14', True), ('2026-04-25', True), ('2026-06-24', True),      # Docteur, Évangéliste, 1re classe
    ('2026-07-02', True), ('2026-08-06', True), ('2026-04-08', True),      # Vierge, Seigneur, octave de Pâques
    ('2026-02-22', True), ('2026-08-10', False), ('2026-07-22', False),    # dimanche ; saint Laurent, sainte Marie-Madeleine
    ('2024-01-18', False), ('2026-10-02', False), ('2026-05-15', False),   # Chaire, anges, après l'Ascension
])
def test_credo(ordo_1955, jour, dit):
    assert (lire(ordo_1955, jour)['credo'] != 'Ne se dit pas') == dit


@pytest.mark.parametrize('jour, attendue', [
    ('2026-06-05', 'commune'), ('2026-06-08', 'commune'), ('2026-06-07', 'de la Sainte Trinité'),    # CN II, 18
    ('2026-06-04', 'de Noël'), ('2026-08-06', 'de Noël'),                  # Fête-Dieu, Transfiguration
    ('2026-06-24', 'commune'), ('2026-11-09', 'commune'),                  # ni saint Jean-Baptiste, ni la Dédicace
    ('2026-03-12', 'des Apôtres'), ('2026-05-05', 'des Apôtres'),          # papes, en carême et au temps pascal
    ('2026-03-07', 'du Carême'), ('2026-08-03', 'commune'), ('2026-12-27', 'de Noël'),
])
def test_preface(ordo_1955, jour, attendue):
    assert lire(ordo_1955, jour)['preface'] == attendue


def test_messe_des_papes(ordo_1955):
    """MR, 12 mars : saint Grégoire, Docteur, a la messe des Papes."""
    assert lire(ordo_1955, '2026-03-12')['introit'].startswith('Si díligis me')


@pytest.mark.parametrize('jour, code, extrait', [
    ('2026-05-06', 'secrete', 'Munéribus nostris'),         # MR, 6 mai
    ('2024-08-18', 'memoires', 'quæ in ejus tibi'),         # MR, 18 août : saint Agapit n'est pas une vierge
])
def test_secretes_du_missel(ordo_1955, jour, code, extrait):
    assert extrait in lire(ordo_1955, jour)[code]


def test_apres_l_epiphanie(ordo_1955):
    """CN II, 15 : la messe de l'Épiphanie jusqu'au 12, même après le premier dimanche."""
    fete, ferie = lire(ordo_1955, '2026-01-06'), lire(ordo_1955, '2026-01-12')
    assert all(fete[p] == ferie[p] for p in ('introit', 'oraison', 'evangile', 'preface', 'communion'))


@pytest.mark.parametrize('jour, noms', [
    ('2026-05-12', ['Messe', 'Messe des Rogations']),
    ('2026-02-27', ['Messe', 'Au choix : Vendredi des Quatre-Temps de Carême']),    # CN II, 22
    ('2026-07-27', ['Messe', 'Au choix : Saint Pantaléon, Martyr']),                # CN V, 5
    ('2026-07-17', ['Messe']), ('2026-12-25', ['À minuit', 'À l’aurore', 'Du jour']),
])
def test_plusieurs_messes(ordo_1955, jour, noms):
    assert [m.nom for m in messes(ordo_1955, jour)] == noms


def test_rogations(ordo_1955):
    """CN III, 2 e : jamais omises aux litanies majeures ; MR : la messe de la férie est celle des Rogations."""
    assert lire(ordo_1955, '2026-04-25')['memoires'].startswith('Coll. Præsta, quǽsumus, omnípotens Deus: ut, qui in afflictióne')
    ferie = next(d for a in range(2000, 2040) for n in range(60) for d in [date(a, 4, 27) + timedelta(n)]
                 if semaine(d) == 'Pasc5' and d.weekday() < 2 and ordo_1955.journee('', '', '', d).office.nature == R.FERIE)
    assert lire(ordo_1955, ferie.isoformat())['introit'].startswith('Exaudívit') and len(messes(ordo_1955, ferie.isoformat())) == 1


def test_sainte_anastasie(ordo_1955):
    assert partie(messes(ordo_1955, '2026-12-25')[1], 'memoires').lignes[0].note == 'Sainte Anastasie, Martyre'


def test_fins_de_messe(ordo_1955):
    def notes(jour: str, n: int = 0) -> str:
        p = partie(messes(ordo_1955, jour)[n], 'notes')
        return ' '.join(l.note for l in p.lignes) if p else ''

    assert 'Matt 2:1-12' in notes('2026-12-25', 2) and 'évangile' not in notes('2026-12-25', 0)    # CN V, 9
    assert 'Benedicámus' in notes('2026-07-27') and 'Benedicámus' not in notes('2026-07-27', 1)    # MR XIII


def test_rien_ne_manque(ordo_1955):
    """Chaque messe de 2025 est entière, sans texte vide, marque technique, nom à remplacer ni renvoi au code de 1960."""
    for n in range(365):
        jour = (date(2025, 1, 1) + timedelta(n)).isoformat()
        for m in presenter(messes(ordo_1955, jour)):
            if m['name'] not in ('Action liturgique', 'Vigile pascale'):
                assert {'Introït', 'Collecte', 'Évangile', 'Offertoire', 'Secrète', 'Préface', 'Communion', 'Postcommunion'} \
                       <= {p['name'] for p in m['parts']}, (jour, m['name'])
            for ligne in (l for p in m['parts'] for l in p['lines']):
                assert any(ligne.values()), (jour, m['name'])
                assert not re.search(r'None|[{$@_]|\bN\.|\(RG', str(list(ligne.values()))), (jour, ligne)
