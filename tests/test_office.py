# -*- encoding:utf-8 -*-
"""
    Office heure par heure (1960) : chaque partie de chaque heure, comparée aux offices complets de Divinum Officium.

    Les références gardent les 32 premiers caractères de chaque texte. La comparaison ignore les accents, i/j, æ/e
    et la ponctuation, et porte sur le début des textes, les numéros des psaumes et les références bibliques.
"""
import re
import unicodedata
from datetime import date, timedelta
from functools import lru_cache

import pytest

from controllers import Office1960
from controllers.Office1960 import HEURES, Partie, commun_d_apres
from references import ANNEES_OFFICE, office, semaines

PARTIES = ('invitatoire', 'hymne', 'psaumes', 'versets', 'lecons', 'repons', 'capitule', 'repons_bref', 'verset',
           'cantique', 'oraison', 'memoires', 'preces', 'lecon_breve', 'finale')

# Seuls écarts admis, avec leur raison. Ne rien ajouter sans vérifier le texte des rubriques.
VERSET_DE_PRIME = 'RG 244 : le verset propre d’une fête commémorée ne se dit jamais'
LITANIES = 'Divinum Officium mêle les litanies majeures à l’office ; le projet en fait une partie à elles'
REPONS = 'RG 176 b et 233 b : en trois leçons, le 2e répons est celui qui suit la 3e'
ECARTS = {('02-11', 'prime', 'repons_bref'): VERSET_DE_PRIME, ('07-16', 'prime', 'repons_bref'): VERSET_DE_PRIME,
          ('09-24', 'prime', 'repons_bref'): VERSET_DE_PRIME,
          ('04-25', 'laudes', 'psaumes'): LITANIES, ('04-25', 'complies', 'finale'): LITANIES,
          ('12-29', 'matines', 'repons'): REPONS,
          # Pâques le 25 avril : litanies transférées au 27
          ('2038-04-27', 'laudes', 'psaumes'): LITANIES, ('2038-04-27', 'complies', 'finale'): LITANIES,
          # RG 105 : mémoire du lendemain, que la page calendrier de Divinum Officium annonce aussi
          ('2038-06-24', 'vepres', 'memoires'): 'RG 105',
          # RG 105 : à classe égale, vêpres du jour (Précieux Sang) et non du lendemain (Sacré-Cœur)
          **{('2038-07-01', 'vepres', p): 'RG 105'
             for p in ('hymne', 'psaumes', 'capitule', 'verset', 'cantique', 'oraison')}}


# --- Comparaison ------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def normaliser(texte: str) -> str:
    texte = unicodedata.normalize('NFD', texte.lower().replace('œ', 'oe').replace('æ', 'ae').replace('ǽ', 'ae'))
    texte = ''.join(c for c in texte if not unicodedata.combining(c))
    texte = re.sub('[^a-z0-9]', '', texte.replace('j', 'i').replace('ae', 'e').replace('oe', 'e'))
    return texte.replace('genetri', 'genitri').replace('quotidi', 'cotidi')  # deux graphies chacun


def meme_debut(a: str, b: str) -> bool:
    a, b = normaliser(a), normaliser(b)
    n = min(len(a), len(b), 24)
    return bool(a) == bool(b) and a[:n] == b[:n]


def meme_partie(partie: Partie | None, reference: str) -> bool:
    if not partie or not reference:
        return not partie and not reference
    lignes, attendues = partie.lignes, reference.split(' / ')
    if partie.code == 'preces':
        return True
    if partie.code == 'capitule':
        ref, texte = reference.split('|')
        return normaliser(lignes[0].note) == normaliser(ref) and meme_debut(partie.texte, texte)
    if partie.code == 'lecon_breve':
        return normaliser(lignes[0].note) == normaliser(reference)
    if partie.code == 'repons_bref':
        return meme_debut(lignes[0].note[3:] or partie.texte, reference)  # à prime, la référence a le verset
    if len(lignes) != len(attendues):
        return False
    if partie.code == 'psaumes':
        paires = [(ligne, *a.split('|')) for ligne, a in zip(lignes, attendues)]
        return all(meme_debut(l.texte, antienne) and (
            normaliser(l.psaume) == normaliser(psaume)
            or 'Canticum' in psaume and normaliser(l.psaume).startswith(normaliser(psaume)))
            for l, antienne, psaume in paires)
    if partie.code == 'lecons':
        return all(normaliser(l.texte)[:20] in normaliser(a) and all(
            normaliser(ref) in normaliser(a) for ref in re.findall(r'(?:\d )?\w+\.? \d+:[^;]+', l.note))
            for l, a in zip(lignes, attendues))
    if partie.code == 'memoires':
        return all(all(meme_debut(re.sub(r'^(?:Ant\.|℣\.|Or\.) ', '', m), r) for m, r in zip(
            l.texte.split(' — '), filter(None, a.split('|')[1:]), strict=True)) for l, a in zip(lignes, attendues))
    return all(meme_debut(l.texte, a) for l, a in zip(lignes, attendues))


def heures(ordination, jour: date, *lieu: str) -> dict[str, dict[str, Partie]]:
    lieu = lieu or ('FR', '', '')
    parties = Office1960.heures(ordination.journee(*lieu, jour), ordination.journee(*lieu, jour + timedelta(1)))
    return {heure: {p.code: p for p in ps} for heure, ps in parties.items()}


@pytest.mark.parametrize('annee', ANNEES_OFFICE)
def test_annee_entiere(ordination, annee):
    ecarts, vus = [], set()
    for ligne in office(annee):
        jour, heure = ligne['date'], ligne['heure']
        if jour not in vus:
            vus.add(jour)
            moteur = heures(ordination, date.fromisoformat(jour))
        ecarts += [(jour, heure, p) for p in PARTIES if not meme_partie(moteur[heure].get(p), ligne[p])]
    assert len(vus) in (365, 366)
    assert [e for e in ecarts if (e[0][5:], *e[1:]) not in ECARTS and e not in ECARTS] == []


def test_la_comparaison_voit_les_fautes(ordination):
    """Un psaume, une antienne ou une leçon de trop ou d'un autre jour ne passe pas."""
    autre = heures(ordination, date(2026, 12, 23))
    lignes = {l['heure']: l for l in office(2026) if l['date'] == '2026-12-30'}
    assert not meme_partie(autre['matines']['psaumes'], lignes['matines']['psaumes'])
    assert not meme_partie(autre['matines']['lecons'], lignes['matines']['lecons'])
    assert not meme_partie(autre['laudes']['oraison'], lignes['laudes']['oraison'])
    assert not meme_partie(None, lignes['laudes']['hymne'])


def test_semaines():
    """Code de la semaine de 2000 à 2050. Après la Pentecôte, la référence nomme autrement les dimanches repris de l'Épiphanie."""
    for jour, code, _ in semaines():
        attendu = re.sub(r'^PentEpi', 'Epi', code)
        assert Office1960.semaine(date.fromisoformat(jour)) == attendu, jour


# --- Cas choisis ------------------------------------------------------------------------------

def psaumes(partie: Partie) -> list[str]:
    return [l.psaume for l in partie.lignes]


def test_octave_de_noel(ordination):
    """RG 175 : matines de Noël en un nocturne, leçons propres, laudes et vêpres de Noël, petites heures de la férie."""
    h = heures(ordination, date(2026, 12, 30))
    assert psaumes(h['matines']['psaumes']) == ['2', '18', '44', '47', '71', '84', '88(2-37)', '95', '97']
    assert h['matines']['psaumes'].origine == 'de Noël'
    assert [l.note for l in h['matines']['lecons'].lignes] == ['Rom 2:1-4', 'Rom 2:5-8', 'Rom 2:9-13']
    assert h['laudes']['psaumes'].lignes[0].texte == 'Quem vidístis' and h['laudes']['psaumes'].origine == 'de Noël'
    for heure, antienne, psaume in (('prime', 'Misericórdia tua', '25'), ('tierce', 'Deus ádjuvat me', '53'),
                                    ('sexte', 'In Deo sperávi', '55'), ('none', 'Deus meus', '58(2-11)')):
        partie = h[heure]['psaumes']
        assert (partie.origine, partie.texte, partie.lignes[0].psaume) == ('du mercredi', antienne, psaume)
    assert h['vepres']['cantique'].texte == 'Hódie Christus natus'
    assert psaumes(h['vepres']['psaumes']) == ['109', '110', '111', '129', '131']


def test_triduum(ordination):
    vendredi, samedi = (heures(ordination, date(2026, 4, j)) for j in (3, 4))
    assert 'hymne' not in vendredi['laudes'] and 'capitule' not in vendredi['laudes']
    assert vendredi['laudes']['christus'].texte.endswith('mortem autem crucis')
    assert vendredi['complies']['oraison'].texte.startswith('Vísita')
    assert 'christus' in samedi['none'] and 'christus' not in samedi['vepres']


def test_lecons_reunies(ordination):
    """RG 220 et 221 : la 2e et la 3e leçon n'en font qu'une."""
    lecons = heures(ordination, date(2026, 1, 14))['matines']['lecons'].lignes
    assert [l.note for l in lecons] == ['1 Cor 6:1-6', '1 Cor 6:7-11 ; 1 Cor 6:12-18', '']


# --- Fêtes propres ----------------------------------------------------------------------------

@pytest.mark.parametrize('texte, code', [
    ('Saint Adelphe de Metz, Évêque et Confesseur', 'C4'), ('Saint Morand, Confesseur', 'C5'),
    ('Saint Pierre Canisius, Confesseur et Docteur de l’Église', 'C5a'), ('Saint Léon IX, Pape', 'C4b'),
    ('Sainte Attale, Vierge', 'C6a'), ('Sainte Hune, Veuve', 'C7a'), ('Saint Dagobert, Roi et Martyr', 'C2a'),
    ('Saints Prict, Évêque, Amarin, Abbé et Élide, Acolyte, Martyrs', 'C3a'), ('Notre Dame de Montenero', 'C11'),
    ('commun des confesseurs non pontifes', 'C5'), ('7', 'C4'), ('Propre', None), ('', None),
])
def test_commun_d_une_fiche(texte, code):
    assert commun_d_apres(texte) == code


def test_fete_propre_sans_ses_textes(ordination):
    """Fête de 1re classe transférée : tout du commun, et l'utilisateur en est averti."""
    jour = ordination.heures('it', 'florence', '', date(2027, 4, 6))
    assert len(jour['notices']) == 2 and 'Dédicace' in jour['notices'][0] and 'Allelúja' in jour['notices'][1]
    h = heures(ordination, date(2027, 4, 6), 'it', 'florence', '')
    assert len(h['matines']['lecons'].lignes) == 9 and all(l.texte for l in h['matines']['lecons'].lignes)
    assert h['laudes']['psaumes'].origine == "du commun de la dédicace d'une église"


def test_meme_saint_au_calendrier_universel(ordination):
    """Saint Antonin a son office dans le calendrier universel : Florence ne prend pas le commun nu."""
    jour = ordination.heures('it', 'florence', '', date(2026, 5, 10))
    assert not any('propre de' in n for n in jour['notices'])


# --- Mise en forme ----------------------------------------------------------------------------

@pytest.mark.parametrize('lieu', [('FR', ''), ('fr', 'strasbourg'), ('it', 'florence')])
def test_rien_ne_manque(ordination, lieu):
    """Chaque heure de l'année a ses psaumes et son oraison, sans texte vide ni marque technique."""
    for n in range(365):
        jour = date(2027, 1, 1) + timedelta(n)
        presente = ordination.heures(*lieu, '', jour)
        assert [h['name'] for h in presente['hours']] == list(HEURES.values())
        for h in presente['hours']:
            assert {'Psaumes', 'Oraison'} <= {p['name'] for p in h['parts']}, (jour, h['id'])
            for ligne in (l for p in h['parts'] for l in p['lines']):
                assert ligne['text'] or ligne.get('psalm') or ligne.get('note') == 'Comme à laudes', (jour, h['id'])
                assert not re.search(r'[{}<>_@$&*]|None', ' '.join(ligne.values())), (jour, ligne)


def test_forme_des_heures(ordination):
    def formes(jour):
        return {h['id']: h['form'] for h in ordination.heures('FR', '', '', jour)['hours'] if h['form']}
    assert formes(date(2026, 12, 30)) == {'matines': '1 nocturne, 9 psaumes, 3 leçons'}
    assert formes(date(2026, 12, 25))['matines'] == '3 nocturnes, 9 psaumes, 9 leçons'
    assert formes(date(2026, 3, 4))['laudes'] == 'Laudes II'
    assert formes(date(2026, 12, 31))['vepres'].startswith('Premières vêpres : ')
    assert formes(date(2026, 4, 2))['vepres'] == 'omises par ceux qui assistent à la messe du soir'
