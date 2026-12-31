# -*- encoding:utf-8 -*-
"""
    Office heure par heure, rubriques de 1960 : ce qu'il faut dire, de matines à complies.
    Les numéros « RG » renvoient aux Rubriques générales du Bréviaire et du Missel (1960), 1re et 2e parties.

    Rubriques1960 décide de l'office, des mémoires et des vêpres ; ce module choisit chaque partie dans le propre,
    le commun, le temps ou le psautier. Les données viennent de models/do/1960 (voir scripts/import_divinum_officium.py).
"""
import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Optional

from controllers import Rubriques1960 as R
from models.utils.calendar_rom import CalendarRom


DONNEES = Path(__file__).resolve().parent.parent / 'models' / 'do'
HEURES = {'matines': 'Matines', 'laudes': 'Laudes', 'prime': 'Prime', 'tierce': 'Tierce', 'sexte': 'Sexte',
          'none': 'None', 'vepres': 'Vêpres', 'complies': 'Complies'}
PETITES = {'prime': 'Prima', 'tierce': 'Tertia', 'sexte': 'Sexta', 'none': 'Nona'}
JOURS = ('dimanche', 'lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi')

COMMUNS = {
    'C1': 'des Apôtres', 'C1a': 'des Évangélistes', 'C1v': 'des vigiles des Apôtres',
    'C2': "d'un martyr pontife", 'C2a': "d'un martyr non pontife", 'C2b': "d'un souverain pontife martyr",
    'C3': 'de plusieurs martyrs pontifes', 'C3a': 'de plusieurs martyrs', 'C3b': 'de plusieurs souverains pontifes martyrs',
    'C4': "d'un confesseur pontife", 'C4a': "d'un docteur pontife", 'C4b': "d'un souverain pontife confesseur",
    'C4c': 'de plusieurs confesseurs pontifes', 'C5': "d'un confesseur non pontife", 'C5a': "d'un docteur non pontife",
    'C5b': "d'un abbé", 'C5c': 'de plusieurs confesseurs non pontifes', 'C6': "d'une vierge martyre",
    'C6a': "d'une vierge", 'C6b': 'de plusieurs vierges martyres', 'C7': "d'une martyre non vierge",
    'C7a': "d'une sainte femme", 'C7b': 'de plusieurs martyres non vierges', 'C8': "de la dédicace d'une église",
    'C9': 'des défunts', 'C10': 'de la Sainte Vierge le samedi', 'C11': 'des fêtes de la Sainte Vierge',
}
FETES = {'Sancti/12-25': 'de Noël', 'Sancti/01-01': "de l'octave de Noël", 'Sancti/01-06': "de l'Épiphanie",
         'Tempora/Pasc0-0': 'de Pâques', 'Tempora/Pasc5-4': "de l'Ascension", 'Tempora/Pasc7-0': 'de la Pentecôte'}
TEMPS = {'Adv': "de l'Avent", 'Nat': 'du temps de Noël', 'Epi': "du temps de l'Épiphanie", 'Quad': 'du Carême',
         'Quad5': 'de la Passion', 'Pasch': 'du temps pascal', 'Asc': "du temps de l'Ascension",
         'Pent': "de l'octave de la Pentecôte"}
PSAUTIER, ORDINAIRE = 'du psautier', "de l'ordinaire"


# --- Données ----------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def donnees(nom: str, rubriques: str = '1960') -> dict:
    return json.loads((DONNEES / rubriques / f'{nom}.json').read_text(encoding='utf-8'))


@dataclass(frozen=True)
class Ligne:
    texte: str = ''
    psaume: str = ''            # numéro, « 118(1-16) » pour une division, ou nom du cantique
    note: str = ''              # leçon : référence, auteur de l'homélie ; mémoire : titre
    origine: str = ''           # d'une leçon, qui peut différer de celle de ses voisines


@dataclass(frozen=True)
class Partie:
    code: str
    lignes: tuple[Ligne, ...]
    origine: str = ''

    @property
    def texte(self) -> str:
        return self.lignes[0].texte if self.lignes else ''


# --- Le jour dans l'année ---------------------------------------------------------------------

def _dimanche_apres(jour: date) -> date:
    """Le premier dimanche strictement après ce jour."""
    return jour + timedelta(6 - jour.weekday() or 7)


def avent(annee: int) -> date:
    return _dimanche_apres(date(annee, 11, 26))


@lru_cache(maxsize=64)
def paques(annee: int) -> date:
    return next(date.fromisoformat(str(jour)[:10]) for jour, ident in CalendarRom().date_to_id_map(annee).items()
                if ident == 'easter_sunday')


def litanies_majeures(annee: int, avant_1960: bool = False) -> date:
    """
    RG 80 : le 25 avril ; le mardi de Pâques si ce jour est Pâques ou son lendemain.
    Avant 1960, si c'est Pâques seulement (MR 1957, In Litaniis majoribus : « si hoc Festum in diem Paschae inciderit »).
    """
    ecart = (date(annee, 4, 25) - paques(annee)).days
    return date(annee, 4, 25) if ecart not in ((0,) if avant_1960 else (0, 1)) else paques(annee) + timedelta(2)


def feria(jour: date) -> int:
    """0 dimanche … 6 samedi"""
    return jour.isoweekday() % 7


def semaine(jour: date) -> str:
    """Code de la semaine : Adv1-4, Nat25 à Nat12, Epi1-6, Quadp1-3, Quad1-6, Pasc0-7, Pent01-24."""
    debut = avent(jour.year)
    if jour >= debut:
        return f'Nat{jour.day}' if jour >= date(jour.year, 12, 25) else f'Adv{(jour - debut).days // 7 + 1}'
    epiphanie = _dimanche_apres(date(jour.year, 1, 6))
    if jour < epiphanie:
        return f'Nat{jour.day:02d}'
    ecart = (jour - paques(jour.year)).days
    if ecart < -63:
        return f'Epi{(jour - epiphanie).days // 7 + 1}'
    if ecart < -42:
        return f'Quadp{(ecart + 63) // 7 + 1}'
    if ecart < 0:
        return f'Quad{(ecart + 42) // 7 + 1}'
    if ecart < 56:
        return f'Pasc{ecart // 7}'
    n = (ecart - 49) // 7
    if n < 23:
        return f'Pent{n:02d}'
    reste = ((debut - jour).days + 6) // 7
    if reste < 2:
        return 'Pent24'
    # RG 18 : après le 23e dimanche se reprennent ceux que l'Épiphanie n'a pas eus
    return 'Pent23' if n == 23 else f'Epi{8 - reste}'


def semaine_du_mois(jour: date, avant_1960: bool = False) -> str:
    """
    Lectures d'août à novembre : « 081-0 », premier dimanche d'août. RG 19 : le premier est celui du 1er au 7.
    Avant 1960, c'est le plus proche du 1er, qui peut tomber dans le mois précédent.
    """
    if jour.month < 7:
        return ''
    mois, premier = 0, None
    for m in range(8, 13):
        dimanche = _dimanche_apres(date(jour.year, m, 1) - timedelta(4 if avant_1960 else 1))
        if jour < dimanche:
            break
        mois, premier = m, dimanche
    if not mois or (mois > 10 and jour >= avent(jour.year)):
        return ''
    n = (jour - premier).days // 7
    # En octobre et en novembre une semaine manque, selon la longueur du mois
    if mois == 10 and n >= 2 and premier.day >= 4 and not avant_1960:
        n += 1
    if mois == 11 and (n or not avant_1960):
        n = 4 - ((avent(jour.year) - jour).days - 1) // 7
        n = 0 if n == 1 and not avant_1960 else n
    return f'{mois:02d}{n + 1}-{feria(jour)}'


def temps(jour: date) -> str:
    """Temps liturgique dont dépendent le psautier et l'ordinaire ; vide pendant l'année."""
    s = semaine(jour)
    if s.startswith('Nat') or s == 'Epi1' and jour.day < 14:
        return 'Epi' if jour.month == 1 and jour.day >= 6 else 'Nat'
    if s in ('Quad5', 'Quad6'):
        return 'Quad5'
    if s == 'Pasc7':
        return 'Pent'
    if s == 'Pasc6' or s == 'Pasc5' and feria(jour) >= 4:
        return 'Asc'
    m = re.match(r'Adv|Quad(?!p)|Pasc', s)
    return {'Adv': 'Adv', 'Quad': 'Quad', 'Pasc': 'Pasch'}[m[0]] if m else ''


# --- Le propre et le commun -------------------------------------------------------------------

def etiquette(nom: str, principal: str, rubriques: str = '1960') -> str:
    if nom == principal:
        return 'propre'
    if nom in FETES:
        return FETES[nom]
    dossier, _, code = nom.partition('/')
    if dossier == 'Commune':
        code = re.sub(r'-\d', '', code)
        code = code.removesuffix('p') if code != 'C10Pasc' else 'C10'
        code = 'C10' if code.startswith('C10') else code
        return f'du commun {COMMUNS[code]}' if code in COMMUNS and code not in ('C9', 'C10', 'C11', 'C1v') \
            else COMMUNS.get(code, 'du commun')
    if m := re.fullmatch(r'\d\d(\d)-\d', code):
        return f'de la {m[1]}e semaine du mois' if m[1] != '1' else 'de la 1re semaine du mois'
    titre = donnees('offices', rubriques)[nom]['titre']
    return f'de l\'office « {titre} »' if titre else 'du temps'


class Livret:
    """Parties propres d'un office, puis celles de l'office ou du commun dont il dépend."""

    rubriques = '1960'

    # Le commun n'écrit pas deux fois un verset qui sert à deux heures
    _VERSETS = {'Nocturn 1 Versum': 'Versum 1', 'Versum Tertia': 'Nocturn 2 Versum',
                'Versum Sexta': 'Nocturn 3 Versum', 'Versum Nona': 'Versum 2'}

    def __init__(self, nom: str, jour: date, mois: str = '') -> None:
        self.nom, self.jour, self.mois = nom, jour, f'Tempora/{mois}' if mois else ''
        self.pascal = semaine(jour).startswith('Pasc')
        self.careme = semaine(jour).startswith('Quad')
        lien = self._offices.get(nom, {}).get('lien')
        self.lien = lien and lien[0]                # « ex » : tout vient du commun ; « vide » : ce qui manque
        self.commun = lien and self._pascal(lien[1])

    @property
    def _offices(self) -> dict:
        return donnees('offices', self.rubriques)

    def _etiquette(self, nom: str) -> str:
        return etiquette(nom, self.nom, self.rubriques)

    def _pascal(self, nom: str) -> str:
        """Communs des Apôtres et des Martyrs au temps pascal : C2a -> C2ap"""
        return f'{nom}p' if self.pascal and f'{nom}p' in self._offices else nom

    def parties(self, nom: str) -> dict:
        office = self._offices.get(nom)
        if not office:
            return {}
        variante = office.get('pascal') if self.pascal else office.get('careme') if self.careme else None
        return office['parties'] | (variante or {})

    @property
    def propres(self) -> dict:
        # RG 19 : d'août à novembre, les lectures et l'antienne du samedi suivent le mois
        return self.parties(self.nom) | self._offices.get(self.nom, {}).get('jour', {}) | self.parties(self.mois)

    @property
    def regles(self) -> str:
        return self.propres.get('Rule', '')

    @property
    def regles_du_commun(self) -> str:
        return self.parties(self.commun).get('Rule', '') if self.commun else ''

    def propre(self, section: str):
        valeur = self.propres.get(section)
        origine = self.mois if self.mois and section in self.parties(self.mois) else self.nom
        return (valeur, self._etiquette(origine)) if valeur else (None, '')

    def chercher(self, section: str, tout: bool = True):
        """Valeur et origine. `tout` : même si l'office ne renvoie au commun que pour ce qui lui manque."""
        valeur, origine = self.propre(section)
        nom, lien = self.commun, self.lien
        for _ in range(5):
            if valeur or not nom or (lien == 'vide' and not tout):
                break
            parties = self.parties(nom)
            valeur = parties.get(section)
            if not valeur and nom.startswith('Commune/'):
                valeur = parties.get(self._VERSETS.get(section, ''))
            origine = self._etiquette(nom)
            suite = self._offices[nom]['lien']
            lien, nom = (suite[0], self._pascal(suite[1])) if suite else ('', None)
        return (valeur, origine) if valeur else (None, '')


# --- Quel fichier pour quelle célébration -----------------------------------------------------

FICHIERS = {'christ_king': 'Sancti/10-DUr', 'holy_name': 'Tempora/Nat2-0', 'sun_christmas': 'Tempora/Nat1-0',
            '12-29': 'Tempora/Nat29', '12-30': 'Tempora/Nat30', '12-31': 'Tempora/Nat31', '01-01': 'Sancti/01-01'}
# RG 110 : l'oraison de saint Pierre avec celle de saint Paul, sous une seule conclusion
INSEPARABLES = {'Pierre': 'Sancti/02-22', 'Paul': 'Sancti/06-30'}
# Numéros de models/fr/Common.txt, quand un seul commun y répond
COMMUN_DES_FICHES = {'0': 'C1', '1': 'C1', '2': 'C1a', '4': 'C2a', '5': 'C3a', '7': 'C4', '9': 'C5', '10': 'C5b',
                     '11': 'C6a', '12': 'C7a', '13': 'C8', '14': 'C11'}


def commun_d_apres(texte: str) -> Optional[str]:
    """« Évêque et Confesseur », « commun des vierges » -> code du commun, ou None"""
    t = texte.lower()
    if t.strip() in COMMUN_DES_FICHES:
        return COMMUN_DES_FICHES[t.strip()]
    martyr = 'martyr' in t
    for mots, confesseur, martyrise in (
            (r'notre[ -]dame|sainte vierge', 'C11', 'C11'), ('dédicace', 'C8', 'C8'), ('évangéliste', 'C1a', 'C1a'),
            ('apôtre', 'C1', 'C1'), ('vierge', 'C6a', 'C6'), ('veuve|femme|reine|pénitente', 'C7a', 'C7'),
            ('martyrs', 'C3a', 'C3a'), (r'\bpape', 'C4b', 'C2b'), ('non pontife', 'C5', 'C2a'),
            ('évêque|pontife', 'C4a' if 'docteur' in t else 'C4', 'C2'), ('martyr', 'C2a', 'C2a'),
            ('docteur', 'C5a', 'C5a'), ('abbé', 'C5b', 'C5b'), ('confesseur', 'C5', 'C5')):
        if re.search(mots, t):
            return martyrise if martyr else confesseur
    return None


def fichier_du_temporal(jour: date, rubriques: str = '1960') -> str:
    code = semaine(jour) if semaine(jour).startswith('Nat') else f'{semaine(jour)}-{feria(jour)}'
    entree = donnees('temporal', rubriques).get(code)
    return entree['source'] if entree else f'Tempora/{code}'


def fichier(c: R.Celebration, jour: date) -> Optional[str]:
    """Fichier de Divinum Officium où sont les parties de cette célébration, ou None (diocèses)."""
    if c.particuliere and not c.universel:
        return None
    ident, _, rang = (c.universel or c.ident).partition('/')
    if c.inseparable:
        return next((f for nom, f in INSEPARABLES.items() if nom in c.titre), None)
    if c.nature == R.OCTAVE and c.privilegiee:
        return f'Tempora/Nat{jour.day}'
    if ident == 'fri_lent_5' and rang:
        return 'Tempora/Quad5-5'
    if ident in FICHIERS and not rang:
        return FICHIERS[ident]
    if ident == 'sat_bmv':
        return _sainte_vierge_au_samedi(jour)
    if m := re.fullmatch(r'\d\d-\d\d', ident):
        entrees = donnees('sanctoral').get(m[0], [])
        if ident == '12-24' and feria(jour) == 0:
            return 'Sancti/12-24s'
        if ident == '02-02' and semaine(jour).startswith('Quadp') and feria(jour) == 0:
            return 'Sancti/02-02-quadp'  # RG 174
        if not rang:
            return entrees[0]['source'] if entrees else None
        # Les mémoires inscrites dans une fiche, dans l'ordre ; une férie n'est pas la première de la liste
        n = int(rang) - (1 if entrees and re.search('Simplex|omm?emoratio', entrees[0]['rang']) else 0)
        return entrees[n]['source'] if n < len(entrees) else None
    if c.mobile or c.nature in (R.FERIE, R.DIMANCHE):
        if '4tps_pentecost' in ident:
            return f'Tempora/093-{feria(jour)}'
        fixe = f'{jour:%m-%d}'
        if c.nature == R.FERIE and '01-07' <= fixe <= '01-12':
            return f'Sancti/{fixe}'  # féries après l'Épiphanie : tout de la fête, une antienne propre
        return fichier_du_temporal(jour)
    return None


def _sainte_vierge_au_samedi(jour: date) -> str:
    s = semaine(jour)
    if s.startswith('Adv'):
        return 'Commune/C10a'
    if s.startswith('Pasc'):
        return 'Commune/C10Pasc'
    if s.startswith('Nat') or jour < date(jour.year, 2, 2):
        return 'Commune/C10b'
    return 'Commune/C10c' if s.startswith('Quad') or jour < paques(jour.year) else 'Commune/C10'


# --- L'office ---------------------------------------------------------------------------------

class Office:
    """Un office, un jour : matines à complies, ou premières vêpres la veille."""

    Livret, rubriques = Livret, Livret.rubriques
    DOXOLOGIES_SANS_VERSET = ('Corp', 'Heart')      # à prime, elles n'amènent pas de verset propre

    def __init__(self, celebration: R.Celebration, jour: date, veille: bool = False) -> None:
        self.c, self.jour, self.temps = celebration, jour, temps(jour)
        self.feria = (feria(jour) - veille) % 7     # les premières vêpres prennent le psautier de la veille
        self.semaine = semaine(jour)
        nom = self.fichier(celebration, jour)
        self.du_temps = celebration.nature in (R.DIMANCHE, R.FERIE) or bool(nom and nom.startswith('Tempora/'))
        self.veille = veille
        self.livret = self.Livret(nom or '', jour, self._mois(jour) if self.du_temps else '')
        self.sans_propre = nom is None              # fête d'un diocèse : seul le commun est connu
        # L'Écriture occurrente : la férie ou le dimanche, même quand une fête l'emporte
        self.ecriture = self.Livret(fichier_du_temporal(jour, self.rubriques), jour, self._mois(jour))
        self.classe = celebration.classe
        self.regles = self.livret.regles
        if self.sans_propre:
            self._par_le_commun()
        if celebration.particuliere and celebration.nature == R.FETE and self.classe <= 2:
            # RG 167 et 168 : plus solennelle que dans le calendrier universel, elle ne prend rien à la férie
            self.livret.lien = 'ex'
            self.regles += '\nPsalmi Dominica;\nAntiphonas horas'

    @staticmethod
    def fichier(celebration: R.Celebration, jour: date) -> Optional[str]:
        return fichier(celebration, jour)

    @staticmethod
    def _mois(jour: date) -> str:
        return semaine_du_mois(jour)

    def _psautier(self, livre: str, section: str):
        return donnees('psautier', self.rubriques)[livre].get(section)

    def _par_le_commun(self) -> None:
        fiche = self.c.fiche or {}
        sources = (fiche.get('office'), getattr(fiche.get('category'), 'label', None), self.c.titre)
        code = next((code for texte in sources if (code := commun_d_apres(str(texte or '')))), None)
        if code:
            self.livret.lien, self.livret.commun = 'vide', self.livret._pascal(f'Commune/{code}')

    # --- Forme de l'office (RG 164-177) ---

    @property
    def dominical(self) -> bool:
        return self.c.nature == R.DIMANCHE

    @property
    def ferial(self) -> bool:
        return self.c.nature in (R.FERIE, R.VIGILE)

    @property
    def triduum(self) -> bool:
        return self.semaine == 'Quad6' and self.feria >= 4 and not self.veille

    @property
    def des_defunts(self) -> bool:
        return self.c.ident == R.DEFUNTS

    @property
    def trois_nocturnes(self) -> bool:
        """RG 161"""
        if self.triduum or self.c.ident in ('01-01', R.DEFUNTS):
            return True
        return self.c.nature == R.FETE and self.classe <= 2 and not self.semaine.startswith(('Pasc0', 'Pasc7'))

    @property
    def psaumes_du_dimanche(self) -> bool:
        """RG 167, 168 et 175 : laudes et vêpres des fêtes de 1re et 2e classe et des octaves."""
        regles = self.regles + (self.livret.regles_du_commun if self.c.nature in (R.FETE, R.OCTAVE) else '')
        return bool(re.search('Psalmi Dominica', regles, re.I))

    def omis(self, mot: str, heure: str = '') -> bool:
        return any(mot in m[2] for m in re.finditer(r'\bOmit (ad Matutinum)?([^;]*)', self.regles)
                   if not m[1] or heure == 'matines')

    @property
    def second_schema(self) -> bool:
        """RG 197 : second schéma des laudes, et des matines du mercredi."""
        if not (self.du_temps or self.c.nature == R.VIGILE):
            return False
        if self.dominical:
            return self.semaine.startswith('Quad')
        if self.c.nature == R.VIGILE:
            return self.classe > 1 and not self.semaine.startswith('Pasc')
        return self.semaine.startswith(('Adv', 'Quad')) or self.livret.nom.startswith('Tempora/093-')

    # --- Recherche d'une partie ---

    def _partie(self, code: str, section: str, livre: str, cles: list[str], tout: bool = True) -> Optional[Partie]:
        """Propre ou commun, sinon la première clé trouvée dans le psautier ou l'ordinaire."""
        valeur, origine = self.livret.chercher(section, tout)
        if not valeur:
            cle = next((c for c in cles if self._psautier(livre, c)), None)
            if cle is None:
                return None
            valeur, origine = self._psautier(livre, cle), self._origine(cle)
        return self._en_partie(code, valeur, origine)

    def _origine(self, cle: str) -> str:
        for mot in cle.split():
            if mot in TEMPS:
                return TEMPS[mot]
        return f'du {JOURS[self.feria]}' if re.search(r'Day\d|Feria\d', cle) else PSAUTIER

    @staticmethod
    def _en_partie(code: str, valeur, origine: str) -> Partie:
        if isinstance(valeur, dict):
            return Partie(code, (Ligne(valeur.get('debut', ''), note=valeur.get('ref', '')),), origine)
        return Partie(code, (Ligne(valeur),), origine)

    def _saison(self, *defauts: str) -> list[str]:
        """Clés du psautier et de l'ordinaire : le temps d'abord, puis dimanche ou férie."""
        propre_au_temps = [self.temps] if self.temps not in ('', 'Nat', 'Epi') else []
        return propre_au_temps + list(defauts or (('Dominica',) if self.feria == 0 else ('Feria',)))

    def antienne_ou_verset(self, code: str, genre: str, n: int) -> Optional[Partie]:
        """Antienne du cantique ou verset : 1 premières vêpres, 2 laudes, 3 secondes vêpres."""
        for i in (n, 4 - n) if n > 1 else (n,):
            valeur, origine = self.livret.chercher(f'{genre} {i}')
            if valeur:
                return self._en_partie(code, valeur, origine)
        return self._du_psautier(code, genre, n)

    def _du_psautier(self, code: str, genre: str, n: int) -> Optional[Partie]:
        samedi = ' samedi' if self.feria == 6 else ''
        cles = [f'{s} {genre} {i}{x}' for s in self._saison() for i in (n, 1, 3, 2) for x in (samedi, '')]
        if genre == 'Ant':
            cles = [f'Feria{self.feria + 1} Ant {n}'] * (self.feria > 0) + cles
        cle = next((c for c in cles if self._psautier('Major Special', c)), None)
        return cle and self._en_partie(code, self._psautier('Major Special', cle), self._origine(cle))

    # --- Matines ---

    def matines(self) -> list[Optional[Partie]]:
        parties = []
        if not self.omis('Invitatorium', 'matines'):
            saison = {'Asc': 'Pasch', 'Pent': 'Pasch'}.get(self.temps, self.temps)
            if self.semaine in ('Adv3', 'Adv4'):
                saison = 'Adv3'
            cles = [f'Invit {saison}'] if saison else []
            invitatoire = self._partie('invitatoire', 'Invit', 'Matutinum Special', cles)
            if not invitatoire:
                # Le dimanche, hors de l'été, « Adorémus Dóminum »
                n = 7 if self.feria == 0 and self._dimanche_d_hiver else self.feria
                invitatoire = self._en_partie('invitatoire', self._psautier('Matutinum Special', 'Invit')[n], f'du {JOURS[self.feria]}')
            parties.append(invitatoire)
        if not self.omis('Hymnus', 'matines'):
            saison = {'Asc': 'Pasch', 'Pent': 'Pasch'}.get(self.temps, self.temps)
            cles = [f'Hymnus {saison}'] if saison else []
            cles += ['Day0 Hymnus1'] * (self.feria == 0 and self._dimanche_d_hiver) + [f'Day{self.feria} Hymnus']
            parties.append(self._partie('hymne', 'Hymnus Matutinum', 'Matutinum Special', cles))
        return parties + self._nocturnes() + [self.oraison('matines')]

    @property
    def _dimanche_d_hiver(self) -> bool:
        return self.jour.month < 4 or self._mois(self.jour).startswith('1')

    def _antiennes_de_matines(self) -> tuple[list, str]:
        """Neuf (ou trois) antiennes avec leurs psaumes, propres ou du commun ; vide si le psautier suffit (RG 169, 177)."""
        lignes, origine = self.livret.chercher('Ant Matutinum', tout=False)
        if not lignes:
            return [], ''
        lignes = [l for l in lignes if not l[0].startswith('V. ')]
        if len(lignes) == 9 and re.match('Pasc[1-6]', self.semaine) and not self.du_temps:
            lignes = [[a if i % 3 == 0 else '', p] for i, (a, p) in enumerate(lignes)]
        if not any(l[1] for l in lignes):
            psaumes, _ = self.livret.chercher('Psalmi Matutinum')
            if len(lignes) == 3:  # temps pascal : une antienne par nocturne
                lignes = [l for a, _ in lignes for l in ([a, ''], ['', ''], ['', ''])]
            lignes = [[a, p] for (a, _), p in zip(lignes, psaumes or [''] * len(lignes))]
        return lignes, origine

    def _nocturnes(self) -> list[Optional[Partie]]:
        lignes, origine = self._antiennes_de_matines()
        propres = self._versets_des_nocturnes(bool(lignes))
        cle = f'Day{self.feria}'
        if self.feria == 0 and self.temps == 'Adv':
            cle = 'Adv 0 Ant Matutinum'
        elif self.feria == 3 and self.second_schema and self.c.ident != '12-24':
            cle = 'Day31'
        psalmodie = self._psautier('Psalmi matutinum', cle)
        versets, origine_versets = self._versets_du_psautier(psalmodie)
        if not lignes:
            lignes = [l for l in psalmodie if not l[0].startswith('V. ')]
            origine = f'du {JOURS[self.feria]}'
            if self.semaine.startswith('Pasc'):
                # Au temps pascal, une seule antienne par nocturne
                antiennes = ['Allelúja'] * 9
                if self.feria == 0 and self.semaine != 'Pasc6' and self.dominical:
                    antiennes = self._antiennes_pascales()
                pas = 3 if self.trois_nocturnes else 9
                lignes = [[a if i % pas == 0 else '', p] for i, (a, (_, p)) in enumerate(zip(antiennes, lignes))]
                origine = f'du {JOURS[self.feria]}, antienne du temps pascal'
        if m := re.search(r'Ant Matutinum (\d+) special', self.regles):
            speciale = self.livret.propres[m[0].replace(' special', '')][0][0]
            # Au temps pascal elle ouvre le 3e nocturne
            rang_ligne = 6 if self.semaine.startswith('Pasc') else {11: 7, 12: 8}[int(m[1])]
            lignes = [[speciale if i == rang_ligne else a, p] for i, (a, p) in enumerate(lignes)]

        if self.trois_nocturnes:
            versets = [p or v for p, v in zip(propres, versets)]
            origine_versets = origine if any(propres) else origine_versets
        else:
            versets = versets[2:]
            if self.c.ident in ('12-24', '12-24/vigile'):
                versets = [self._psautier('Psalmi matutinum', 'Nat24 Versum')[0][0][3:]]
            elif len(lignes) == 3 or self.livret.chercher('Ant Matutinum', tout=False)[0]:
                n = 1 if len(lignes) == 3 else 3
                source = self.livret.chercher('Ant Matutinum', tout=False)[0]
                inscrits = [l[0][3:] for l in source if l[0].startswith('V. ')]
                valeur = inscrits[0] if inscrits else self.livret.chercher(f'Nocturn {n} Versum')[0]
                versets, origine_versets = ([valeur], origine) if valeur else (versets, origine_versets)
        return [Partie('psaumes', self._psaumes(lignes), origine),
                Partie('versets', tuple(Ligne(v) for v in versets), origine_versets), *self._lecons()]

    def _versets_du_psautier(self, psalmodie: list) -> tuple[list[str], str]:
        """Un par nocturne ; le dernier est du temps, et c'est lui qui se dit s'il n'y a qu'un nocturne."""
        versets = self._en_versets(psalmodie)
        rang = (self.feria - 1) % 3 + 1  # lundi et jeudi, mardi et vendredi, mercredi et samedi
        saison = 'Pasch' if self.temps == 'Pent' else self.temps
        saison = saison if self.du_temps or saison in ('Nat', 'Epi', 'Asc', 'Pasch') else ''
        if saison and (v := self._verset_du_temps(saison, 1 if self.feria == 0 else rang)):
            return versets[:2] + [v], TEMPS[saison]
        return versets, f'du {JOURS[self.feria]}'

    def _verset_du_temps(self, saison: str, n: int) -> Optional[str]:
        if saison == 'Asc':
            return self.livret.parties('Tempora/Pasc5-4').get(f'Nocturn {n} Versum')
        v = self._psautier('Psalmi matutinum', f'{saison} {n} Versum')
        return v and v[0][0][3:]

    @staticmethod
    def _en_versets(psalmodie: list) -> list[str]:
        return [l[0][3:] for l in psalmodie if l[0].startswith('V. ')][::2]

    def _versets_des_nocturnes(self, antiennes_propres: bool) -> list[Optional[str]]:
        return [self.livret.chercher(f'Nocturn {n} Versum')[0] for n in (1, 2, 3)]

    def _antiennes_pascales(self) -> list[str]:
        """Le dimanche : une seule antienne pour les neuf psaumes."""
        return self._psautier('Psalmi matutinum', 'Pasch0')[0][:1] * 9

    def _psaumes(self, lignes: list) -> tuple[Ligne, ...]:
        cantiques = donnees('psautier', self.rubriques)['Cantiques']
        return tuple(Ligne(a, cantiques.get(p.split('(')[0], p)) for a, p in lignes)

    # --- Leçons (RG 219-238) ---

    def _lecon_du_commun(self, n: int) -> tuple:
        nocturne = 'I' * ((n - 1) // 3 + 1)
        m = re.search(rf'in {len(nocturne)} Nocturno Lectiones ex (?:Commun[ei]|(C\d+\w*))(?: in)? (\d) loco', self.regles, re.I)
        nom = self.livret.commun
        if m and m[1]:
            nom = f'Commune/{m[1]}'
        if not nom:
            return None, ''
        section = f'Lectio{n}' + (f' in {m[2]} loco' if m and m[2] != '1' else '')
        return self.livret.parties(nom).get(section), etiquette(nom, '', self.rubriques)

    def _lecture(self, n: int) -> tuple:
        """Leçon n des offices à neuf leçons, et son origine."""
        if n <= 3:
            if livret := self._lectures_de_noel():
                return livret.propre(f'Lectio{n}')[0], "de l'Écriture occurrente"
            if re.search('Lectio1 tempora|scriptura1960', self.regles) and self.ecriture.propre(f'Lectio{n}')[0] \
                    and not self._homelie(self.ecriture):
                return self.ecriture.propre(f'Lectio{n}')[0], "de l'Écriture occurrente"
        if propre := self._lecon_propre(n):
            return propre, 'propre'
        if self.livret.lien == 'ex' or re.search(rf'in {(n - 1) // 3 + 1} Nocturno Lectiones ex', self.regles, re.I):
            lecon, origine = self._lecon_du_commun(n)
            if lecon:
                return lecon, origine
        if n <= 3:
            occurrente = self.ecriture.propre(f'Lectio{n}')[0]
            # Une homélie ne remplace pas l'Écriture : on prend alors le commun
            if occurrente and not self._homelie(self.ecriture):
                return occurrente, "de l'Écriture occurrente"
        return self._lecon_du_commun(n)

    def _lecon_propre(self, n: int) -> Optional[dict]:
        if n <= 3 and 'Lectio1 Quad' in self.regles and not self.careme_strict:
            return None  # leçons propres au Carême
        return self.livret.propre(f'Lectio{n}')[0]

    def _lectures_de_noel(self) -> Optional[Livret]:
        if re.search(r'Lectio1 (?:Oct|Temp)Nat', self.regles):
            return self.Livret('Sancti/12-25' if self.jour.month == 12 and self.jour.day < 29
                          else f'Tempora/Nat{self.jour.day:02d}', self.jour)
        return None

    @property
    def careme_strict(self) -> bool:
        return self.semaine.startswith('Quad') and not self.semaine.startswith('Quadp') \
            or self.semaine == 'Quadp3' and self.feria >= 3

    @staticmethod
    def _homelie(livret: Livret) -> bool:
        return 'homelie' in (livret.propre('Lectio1')[0] or {})

    def _repons(self, n: int) -> str:
        """Répons d'une leçon, propre, de l'Écriture occurrente ou du commun."""
        def occurrent() -> Optional[str]:
            return self.ecriture.propre(f'Responsory{n} 1960')[0] or self.ecriture.propre(f'Responsory{n}')[0]

        if propre := self.livret.propre(f'Responsory{n} 1960')[0]:
            return propre
        if re.search('Responsory Feria|scriptura1960', self.regles) and not self.livret.propre(f'Responsory{n}')[0]:
            return occurrent() or self.livret.chercher(f'Responsory{n}')[0] or ''
        livret = self._lectures_de_noel() if n <= 3 else None
        valeur = livret and livret.propre(f'Responsory{n}')[0] or self.livret.propre(f'Responsory{n}')[0]
        if not valeur and n <= 3 and self.livret.lien != 'ex' and not self._lecon_propre(1) \
                and not (self._homelie(self.ecriture) and self.c.nature == R.FETE):
            valeur = occurrent()
        return valeur or self.livret.chercher(f'Responsory{n}')[0] or ''

    @staticmethod
    def _ligne_de_lecon(lecon: Optional[dict], origine: str, suite: Optional[dict] = None) -> Ligne:
        """`suite` : la leçon qui lui est réunie."""
        lecon = lecon or {}
        ref, ref_suite = lecon.get('ref', ''), (suite or {}).get('ref', '')
        notes = [ref, ref_suite if ref_suite not in ref else '',
                 lecon.get('homelie') or (lecon.get('titre', '') if not lecon.get('ref') else '')]
        return Ligne(lecon.get('debut', ''), note=' ; '.join(n for n in notes if n),
                     origine=origine)

    def _lecons(self) -> list[Partie]:
        reunie = None
        if self.trois_nocturnes:
            lecons = [self._lecture(n) for n in range(1, 10)]
            rangs = list(range(1, 10))
        elif self.dominical and not self.semaine.startswith(('Pasc0', 'Pasc7')):
            # RG 220 : Écriture (2e et 3e leçons réunies), puis l'homélie
            lecons, rangs = [self._lecture(n) for n in (1, 2, 7)], [1, 3, 9]
            reunie = self._lecture(3)[0]
        elif self.c.nature == R.SAMEDI:
            # RG 222 : Écriture, et la leçon de la Vierge pour le mois
            mois = self.livret.chercher(f'Lectio M{self.jour.month:02d}')
            lecons, rangs = [(self.ecriture.propre(f'Lectio{n}')[0], "de l'Écriture occurrente") for n in (1, 2)] + [mois], [1, 3, 3]
            reunie = self.ecriture.propre('Lectio3')[0]
        elif self.c.nature == R.FETE and self.classe == 3:
            # RG 221 : Écriture (2e et 3e leçons réunies), puis la vie du saint
            vie = self.livret.propre('Lectio94')[0]
            vie = (vie, 'propre') if vie else self._lecture(4)
            lecons, rangs = [self._lecture(1), self._lecture(2), vie], [1, 3, 3]
            # Saint Raphaël a trois leçons de l'Écriture, déjà partagées
            reunie = None if 'ref' in (vie[0] or {}) else self._lecture(3)[0]
        else:
            lecons, rangs = [self._lecture(n) for n in (1, 2, 3)], [1, 2, 3]
        lignes = tuple(self._ligne_de_lecon(l, o, reunie if n == 1 else None) for n, (l, o) in enumerate(lecons))
        repons = [self._repons(n) for n in rangs]
        if self.te_deum:
            repons[-1] = 'Te Deum'
        return [Partie('lecons', lignes), Partie('repons', tuple(Ligne(r) for r in repons))]

    @property
    def te_deum(self) -> bool:
        """RG 237 et 238"""
        if self.des_defunts or self.triduum or 'no Te Deum' in self.regles:
            return False
        if self.c.nature == R.VIGILE:
            return self.semaine.startswith('Pasc')
        if self.dominical:
            return self.temps not in ('Adv', 'Quad', 'Quad5') and not self.semaine.startswith('Quadp') or not self.du_temps
        if self.c.nature == R.FERIE:
            return self.temps in ('Nat', 'Epi', 'Pasch', 'Asc', 'Pent') or 'Feria Te Deum' in self.regles
        return True

    # --- Laudes et vêpres ---

    def _psalmodie(self, heure: str, n: int) -> Partie:
        """heure : Laudes ou Vespera ; n : 1 premières vêpres, 2 laudes, 3 secondes vêpres."""
        origine = ''
        antiennes = None
        if n == 3:
            antiennes, origine = self.livret.propre('Ant Vespera 3')
            if not antiennes and not self.livret.propre('Ant Vespera')[0] and self.livret.lien == 'ex':
                antiennes, origine = self.livret.chercher('Ant Vespera 3')
        if not antiennes:
            antiennes, origine = self.livret.propre(f'Ant {heure}')
        if not antiennes and self.livret.lien == 'ex':
            antiennes, origine = self.livret.chercher(f'Ant {heure}')
        if origine == 'propre' and self.livret.lien == 'ex' and self.livret.commun in FETES:
            # Octave de Noël : le fichier du jour recopie les antiennes de la fête
            recopiees = [self.livret.parties(self.livret.commun).get(f'Ant {h}') for h in (heure, 'Vespera 3')]
            if [a for a, _ in antiennes] in [[a for a, _ in r] for r in recopiees if r]:
                origine = etiquette(self.livret.commun, self.livret.nom, self.rubriques)
        cle = f'Day{self.feria} {heure}'
        if heure == 'Laudes':
            cle += '2' if self.second_schema else '1'
        psalmodie = self._psautier('Psalmi major', cle)
        psaumes = [p for _, p in psalmodie]
        if antiennes and self.psaumes_du_dimanche and not antiennes[0][1]:
            psaumes = [p for _, p in self._psautier('Psalmi major', 'Day0 Laudes1' if heure == 'Laudes' else 'Day0 Vespera')]
        if not antiennes and heure == 'Laudes' and self.feria and self.temps == 'Adv' and 17 <= self.jour.day <= 23 \
                and self.jour.month == 12:
            antiennes, origine = self._psautier('Psalmi major', f'Day{self.feria} Laudes3'), 'des féries avant Noël'
        if antiennes:
            lignes = [[a, propre or p] for (a, propre), p in zip(antiennes, psaumes)]
            if heure == 'Vespera' and 'no Psalm5' not in self.regles:
                regles = self.regles + (' ; ' + self.livret.regles_du_commun if origine != 'propre' else '')
                if m := (n == 3 and re.search(r'Psalm5 Vespera3=(\d+)', regles, re.I)
                         or re.search(r'Psalm5 Vespera=(\d+)', regles, re.I)):
                    lignes[4][1] = m[1]
        else:
            lignes, origine = psalmodie, f'du {JOURS[self.feria]}'
        if self.semaine.startswith('Pasc') and self.livret.lien != 'ex' and not self.livret.propre(f'Ant {heure}')[0]:
            lignes = [['Allelúja' if i == 0 else '', p] for i, (_, p) in enumerate(lignes)]
            origine = f'du {JOURS[self.feria]}, antienne du temps pascal'
        return Partie('psaumes', self._psaumes(lignes), origine)

    def _capitule(self, heure: str) -> Optional[Partie]:
        if heure == 'Vespera 1' and (propre := self.livret.propre('Capitulum Vespera 1'))[0]:
            return self._en_partie('capitule', *propre)
        samedi = ' samedi' if self.feria == 6 else ''
        cles = [f'{s} {heure.split()[0]}{x}' for s in self._saison() for x in (samedi, '')]
        return self._partie('capitule', 'Capitulum Laudes', 'Major Special', cles)

    def _hymne(self, heure: str, n: int) -> Optional[Partie]:
        if n == 3:
            valeur, origine = self.livret.chercher('Hymnus Vespera 3')
            if valeur:
                return self._en_partie('hymne', valeur, origine)
        cles = [f'Hymnus {s} {heure}' for s in self._saison(f'Day{self.feria}')]
        if cles[-1] == 'Hymnus Day0 Laudes' and (self.semaine.startswith(('Epi', 'Quadp')) or self._dimanche_d_hiver):
            cles[-1] += ' hiemalis'
        return self._partie('hymne', f'Hymnus {heure}', 'Major Special', cles)

    def _au_lieu_du_capitule(self, heure: str) -> Optional[Partie]:
        """« Hæc dies » dans l'octave de Pâques, un verset au Triduum et pour les défunts : ni capitule ni hymne."""
        m = re.search(r'Capitulum Versum 2(?: ad (Laudes)( tantum)?)?', self.regles)
        if not m or m[2] and heure != 'laudes' or m[1] and heure not in ('laudes', 'vepres'):
            return None
        verset = self.antienne_ou_verset('verset', 'Versum', 2)
        return verset

    def laudes(self, memoires=()) -> list[Optional[Partie]]:
        return self._heure_majeure('laudes', 'Laudes', 2, memoires)

    def vepres(self, n: int, memoires=()) -> list[Optional[Partie]]:
        return self._heure_majeure('vepres', 'Vespera', n, memoires)

    def _heure_majeure(self, heure: str, latin: str, n: int, memoires) -> list[Optional[Partie]]:
        parties = [self._psalmodie(latin, n)]
        if verset := self._au_lieu_du_capitule(heure):
            parties.append(verset)
        elif not self.omis('Capitulum'):
            parties += [self._capitule('Vespera 1' if n == 1 else latin), self._hymne(latin, n),
                        self.antienne_ou_verset('verset', 'Versum', n)]
        parties.append(self._antienne_du_cantique(n))
        parties.append(self._christus(heure))
        if self.preces(heure):
            parties.append(Partie('preces', (Ligne('Preces feriáles'),), ORDINAIRE))
        parties.append(self.oraison(heure, n))
        if memoires:
            parties.append(Partie('memoires', tuple(memoires)))
        majeures = litanies_majeures(self.jour.year, avant_1960=self.rubriques != '1960')
        if heure == 'laudes' and self.jour == majeures:         # RG 84
            parties.append(Partie('litanies', (Ligne('Litaníæ Sanctórum'),), "s'il n'y a pas de procession"))
        return parties

    def _antienne_du_cantique(self, n: int) -> Optional[Partie]:
        if self.du_temps and self.temps == 'Adv' and self.jour.month == 12:
            jour = self.jour if n != 1 else self.jour - timedelta(1)
            cle = f'Adv Ant {jour.day}' + ('L' if n == 2 else '')
            if self._psautier('Major Special', cle) and (n == 2 or 17 <= jour.day <= 23):
                return self._en_partie('cantique', self._psautier('Major Special', cle), 'des grandes antiennes' if n != 2 else 'propre')
        return self.antienne_ou_verset('cantique', 'Ant', n)

    def preces(self, heure: str) -> bool:
        """RG 260 : mercredis et vendredis de l'Avent, du Carême et de la Passion ; Quatre-Temps."""
        if self.c.nature != R.FERIE or self.omis('Preces'):
            return False
        quatre_temps = self.livret.nom.startswith('Tempora/093-') or self.semaine in ('Adv3', 'Quad1') and self.feria in (3, 5, 6)
        if self.feria == 6:
            return quatre_temps and heure == 'laudes'
        return self.feria in (3, 5) and (quatre_temps or self.temps in ('Adv', 'Quad', 'Quad5')
                                        or self.semaine == 'Quadp3')

    # --- Oraison et mémoires ---

    def _christus(self, heure: str) -> Optional[Partie]:
        """Au Triduum, avant l'oraison ; plus long chaque jour, il cesse après none le Samedi saint."""
        if not self.triduum or self.feria == 6 and heure in ('vepres', 'complies'):
            return None
        fin = {4: '', 5: ', mortem autem crucis', 6: ', mortem autem crucis… super omne nomen'}[self.feria]
        texte = f'Christus factus est pro nobis obédiens usque ad mortem{fin}'
        return Partie('christus', (Ligne(texte, note='puis Pater noster en silence'),), 'propre')

    def oraison(self, heure: str, n: int = 2) -> Optional[Partie]:
        texte, origine = self._oraison(n)
        return texte and Partie('oraison', (Ligne(texte),), origine)

    def _oraison(self, n: int = 2) -> tuple:
        livret = self.livret
        dominicale = 'Oratio Dominica' in self.regles or (
            self.semaine == 'Epi1' and 'Infra octavam Epiphaniæ' in self.regles)
        if dominicale:
            livret = self._dimanche()
        elif self.feria and livret.propre('OratioW')[0] and self.classe > 2:
            return livret.propre('OratioW')
        for section in ('Oratio',) if livret.propre('Oratio')[0] and not livret.propre(f'Oratio {n}')[0] else (f'Oratio {n}', 'Oratio'):
            valeur, origine = livret.propre(section)
            if valeur:
                return self._nommer(valeur), 'du dimanche' if dominicale else origine
        for section in (f'Oratio {n}', f'Oratio {4 - n}', 'Oratio', 'Oratio 3', 'Oratio 2'):
            valeur, origine = livret.chercher(section)
            if valeur:
                return self._nommer(valeur), origine
        if self.du_temps:
            dimanche = self._dimanche()
            for section in ('OratioW', 'Oratio', 'Oratio 2'):
                if valeur := dimanche.propre(section)[0]:
                    return valeur, 'du dimanche'
        return None, ''

    def _dimanche(self) -> Livret:
        nom = 'Epi1-0a' if self.semaine.startswith(('Epi1', 'Nat')) else f'{self.semaine}-0'
        return self.Livret(donnees('temporal', self.rubriques).get(nom, {}).get('source', f'Tempora/{nom}'), self.jour)

    def _nommer(self, texte: str) -> str:
        noms = (self.livret.propre('Name')[0] or '').split('\n')
        nom = noms[0].rpartition('=')[2].strip()
        return re.sub(r'N\.(?: et N\.)?', nom, texte) if nom else texte

    def memoire(self, titre: str, n: int) -> Ligne:
        """Antienne, verset et oraison d'une commémoraison (RG 251)."""
        if self.sans_propre and not self.livret.commun:
            return Ligne(note=titre)
        morceaux = [self._antienne_du_cantique(n), self.antienne_ou_verset('verset', 'Versum', n)]
        texte = [f'Ant. {morceaux[0].texte}' if morceaux[0] else '', f'℣. {morceaux[1].texte}' if morceaux[1] else '',
                 f'Or. {self._oraison(n)[0]}' if self._oraison(n)[0] else '']
        return Ligne(' — '.join(t for t in texte[2 * self.c.inseparable:] if t), note=titre)

    # --- Petites heures et complies ---

    def petite_heure(self, heure: str) -> list[Optional[Partie]]:
        latin = PETITES[heure]
        parties = []
        if not self.omis('Hymnus'):
            hymne = self._psautier('Prima Special' if heure == 'prime' else 'Minor Special', f'Hymnus {latin}')
            if heure == 'tierce' and self.semaine == 'Pasc7':
                hymne = 'Veni, Creátor Spíritus'
            parties.append(Partie('hymne', (Ligne(hymne),), ORDINAIRE))
        parties.append(self._psaumes_de_petite_heure(heure, latin))
        if verset := self._au_lieu_du_capitule(heure):
            parties.append(verset)
        elif not self.omis('Capitulum'):
            parties += self._capitule_de_prime() if heure == 'prime' else self._capitule_de_petite_heure(latin)
        parties.append(self._christus(heure))
        if heure == 'prime' and not self.triduum:
            texte = 'Súpplices, Dómine, pro animábus' if self.des_defunts else 'Dómine Deus omnípotens, qui ad princípium'
            parties.append(Partie('oraison', (Ligne(texte),), ORDINAIRE))
        else:
            parties.append(self.oraison(heure))
        if heure == 'prime' and not self.omis('Lectio') and not self.des_defunts:
            parties.append(self._lecon_breve())
        return parties

    def _lecon_breve(self) -> Partie:
        saison = self.temps or 'Per Annum'
        return self._en_partie('lecon_breve', self._psautier('Prima Special', saison), TEMPS.get(saison, "pendant l'année"))

    @property
    def petites_heures_festives(self) -> bool:
        """RG 167 : aux fêtes de 1re classe, psaumes du dimanche sous les antiennes de laudes."""
        return self.classe == 1

    def _psaumes_de_prime(self, psaumes: list[str]) -> list[str]:
        """Le psautier garde entre crochets le quatrième psaume, qui ne se dit plus en 1960."""
        psaumes = [p for p in psaumes if p[0] != '[']
        if psaumes[0] == '117' and (self.second_schema or 'Prima=53' in self.regles
                                    or self.petites_heures_festives and self.psaumes_du_dimanche and not self.dominical):
            psaumes[0] = '53'
        return psaumes

    def _psaumes_de_petite_heure(self, heure: str, latin: str) -> Partie:
        if speciaux := self.livret.propre(f'Special {latin}')[0]:
            return Partie('psaumes', tuple(Ligne(psaume=p) for p in speciaux), 'propre, sans antienne')
        festif = self.petites_heures_festives and self.psaumes_du_dimanche or bool(
            re.search('Psalmi minores Dominica', self.regles)) or self.feria == 0
        if re.search('horas1960 feria', self.regles, re.I) and self.feria:
            festif = False
        jour = 0 if festif else self.feria
        lignes = self._psautier('Psalmi minor', latin)
        antienne, psaumes = lignes[2 * jour][0], lignes[2 * jour + 1][1]
        origine = f'du {JOURS[jour]}'
        rang = {'prime': 0, 'tierce': 1, 'sexte': 2, 'none': 4}[heure]
        saison = {'Asc': 'Pasch', 'Pent': 'Pasch'}.get(self.temps, self.temps)
        if (self.du_temps or self.semaine.startswith('Pasc')) and saison in ('Adv', 'Quad', 'Quad5', 'Pasch'):
            cle = self.semaine if saison == 'Adv' else saison
            if saison == 'Adv' and self.feria and 17 <= self.jour.day <= 23 and self.jour.month == 12:
                cle = f'Adv4{self.feria + 1}'
            antienne, origine = self._psautier('Psalmi minor', cle)[rang][0], f'{origine}, antienne {TEMPS[saison]}'
        propre, d_ou = self.livret.propre(f'Ant {latin}')
        if not propre and self.petites_heures_festives and re.search(
                'Antiphonas horas', self.regles + self.livret.regles_du_commun, re.I):
            # RG 167 : 1re, 2e, 3e et 5e antiennes des laudes
            laudes, d_ou = self.livret.chercher('Ant Laudes', tout=False)
            propre = laudes and [laudes[rang]]
        if propre:
            antienne, origine = propre[0][0], f'psaumes du {JOURS[jour]}, antienne {d_ou}'
        if 'Minores sine Antiphona' in self.regles:
            antienne, origine = '', f'psaumes du {JOURS[jour]}, sans antienne'
        psaumes = psaumes.split(',')
        if heure == 'prime':
            psaumes = self._psaumes_de_prime(psaumes)
        if heure == 'prime' and self.symbole_d_athanase:
            psaumes.append('Canticum Quicumque, symbole de saint Athanase')
        return Partie('psaumes', tuple(Ligne(antienne if i == 0 else '', p) for i, p in enumerate(psaumes)), origine)

    @property
    def symbole_d_athanase(self) -> bool:
        """RG 203 : à prime de la Trinité."""
        return self.semaine == 'Pent01' and self.feria == 0

    _capitule_du_psautier = 'Dominica'
    SOIRS_DU_TRIDUUM = {(4, 'vepres'): 'omises par ceux qui assistent à la messe du soir',
                        (5, 'vepres'): 'omises par ceux qui assistent à l’action liturgique',
                        (6, 'complies'): 'seulement pour ceux qui n’assistent pas à la vigile pascale'}

    def _capitule_de_prime(self) -> list[Partie]:
        capitule = self._en_partie('capitule', self._psautier('Prima Special', self._capitule_du_psautier), ORDINAIRE)
        saison, origine = self._verset_de_prime()
        if not saison:
            saison, origine = self._psautier('Prima Special', f'Responsory {self.temps}'), TEMPS.get(self.temps, '')
        lignes = [Ligne(self._psautier('Prima Special', 'Responsory'), note=f"℣. {saison or 'Qui sedes ad déxteram Patris'}")]
        return [capitule, Partie('repons_bref', tuple(lignes), origine or ORDINAIRE),
                Partie('verset', (Ligne(self._psautier('Prima Special', 'Versum')),), ORDINAIRE)]

    def _verset_de_prime(self) -> tuple:
        """Le verset propre de l'office au répons bref de prime, et son origine."""
        dox = re.search(r'Doxology=(\w+)', self.regles + ' ' + self.livret.regles_du_commun)
        if self.temps == 'Adv' and not self.c.de_la_vierge:
            dox = None  # RG 244 : le verset du temps
        if propre := self.livret.chercher('Versum Prima')[0]:
            return propre, 'propre'
        if dox and dox[1] not in self.DOXOLOGIES_SANS_VERSET:
            return self._psautier('Prima Special', f'Responsory {dox[1]}'), 'propre'
        return None, ''

    def _capitule_de_petite_heure(self, latin: str) -> list[Optional[Partie]]:
        # RG 167 et 169 : la férie d'une fête garde son psautier, le reste vient de la fête
        saison = self._saison()
        return [self._partie('capitule', 'Capitulum Laudes' if latin == 'Tertia' else f'Capitulum {latin}',
                             'Minor Special', [f'{s} {latin}' for s in saison]),
                self._partie('repons_bref', f'Responsory Breve {latin}', 'Minor Special',
                             [f'Responsory breve {s} {latin}' for s in saison]),
                self._partie('verset', f'Versum {latin}', 'Minor Special', [f'Versum {s} {latin}' for s in saison])]

    def complies(self, du_dimanche: bool, soir: date) -> list[Optional[Partie]]:
        jour = 0 if du_dimanche else feria(soir)
        lignes = self._psautier('Psalmi minor', 'Completorium')
        antienne, psaumes = lignes[2 * jour][0], lignes[2 * jour + 1][1].split(',')
        origine = f'du {JOURS[jour]}'
        s = self.semaine
        if s.startswith('Pasc'):
            antienne, origine = 'Allelúja, allelúja, allelúja', f'{origine}, antienne du temps pascal'
        if 'Minores sine Antiphona' in self.regles:
            antienne = ''
        if self.des_defunts:
            antienne, psaumes, origine = '', ['122', '141', '142'], 'des défunts'
        parties = []
        if not (self.triduum or self.des_defunts):
            parties.append(self._en_partie('lecon_breve', self._psautier('Minor Special', 'Lectio Completorium'), ORDINAIRE))
        parties.append(Partie('psaumes', tuple(Ligne(antienne if i == 0 else '', p) for i, p in enumerate(psaumes)), origine))
        if not self.omis('Hymnus'):
            parties += [Partie('hymne', (Ligne(self._psautier('Minor Special', 'Hymnus Completorium')),), ORDINAIRE),
                        self._en_partie('capitule', self._psautier('Minor Special', 'Completorium'), ORDINAIRE),
                        Partie('repons_bref', (Ligne(self._psautier('Minor Special', 'Responsory Completorium')),), ORDINAIRE),
                        Partie('verset', (Ligne(self._psautier('Minor Special', 'Versum 4')),), ORDINAIRE)]
        if self.des_defunts:
            parties.append(Partie('oraison', (Ligne('Propitiáre, quǽsumus, Dómine, animábus'),), 'des défunts'))
        elif self.triduum:
            parties += [self._christus('complies'), Partie('oraison', (Ligne('Vísita, quǽsumus, Dómine'),), ORDINAIRE)]
        else:
            antienne = 'Allelúja, allelúja, allelúja, allelúja, puis Hæc dies' if s == 'Pasc0' else self._psautier('Minor Special', 'Ant 4')
            parties += [Partie('cantique', (Ligne(antienne),), ORDINAIRE),
                        Partie('oraison', (Ligne('Vísita, quǽsumus, Dómine'),), ORDINAIRE),
                        Partie('finale', (Ligne(self._antienne_finale(soir)),), ORDINAIRE)]
        return parties

    def _antienne_finale(self, soir: date) -> str:
        """Antienne de la Vierge, après complies ; elle change aux premières vêpres."""
        if self.semaine.startswith('Pasc'):
            return 'Regína cæli'
        if self.semaine.startswith(('Adv', 'Nat')) or soir < date(soir.year, 2, 2):
            return 'Alma Redemptóris Mater'
        return 'Ave, Regína cælórum' if soir < paques(soir.year) else 'Salve, Regína'


# --- La journée -------------------------------------------------------------------------------

@dataclass(frozen=True)
class Soir:
    """Les vêpres, du jour ou du lendemain."""
    office: Office
    memoires: tuple[Ligne, ...] = ()
    complies_du_dimanche: bool = False
    psaumes: Optional[Office] = None            # vêpres du lendemain à partir du capitule : l'office qui donne les psaumes

    @property
    def premieres(self) -> bool:
        return self.office.veille

    @property
    def forme(self) -> str:
        if not self.premieres:
            return ''
        return ('Psaumes du jour, puis du capitule : ' if self.psaumes else 'Premières vêpres : ') + self.office.c.titre


def _soir(journee: R.Journee, lendemain: R.Journee) -> Soir:
    jour, demain, vepres = journee.jour, lendemain.jour, R.vepres(journee, lendemain)
    office = Office(vepres.office, demain, veille=True) if vepres.du_lendemain else Office(journee.office, jour)
    # Une mémoire du soir est celle du lendemain (premières vêpres) ou celle du jour (secondes)
    memoires = []
    for c in vepres.commemoraisons:
        de_demain = c.celebration.ident in {c.ident for c in (lendemain.office, lendemain.dimanche) if c} \
            and c.celebration.ident != journee.office.ident
        memoires.append(Office(c.celebration, demain if de_demain else jour, veille=de_demain).memoire(c.titre, 1 if de_demain else 3))
    # RG 167 et 168 : complies du dimanche aux fêtes de 1re et 2e classe
    du_dimanche = not office.dominical and office.c.classe <= 2 and (
        office.psaumes_du_dimanche or 'Psalmi minores Dominica' in office.regles)
    return Soir(office, tuple(memoires), du_dimanche)


def dire(office: Office, memoires: list[Ligne], soir: Soir) -> dict[str, list[Partie]]:
    """Heure -> parties, dans l'ordre où elles se disent. `memoires` : celles de laudes."""
    resultat = {'matines': office.matines(), 'laudes': office.laudes(memoires)}
    resultat |= {heure: office.petite_heure(heure) for heure in PETITES}
    resultat['vepres'] = soir.office.vepres(1 if soir.premieres else 3, soir.memoires)
    if soir.psaumes:
        resultat['vepres'][0] = soir.psaumes.vepres(3)[0]
    resultat['complies'] = soir.office.complies(soir.complies_du_dimanche, office.jour)
    return {heure: [p for p in parties if p and p.lignes] for heure, parties in resultat.items()}


def preparer(journee: R.Journee, lendemain: R.Journee) -> tuple[Office, Soir, dict[str, list[Partie]]]:
    office, soir = Office(journee.office, journee.jour), _soir(journee, lendemain)
    laudes = [Office(c.celebration, journee.jour).memoire(c.titre, 2) for c in journee.commemoraisons]
    return office, soir, dire(office, laudes, soir)


def heures(journee: R.Journee, lendemain: R.Journee) -> dict[str, list[Partie]]:
    return preparer(journee, lendemain)[2]


# --- Mise en forme ----------------------------------------------------------------------------

NOMS = {'invitatoire': 'Invitatoire', 'hymne': 'Hymne', 'psaumes': 'Psaumes', 'versets': 'Verset', 'lecons': 'Leçons',
        'capitule': 'Capitule', 'repons_bref': 'Répons bref', 'verset': 'Verset', 'oraison': 'Oraison',
        'christus': 'Avant l’oraison', 'memoires': 'Mémoires', 'preces': 'Prières', 'lecon_breve': 'Leçon brève',
        'finale': 'Antienne à la Sainte Vierge', 'litanies': 'Litanies', 'suffrage': 'Suffrage'}
CANTIQUES = {'laudes': 'Benedictus', 'vepres': 'Magnificat', 'complies': 'Nunc dimittis'}
NOCTURNES = ('1er nocturne', '2e nocturne', '3e nocturne')


def _compte(n: int, nom: str) -> str:
    return f'{n} {nom}' + 's' * (n > 1)


def presenter(journee: R.Journee, lendemain: R.Journee) -> dict:
    return mettre_en_forme(*preparer(journee, lendemain))


def mettre_en_forme(office: Office, soir: Soir, du_jour: dict[str, list[Partie]]) -> dict:
    """
    La journée prête à afficher :
        hours   [{'id', 'name', 'form', 'parts': [{'name', 'source', 'lines': [ligne]}]}]
                ligne : 'text' et, s'il y a lieu, 'heading', 'psalm', 'note', 'source', 'response'
        notices avertissements : ce que les données ne permettent pas de dire, allelúja du temps pascal
    """
    oraison = next((p.texte for p in du_jour['laudes'] if p.code == 'oraison'), None)
    resultat = []
    for heure, parties in du_jour.items():
        repons = next((p.lignes for p in parties if p.code == 'repons'), ())
        blocs = []
        for p in parties:
            if p.code == 'repons':
                continue
            lignes, source = [_ligne(l) for l in p.lignes], p.origine
            if p.code == 'lecons':
                if len({l.origine for l in p.lignes}) == 1:
                    source = p.lignes[0].origine
                    lignes = [{k: v for k, v in ligne.items() if k != 'source'} for ligne in lignes]
                for ligne, r in zip(lignes, repons):
                    if r.texte:
                        ligne['response'] = r.texte
            if p.code == 'oraison' and p.texte == oraison and heure != 'laudes':
                lignes = [{'text': '', 'note': 'Comme à laudes'}]
            if p.code in ('memoires', 'suffrage'):
                lignes = [{'heading': l.note, 'text': l.texte or 'Au propre du diocèse'} for l in p.lignes]
            if heure == 'matines' and p.code in ('psaumes', 'versets', 'lecons') and len(repons) == 9:
                pas = max(1, len(lignes) // 3)
                for n, titre in enumerate(NOCTURNES):
                    if n * pas < len(lignes):
                        lignes[n * pas]['heading'] = titre
            nom = f'Antienne de {CANTIQUES[heure]}' if p.code == 'cantique' else NOMS[p.code]
            blocs.append({'name': nom + 's' * (p.code == 'versets' and len(lignes) > 1), 'source': source, 'lines': lignes})
        forme = ''
        if heure == 'matines':
            psaumes = next(len(p.lignes) for p in parties if p.code == 'psaumes')
            forme = ', '.join((_compte(3 if len(repons) == 9 else 1, 'nocturne'), _compte(psaumes, 'psaume'), _compte(len(repons), 'leçon')))
        elif heure == 'laudes' and office.second_schema:
            forme = 'Laudes II'
        elif heure == 'vepres' and soir.premieres:
            forme = soir.forme
        elif office.triduum:
            forme = office.SOIRS_DU_TRIDUUM.get((office.feria, heure), '')
        resultat.append({'id': heure, 'name': HEURES[heure], 'form': forme, 'parts': blocs})

    notices = list(dict.fromkeys(filter(None, map(_reserve, (office, soir.office)))))
    if office.semaine.startswith('Pasc'):  # RG 183, 195, 206 et 229
        notices.append('Temps pascal : Allelúja s’ajoute aux antiennes, aux versets et aux répons qui n’en ont pas.')
    return {'hours': resultat, 'notices': notices}


def _ligne(l: Ligne) -> dict:
    psaume = f'Ps. {l.psaume}' if l.psaume[:1].isdigit() else l.psaume
    champs = {'psalm': psaume, 'note': l.note, 'source': l.origine}
    return {'text': l.texte} | {k: v for k, v in champs.items() if v}


def _reserve(office: Office) -> str:
    if not office.sans_propre:
        return ''
    commun = office.livret.commun
    debut = f'Le propre de « {office.c.titre} » n’est pas dans les données : '
    return debut + (f'ses parties viennent {etiquette(commun, "")}. Vérifiez le propre du diocèse.' if commun
                    else 'consultez le propre du diocèse.')
