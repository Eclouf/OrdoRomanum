# -*- encoding:utf-8 -*-
"""
    Office heure par heure (1954), comparé aux offices complets de Divinum Officium, version « Divino Afflatu - 1954 ».

    `raison` range chaque écart sous le texte qui tranche ; un écart sans raison fait échouer le test.
    Sigles : voir controllers/Rubriques1954.py et tests/README.md.
"""
import re
from datetime import date, timedelta
from functools import lru_cache

import pytest

from controllers import Rubriques1954 as R
from controllers.Office1960 import PETITES, Partie, litanies_majeures
from references import ANNEES_1954, office_1954
from test_office import PARTIES, meme_partie
from test_office_1955 import _meme, repons_double
from test_rubriques_1954 import ECARTS as CALENDRIER, ECARTS_DES_MEMOIRES

AUTRE_OFFICE = {'noblesse', 'Christ Roi et Toussaint'}      # les autres causes ne changent que les mémoires
# Écriture occurrente que Divinum Officium prend ailleurs que le bréviaire (tables « Stransfer ») : semaine des Quatre-Temps
# de septembre, Esther, fin d'octobre ; débuts de livres ajoutés. Cela, le projet ne le suit pas
REPORTS = set('2024-09-19 2024-09-20 2024-09-26 2024-09-27 2024-09-28 2024-10-29 2026-01-31 2026-09-16 2026-09-19 2026-10-29 '
              '2024-10-30 2026-10-30 2038-10-29'.split())


OCTAVES_DU_SEIGNEUR = ('Pasc6', 'Pent02', 'Pent03')
DEUX_CLASSES = {
    '2038-09-10': 'MR III, 1 ; AV III, 4 : rien de l’octave simple avant le jour octave',
    '2038-06-02': 'OCC : la vigile de l’Ascension avant le simple',
    '2038-09-11': 'MR III, 1 ; AV III, 4 : rien de l’octave simple avant le jour octave',
}


VERSETS = 'RB IX, 8 : antiennes et versets changés quand l’office ou une autre mémoire les a déjà dits'
DU_DIMANCHE = 'Propre du temps : antienne du dimanche aux premières vêpres'
MEMOIRES = {**{f'{a}-{j}': VERSETS for a in ANNEES_1954 for j in ('06-12', '11-04', '11-07', '11-08')}, '2026-06-13': VERSETS,
            '2024-06-08': DU_DIMANCHE, '2024-12-28': DU_DIMANCHE,
            '2038-02-23': 'MR, 23 février : vigile du commun des Apôtres'}
PROPRES_A_CE_JOUR = {
    '2024-05-01': ({'lecons'}, 'Leçons propres de la fête'),
    '2024-12-09': ({'repons'}, 'AV I, 4 : dans l’octave, ses répons'),
    '2026-11-20': ({'repons'}, 'Divinum Officium répète un répons'), '2038-11-19': ({'repons'}, 'Divinum Officium répète un répons'),
    '2038-02-12': ({'lecons'}, 'RB XXVI, 6 : début d’un livre, reporté au jour libre'),
    '2038-05-07': ({'lecons'}, 'RB XXVI, 6 : début d’un livre, reporté au jour libre'),
    '2038-06-12': ({'lecons'}, 'RB XXVI, 7 : épîtres catholiques, débuts empêchés'),
}


def memes(partie: Partie | None, reference: str) -> bool:
    if partie and partie.code == 'preces':
        return reference == ('oui' if 'eri' in partie.texte else 'dominicales')
    if partie and partie.code == 'suffrage':
        return bool(reference) and meme_partie(Partie('memoires', partie.lignes), f'x|{reference}')
    return _meme(partie, reference)


class Jour:
    """La journée du moteur, et de quoi juger ses écarts."""

    def __init__(self, ordo, jour: date) -> None:
        self.jour, self.fixe, self.journee = jour, f'{jour:%m-%d}', ordo.journee('', '', '', jour)
        self.office, self.soir, heures = ordo._preparer('', '', '', jour)
        self.octaves = {o.octave for o in ordo._octaves(jour)}
        self.vepres = ordo.vepres(jour)
        self.heures = {h: {p.code: p for p in ps if p} for h, ps in heures.items()}

    def raison(self, heure: str, partie: str, reference: str) -> str | None:
        c, jour, soir = self.journee.office, self.jour.isoformat(), heure in ('vepres', 'complies')
        for cause, jours in CALENDRIER.items():
            if jour in jours.split() and cause in AUTRE_OFFICE and heure != 'complies':
                return f'calendrier : {cause}'
        for cause, jours in ECARTS_DES_MEMOIRES.items():
            if f"{jour}{'V' if soir else 'L'}" in jours.split() and (partie == 'memoires' or cause in AUTRE_OFFICE | {'sainte Agathe'}):
                return f'calendrier : {cause}'
        if jour in DEUX_CLASSES:
            return DEUX_CLASSES[jour]
        if self.office.triduum:
            return self._triduum(heure, partie, reference)
        litanies = self.jour == litanies_majeures(self.jour.year, avant_1960=True) or re.fullmatch('Pasc5-[123]', f'{self.office.semaine}-{self.office.feria}')
        if litanies and (partie, heure) in (('psaumes', 'laudes'), ('finale', 'complies')):
            return 'Divinum Officium mêle les litanies à l’office'
        if partie in ('preces', 'suffrage') and soir:
            return self._prieres_du_soir(heure, partie, reference)
        if partie == 'psaumes':
            return self._psaumes(c, heure, reference)
        if (heure, partie) == ('vepres', 'oraison'):
            if self.jour.month == 9:
                return 'Divinum Officium change d’oraison entre laudes et vêpres'
            if self.journee.office.majeure:
                return 'RB XXX, 2 : aux féries du carême et des Quatre-Temps, l’oraison des vêpres'
        if partie == 'memoires' and jour in MEMOIRES:
            return MEMOIRES[jour]
        if partie == 'memoires' and heure == 'vepres' and any(m.celebration.majeure for m in self.vepres.commemoraisons):
            return 'RB XXX, 2 : aux féries du carême et des Quatre-Temps, l’oraison des vêpres'
        if (heure, partie) == ('prime', 'repons_bref') and self.office.feria == 0 and self.jour.month == 12:
            return 'AV VIII, 1 : aux dimanches de l’Avent, le verset du temps'
        return self._matines(c, partie, reference) if heure == 'matines' else None

    def _triduum(self, heure: str, partie: str, reference: str) -> str | None:
        """La page de Divinum Officium met le psaume 50 parmi les psaumes, et ne sépare pas l'oraison qui le suit."""
        moteur = self.heures[heure].get(partie)
        if (heure, partie) == ('vepres', 'cantique') and not reference:
            return 'La page de Divinum Officium omet l’antienne'
        if partie == 'oraison' and not reference:
            return 'RB XXX, 2 : la même oraison à toutes les heures'
        if partie == 'psaumes' and memes(moteur, reference.removesuffix(' / |50')):
            return 'Le psaume 50, à part'
        return None

    def _prieres_du_soir(self, heure: str, partie: str, reference: str) -> str | None:
        moteur = self.heures[heure].get(partie)
        if partie == 'suffrage' and moteur and reference and self.soir.premieres:
            # La veille au soir est déjà du samedi de la Vierge ; le samedi soir est du dimanche. DO garde celui du jour
            vierge = self.soir.office.c.nature == R.SAMEDI
            return 'RB XXXV, 4 : sans la Vierge quand l’office est d’elle' if vierge == moteur.lignes[0].texte.startswith('Ant. Sancti') else None
        if not moteur and any(m.celebration.octave or m.celebration.nature == R.FETE and m.celebration.rite <= R.DOUBLE for m in self.vepres.commemoraisons):
            return 'AV VIII, 3 : ni suffrage ni prières avec la mémoire d’un double ou d’une octave'
        return None

    def _psaumes(self, c, heure: str, reference: str) -> str | None:
        if heure != 'vepres' and any(o.anticipe for o in (c, self.soir.office.c)):
            return 'Dimanche avancé : les psaumes du samedi à toutes les heures, comme Divinum Officium le 31 janvier 2026'
        if self.jour.isoformat() == '2024-01-07' and heure == 'vepres':
            return 'Sainte Famille : antiennes des secondes vêpres, comme Divinum Officium le 11 janvier 2026'
        if heure == 'vepres' and self.soir.psaumes:
            return 'RB XI, 2 : vêpres partagées au capitule, les psaumes du jour'
        if self.soir.office.semaine in OCTAVES_DU_SEIGNEUR and heure == 'complies' and self.jour.weekday() == 5 \
                or c.nature == R.DIMANCHE and heure == 'prime' and reference.split('|')[1].startswith('53'):
            return 'AV I, 2 ; RB XV : au dimanche dans une octave, les psaumes du dimanche'
        if self.fixe in ('08-03', '08-04') and '08-04' in (c.ident, self.soir.office.c.ident):
            return 'AV I, 3 : saint Dominique, double majeur, a les psaumes de la férie'
        return None

    def _matines(self, c, partie: str, reference: str) -> str | None:
        jour, moteur, attendues = self.jour.isoformat(), self.heures['matines'].get(partie), reference.split(' / ')
        if partie == 'versets' and self.fixe in ('05-06', '06-11'):
            return 'AV I, 3 : versets propres avec les antiennes propres'
        if repons_double(self.jour, partie, moteur, attendues) or partie == 'repons' and c.ident == 'Pent23-0' and c.anticipe:
            return 'RB XXVII, 6 : les répons du mois'       # Divinum Officium n'a que ceux du premier nocturne
        if partie in ('lecons', 'repons') and jour in REPORTS:
            return 'Écriture reportée par les tables de Divinum Officium'
        if jour in PROPRES_A_CE_JOUR and partie in PROPRES_A_CE_JOUR[jour][0]:
            return PROPRES_A_CE_JOUR[jour][1]
        if partie == 'repons' and 'Pent02-5' in self.octaves and c.octave != 'Pent02-5':
            return 'AV I, 4 : dans l’octave du Sacré-Cœur, ses répons au premier nocturne des saints'
        if partie == 'repons' and moteur.lignes[-1].texte.startswith('Te Deum') != attendues[-1].startswith('Te Deum') or len(moteur.lignes) != len(attendues):
            if memes(Partie(partie, moteur.lignes[:8]), ' / '.join(attendues[:8])):
                return 'RB XXXI : Te Deum aux fêtes, même au temps de la Passion'
        if partie == 'lecons' and len(attendues) in (3, 9) and len(moteur.lignes) == 3 and memes(Partie(partie, moteur.lignes[:2]), ' / '.join(attendues[:2])):
            return 'RB IX, 10 : pas de leçon du simple à l’office de la vigile'
        if partie == 'lecons' and len(attendues) == 9 and memes(Partie(partie, moteur.lignes[:8]), ' / '.join(attendues[:8])):
            return 'RB IX, 9 et 10 ; XXVI, 3 : neuvième leçon'
        return None


@lru_cache(maxsize=None)
def _jour(ordo, jour: date) -> Jour:
    return Jour(ordo, jour)


def comparer(ordo, lignes: list[dict]) -> dict:
    ecarts = {}
    for ligne in lignes:
        j = _jour(ordo, date.fromisoformat(ligne['date']))
        for p in (*PARTIES, 'suffrage'):
            if not memes(j.heures[ligne['heure']].get(p), ligne[p]):
                ecarts[ligne['date'], ligne['heure'], p] = j.raison(ligne['heure'], p, ligne[p])
    return ecarts


@pytest.mark.parametrize('annee', ANNEES_1954)
def test_annee_entiere(ordo_1954, annee):
    assert [e for e, raison in comparer(ordo_1954, office_1954(annee)).items() if raison is None] == []


# --- Cas choisis ------------------------------------------------------------------------------

def heures(ordo, jour: str) -> dict:
    return _jour(ordo, date.fromisoformat(jour)).heures


@pytest.mark.parametrize('jour, laudes, prime', [
    ('2026-07-14', True, True),             # saint Bonaventure, double : ni l'un ni l'autre
    ('2026-07-09', False, False),           # férie
    ('2026-12-10', True, True),             # octave de l'Immaculée Conception
])
def test_suffrage_et_prieres(ordo_1954, jour, laudes, prime):
    """RB XXXV, 1 et XXXIV, 2 : ni suffrage ni prières aux doubles et dans les octaves."""
    h = heures(ordo_1954, jour)
    assert ('suffrage' not in h['laudes'], 'preces' not in h['prime']) == (laudes, prime)


def test_dimanche_avance_au_samedi(ordo_1954):
    """
    Le 23e dimanche, le samedi 20 novembre 2038 (RB IV, 4) : l'Écriture du samedi avec ses répons (AV I, 4), puis les répons
    des dimanches de novembre (RB XXVII, 6).
    """
    matines = heures(ordo_1954, '2038-11-20')['matines']
    lecons, repons = (matines[p].lignes for p in ('lecons', 'repons'))
    assert [l.note.split(':')[0] for l in lecons[:3]] == ['Jonas 1'] * 3
    assert lecons[3].texte.startswith('Multiplicáta est misericórdia tua')
    assert [r.texte.split()[0] for r in repons] == ['Laudábilis', 'Angústiæ', 'Misit', 'Super', 'Muro', 'Sustinúimus',
                                                   'Laudábilis', 'Duo', 'Te']


def test_rien_ne_manque(ordo_1954):
    """Chaque heure de 2025 et des jours où un dimanche s'avance a ses psaumes et son oraison, sans texte vide ni marque technique."""
    jours = [date(2025, 1, 1) + timedelta(n) for n in range(365)] + [date(2026, 1, 31), date(2038, 11, 20)]
    for jour in jours:
        for heure, parties in _jour(ordo_1954, jour).heures.items():
            assert {'psaumes', 'oraison'} <= set(parties), (jour, heure)
            for ligne in (l for p in parties.values() for l in p.lignes):
                assert ligne.texte or ligne.psaume or ligne.note, (jour, heure)
                assert not re.search(r'[{}<>_@$&*]|None', f'{ligne.texte} {ligne.psaume} {ligne.note}'), (jour, ligne)
