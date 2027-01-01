# -*- encoding:utf-8 -*-
"""
    Office heure par heure (1955), comparé aux offices complets de Divinum Officium, version « Reduced - 1955 ».

    Cette version est approchée : elle garde des transferts, des octaves et des psaumes que le décret de 1955 supprime.
    `raison` range chaque écart sous le texte qui tranche ; un écart sans raison fait échouer le test.
    Sigles : voir controllers/Rubriques1955.py et tests/README.md.
"""
import re
from datetime import date, timedelta
from functools import lru_cache

import pytest

from controllers import Office1955
from controllers import Rubriques1955 as R
from controllers.Office1960 import PETITES, Partie, litanies_majeures
from references import ANNEES_1955, office_1954, office_1955, ordo
from test_office import PARTIES, meme_partie
from test_rubriques_1955 import ECARTS as CALENDRIER

# Écarts du calendrier où l'office est le même et où seules les mémoires (et la neuvième leçon) diffèrent
MEMOIRES_SEULES = {'dimanches de 1re classe', 'une seule mémoire', 'mémoire omise par DO', 'dimanche empêché', 'féries de janvier',
                   'Rogations', 'vigile du 28 juin', 'vigile de Noël', 'octave de Noël', 'fête du Seigneur le dimanche'}
# Écriture occurrente que DO reporte à un autre jour (tables « Stransfer » faites pour 1939)
REPORTS = set('''
    2024-04-09 2024-09-16 2024-09-19 2024-09-20 2024-09-26 2024-09-27 2024-09-28 2024-09-30 2024-10-29 2024-10-30
    2024-11-23 2024-11-28 2026-01-31 2026-05-04 2026-07-27 2026-08-17 2026-09-16 2026-09-19 2026-10-29 2026-10-30
    2026-11-03 2026-11-20 2026-11-27 2038-02-03 2038-08-17 2038-10-29 2038-11-03 2038-11-19 2038-11-23'''.split())


def repons_double(jour: date, partie: str, moteur: Partie | None, attendues: list[str]) -> bool:
    """Le quatrième dimanche d'août, Divinum Officium renvoie le sixième répons au cinquième ; tout le reste concorde."""
    return partie == 'repons' and jour.month == 8 and len(attendues) == 9 and attendues[4] == attendues[5] and meme_partie(
        Partie(partie, moteur.lignes[:5] + moteur.lignes[6:]), ' / '.join(attendues[:5] + attendues[6:]))


def _meme(partie: Partie | None, reference: str) -> bool:
    if not partie or partie.code != 'memoires' or not reference:
        return meme_partie(partie, reference)
    # L'ordre des mémoires est celui de CN III, 4 ; DO suit AV VII, 5
    attendues = reference.split(' / ')
    for ligne in partie.lignes:
        trouvee = next((a for a in attendues if meme_partie(Partie('memoires', (ligne,)), a)), None)
        if trouvee is None:
            return False
        attendues.remove(trouvee)
    return not attendues


class Jour:
    """La journée du moteur, et de quoi juger ses écarts."""

    def __init__(self, ordo, jour: date) -> None:
        self.jour, self.ordo = jour, ordo
        self.journee, self.lendemain = (ordo.journee('', '', '', jour + timedelta(n)) for n in (0, 1))
        self.office = Office1955.Office(self.journee.office, jour)
        self.heures = {h: {p.code: p for p in ps} for h, ps in Office1955.heures(self.journee, self.lendemain).items()}
        self.vepres = R.vepres(self.journee, self.lendemain).office

    def raison(self, heure: str, partie: str, reference: str) -> str | None:
        c, fixe, moteur = self.journee.office, f'{self.jour:%m-%d}', self.heures[heure].get(partie)
        for cause, jours in CALENDRIER.items():
            if self.jour.isoformat() in jours.split() and (cause not in MEMOIRES_SEULES or partie == 'memoires' or (
                    cause == 'dimanches de 1re classe' and heure == 'vepres')):
                return f'calendrier : {cause}'
        if heure == 'vepres' and self.vepres.ident == 'Adv2-0' and self.lendemain.jour.day == 8:
            return 'calendrier : Immaculée Conception'
        if heure == 'vepres' and self.vepres.ident in Office1955.DIMANCHES_DES_OCTAVES or c.ident in Office1955.DIMANCHES_DES_OCTAVES:
            return 'CN II, 19 : le dimanche garde l’office de l’octave'
        if (heure, partie, fixe) == ('vepres', 'oraison', '09-19') and self.jour.weekday() != 5:
            return 'Divinum Officium change d’oraison entre laudes et vêpres'
        if partie == 'lecon_breve' and c.nature in (R.FETE, R.SAMEDI):
            return 'AV I, 5 ; RB XV, 3 : aux fêtes, le capitule de none'
        if (partie, heure) in (('psaumes', 'laudes'), ('finale', 'complies')) and (
                self.jour == litanies_majeures(self.jour.year, avant_1960=True) or re.fullmatch('Pasc5-[123]', self.office.semaine + f'-{self.office.feria}')):
            return 'Divinum Officium mêle les litanies à l’office'
        if heure in PETITES and partie == 'psaumes':
            if self.office.feria == 0 and c.nature == R.FETE and c.rite > R.PREMIERE:
                return 'CN IV, 12 b : petites heures du psautier'
            if c.nature == R.OCTAVE and c.ident.startswith('Nat'):
                return 'CN II, 13 ; AV I, 2 : octave de Noël comme avant'
        if (heure, partie) == ('complies', 'psaumes') and c.nature == R.FETE and c.rite in (R.MAJEUR, R.DOUBLE) \
                and not (c.du_seigneur or c.de_la_vierge):
            return 'CN IV, 12 c : complies de la férie'
        if partie == 'repons_bref' and heure == 'prime' and ('08-16' <= fixe <= '08-22' or '12-09' <= fixe <= '12-15'):
            return 'CN II, 11 : ces octaves n’existent plus'
        if partie == 'repons_bref' and heure == 'prime' and self.office.feria == 0 and 'María Vírgine' in reference:
            return 'CN III, 5 a : une fête commémorée perd son verset à prime'
        if (heure, partie) == ('vepres', 'memoires'):
            return self._raison_des_memoires(reference)
        if heure == 'matines':
            return self._raison_a_matines(c, fixe, partie, moteur, reference)
        if (heure, partie) == ('vepres', 'oraison') and self.office.semaine == 'Quad1':
            return 'RB XXX, 2 : en carême les vêpres ont leur oraison'
        return None

    def _raison_des_memoires(self, reference: str) -> str | None:
        """Mémoires des vêpres : celles que DO n'a pas, puis celles qu'il ajoute."""
        vepres = R.vepres(self.journee, self.lendemain)
        lignes = {c.celebration: ligne for c, ligne in zip(vepres.commemoraisons, self._lignes('vepres', 'memoires'), strict=True)}
        attendues = reference.split(' / ') if reference else []
        en_plus = []
        for celebration, ligne in lignes.items():
            trouvee = next((a for a in attendues if meme_partie(Partie('memoires', (ligne,)), a)), None)
            attendues.remove(trouvee) if trouvee else en_plus.append(celebration)
        if all('Dionysii' in a for a in attendues) and not en_plus:
            return 'RB XI, 8 : les simples finissent à none'
        if self.jour.isoformat() == '2024-01-01':
            return 'AV VII, 2 : l’office suivant se commémore toujours en 2e classe'
        if [c.ident for c in en_plus] == ['Epi2-0'] and '||' in attendues[0]:
            return 'Divinum Officium a perdu le verset'
        if self.journee.office.majeure and [c for c in en_plus] == [self.journee.office]:
            return 'RB XXX, 2 : aux Quatre-Temps, l’oraison du dimanche'
        if all(c.toujours or c.nature == R.OCTAVE for c in en_plus) and (
                not attendues or vepres.office.rite == R.PREMIERE or 'Dominica' in attendues[0]):
            return 'CN III, 2 à 4 : le dimanche toujours, les autres mémoires jamais en 1re classe'
        return None

    def _lignes(self, heure: str, partie: str) -> tuple:
        return getattr(self.heures[heure].get(partie), 'lignes', ())

    def _raison_a_matines(self, c, fixe: str, partie: str, moteur, reference: str) -> str | None:
        attendues = reference.split(' / ')
        if partie == 'versets' and fixe in ('05-06', '06-11'):
            return 'AV I, 3 : versets propres avec les antiennes propres'
        if repons_double(self.jour, partie, moteur, attendues):
            return 'RB XXVII, 6 : les répons du mois'
        if partie in ('lecons', 'repons') and self.jour.isoformat() in REPORTS:
            return 'CN IV, 13 : l’Écriture empêchée s’omet'
        if partie == 'lecons' and len(attendues) == 9 and meme_partie(Partie(partie, moteur.lignes[:8]), ' / '.join(attendues[:8])):
            if moteur.lignes[8].texte.startswith('Suite'):
                return 'CN II, 21 : sans la leçon du saint commémoré, la huitième se partage'
            if any(c.celebration.nature in (R.DIMANCHE, R.VIGILE) for c in self.journee.commemoraisons):
                return 'AV IV, 2 : neuvième leçon du dimanche ou de la vigile'
        if c.nature == R.SAMEDI and '09-09' <= fixe <= '09-14' and partie == 'lecons':
            return 'CN II, 11 : ces octaves n’existent plus'
        if '01-07' <= fixe <= '01-12' and partie in ('lecons', 'repons'):
            return 'CN II, 15 : trois leçons de l’Écriture'
        if c.nature == R.FETE and c.rite == R.SIMPLE and partie in ('lecons', 'repons'):
            debut = Partie(partie, moteur.lignes[:2])
            if len(attendues) == 3 and meme_partie(debut, ' / '.join(attendues[:2])):
                return 'RB XXXI, 1 : Te Deum aux fêtes de trois leçons' if partie == 'repons' else 'leçon abrégée du saint'
        return None


@lru_cache(maxsize=None)
def _jour(ordo, jour: date) -> Jour:
    return Jour(ordo, jour)


def comparer(ordo, annee: int) -> dict:
    ecarts = {}
    for ligne in office_1955(annee):
        j = _jour(ordo, date.fromisoformat(ligne['date']))
        for p in PARTIES:
            if not _meme(j.heures[ligne['heure']].get(p), ligne[p]):
                ecarts[ligne['date'], ligne['heure'], p] = j.raison(ligne['heure'], p, ligne[p])
    return ecarts


@pytest.mark.parametrize('annee', ANNEES_1955)
def test_annee_entiere(ordo_1955, annee):
    assert [e for e, raison in comparer(ordo_1955, annee).items() if raison is None] == []


# --- Le témoin de 1954 : ce que le décret garde -----------------------------------------------

def lignes_de_1954(*heures: str):
    return [l for l in office_1954(2026) if l['heure'] in heures]


def test_lecon_breve_de_prime(ordo_1955):
    """RB XV, 3 ; AV I, 5 : le capitule de none, aux jours où les offices de 1954 et de 1955 sont les mêmes."""
    ecarts, vus = [], 0
    for ligne in lignes_de_1954('prime'):
        if ordo('1954', 2026)[ligne['date']]['titre'] != ordo('1955', 2026)[ligne['date']]['titre']:
            continue
        j = _jour(ordo_1955, date.fromisoformat(ligne['date']))
        if j.journee.office.nature in (R.FETE, R.SAMEDI):
            vus += 1
            if not _meme(j.heures['prime'].get('lecon_breve'), ligne['lecon_breve']):
                ecarts.append((ligne['date'], ligne['lecon_breve']))
    assert vus > 150
    assert ecarts == []


@pytest.mark.parametrize('jour', ['2026-05-17', '2026-06-07', '2026-06-14'])
def test_dimanches_des_anciennes_octaves(ordo_1955, jour):
    """CN II, 19 : « officium dicitur prouti nunc » ; seules les mémoires des octaves ont disparu."""
    ecarts = set()
    for ligne in office_1954(2026):
        veille = ligne['date'] == (date.fromisoformat(jour) - timedelta(1)).isoformat() and ligne['heure'] == 'vepres'
        if ligne['date'] == jour or veille:
            j = _jour(ordo_1955, date.fromisoformat(ligne['date']))
            ecarts |= {(ligne['heure'], p) for p in PARTIES if p not in ('memoires', 'finale')
                       and not _meme(j.heures[ligne['heure']].get(p), ligne[p])}
    # Le psaume 117 est de tous les dimanches (RB XV) ; DO donne le 53e au dimanche après l'Ascension
    assert ecarts == ({('prime', 'psaumes')} if jour == '2026-05-17' else set())


def test_octave_de_noel(ordo_1955):
    """CN II, 13 : « celebrantur prouti nunc », petites heures comprises."""
    for ligne in lignes_de_1954('prime', 'tierce', 'sexte', 'none'):
        if ligne['date'] in ('2026-12-30', '2026-12-31'):
            j = _jour(ordo_1955, date.fromisoformat(ligne['date']))
            assert _meme(j.heures[ligne['heure']]['psaumes'], ligne['psaumes']), ligne['date']


# --- Cas choisis ------------------------------------------------------------------------------

def premiers(ordo, jour: str) -> dict:
    """Premier psaume et première antienne de chaque petite heure et de complies."""
    h = _jour(ordo, date.fromisoformat(jour)).heures
    return {x: (h[x]['psaumes'].origine, h[x]['psaumes'].lignes[0].psaume) for x in ('tierce', 'complies')}


@pytest.mark.parametrize('jour, tierce, complies', [
    ('2026-08-15', '118(33-48)', '4'),      # 1re classe : dimanche partout (CN IV, 12 a)
    ('2026-07-02', None, '4'),              # 2e classe : psautier, complies du dimanche (b)
    ('2026-08-04', None, None),             # double : tout de la férie (c)
])
def test_psaumes_des_fetes(ordo_1955, jour, tierce, complies):
    jour_ferial = {'2026-07-02': '2026-07-09', '2026-08-04': '2026-07-28'}.get(jour)
    vus, ferie = premiers(ordo_1955, jour), premiers(ordo_1955, jour_ferial) if jour_ferial else {}
    assert vus['tierce'][1] == (tierce or ferie['tierce'][1])
    assert vus['complies'][1] == (complies or ferie['complies'][1])


@pytest.mark.parametrize('jour, nombre, neuvieme', [
    ('2026-05-23', 9, None),                # CN II, 17 : « In vigilia Pentecostes nihil innovetur »
    ('2026-05-22', 3, None),                # féries après l'Ascension
    ('2026-01-16', 3, None),                # ancien semi-double (CN II, 20 ; IV, 12)
    ('2026-08-15', 9, None),
    ('2025-06-28', 9, 'Rédditur'),          # AV IV, 2 : l'homélie de la vigile, neuvième leçon
])
def test_lecons(ordo_1955, jour, nombre, neuvieme):
    lecons = _jour(ordo_1955, date.fromisoformat(jour)).heures['matines']['lecons'].lignes
    assert len(lecons) == nombre and all(l.texte for l in lecons)
    assert not neuvieme or lecons[8].texte.startswith(neuvieme)


def test_premier_dimanche_du_mois():
    """RB IV, 7 : le plus proche des calendes. En 2026, septembre commence le 30 août, non le 6 septembre."""
    assert Office1955.Office._mois(date(2026, 8, 30)).startswith('091')
    assert Office1955.Office._mois(date(2026, 8, 29)).startswith('08')


def test_rien_ne_manque(ordo_1955):
    """Chaque heure de 2025 a ses psaumes et son oraison, sans texte vide ni marque technique."""
    for n in range(365):
        jour = date(2025, 1, 1) + timedelta(n)
        for heure, parties in _jour(ordo_1955, jour).heures.items():
            assert {'psaumes', 'oraison'} <= set(parties), (jour, heure)
            for ligne in (l for p in parties.values() for l in p.lignes):
                assert ligne.texte or ligne.psaume or ligne.note, (jour, heure)
                assert not re.search(r'[{}<>_@$&*]|None', f'{ligne.texte} {ligne.psaume} {ligne.note}'), (jour, ligne)
