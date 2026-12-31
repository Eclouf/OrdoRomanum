# -*- encoding:utf-8 -*-
"""
    Office du jour selon les rubriques de 1955, calendrier universel.

    Lit models/do/1955 (données de Divinum Officium, voir scripts/import_divinum_officium.py), y ajoute ce que le
    missel de 1957 porte et que ces données n'ont pas, et laisse Rubriques1955 décider.
    Office1955 et Messe1955 donnent ensuite ce qu'il faut dire à chaque heure et à la messe ; Abrege1960 le résume.
"""
import json
import re
from dataclasses import replace
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from controllers import Abrege1960, Messe1955, Messe1960, Office1955, Office1960
from controllers import Rubriques1955 as R
from controllers.ControllerManager import ControllerManager
from controllers.Office1960 import avent, feria, litanies_majeures, paques, semaine
from controllers.Rubriques1960 import BLANC, NOIR, ROSE, ROUGE, VIOLET, couleur_du_temps

DONNEES = Path(__file__).resolve().parent.parent / 'models' / 'do'

# --- Ce que les tables d'« Additiones et Variationes » disent des fêtes -------------------------

SOLENNELLES = {'12-25', '01-01', '01-06', 'Pasc5-4', 'Pent01-0', 'Pent01-4', 'Pent02-5', '10-DU', '05-03', '12-08', '02-02',
               '03-25', '08-15', '09-08', '09-29', '06-24', '03-19', '05-01', '11-30', '12-21', '12-27', '02-24', '05-11',
               '06-29', '07-25', '08-24', '09-21', '10-28', '12-26', '12-28', '07-26', '08-10', '08-16', '11-01'}
SECONDAIRES = {'07-01', 'Nom', '05-03', '09-15', '10-07', '10-11', '09-14', '02-11', 'Quad5-5', '07-16', '09-12', '09-24',
               '05-08', '01-18', '02-22', '01-25', '06-30', '05-06', '09-17', '08-03'}
DU_SEIGNEUR = {'12-25', '01-01', '01-06', '01-13', 'Nom', 'Epi1-0', 'Pasc5-4', 'Pent01-0', 'Pent01-4', 'Pent02-5', '10-DU',
               '05-03', '07-01', '08-06', '09-14', '11-09', '11-18'}
PERSONNES = {
    R.VIERGE: {'02-02', '02-11', '03-25', 'Quad5-5', '05-31', '07-02', '07-16', '08-05', '08-15', '08-22', '09-08', '09-12',
               '09-15', '09-24', '10-07', '10-11', '11-21', '12-08'},
    R.ANGES: {'03-24', '05-08', '09-29', '10-02', '10-24'},
    R.JEAN_BAPTISTE: {'06-24', '08-29'},
    R.JOSEPH: {'03-19', '05-01'},
    R.APOTRES: {'01-18', '01-25', '02-22', '02-24', '05-06', '05-11', '06-11', '06-29', '06-30', '07-25', '08-01', '08-24',
                '09-21', '10-28', '11-30', '12-21', '12-27'},
    R.EVANGELISTES: {'04-25', '10-18'},
}

# --- Le missel de 1957 --------------------------------------------------------------------------

# « Et fit Commemoratio S. Pauli Apostoli, ante omnes alias Commemorationes »
PIERRE, PAUL = (R.Celebration(f'{nom}/mémoire', f'Saint {nom}, Apôtre', R.SANS_OFFICE, R.MEMOIRE, R.APOTRES)
                for nom in ('Pierre', 'Paul'))
INSEPARABLES = {'01-18': PAUL, '01-25': PIERRE, '02-22': PAUL, '06-30': PIERRE, '08-01': PAUL}
# Portées au calendrier de 1957, gardées par le décret, absentes de ces données : prises dans celles de 1954
DE_1954 = (('sanctoral', '06-28', 'Sancti/06-28r'), ('temporal', 'Quad5-5', 'Tempora/Quad5-5'))
FERIES_MAJEURES = re.compile(r'Adv\d-[1-6]|Quadp3-[4-6]|Quad[1-5]-[1-6]|093-[356]|Pasc5-1')
PRIVILEGIEES = re.compile(r'Quadp3-3|Quad6-[1-6]|Pasc[07]-[1-6]')
DIMANCHES_DE_1RE = re.compile(r'Adv\d-0|Quad\d-0|Pasc[017]-0')     # CN II, 3
DIMANCHES_DE_2DE = re.compile(r'Quadp\d-0')

# --- Titres ---------------------------------------------------------------------------------------

# Titres absents ou fautifs dans les données françaises de Divinum Officium
TITRES = {
    'Sancti/01-13': 'Commémoraison du Baptême de Notre-Seigneur Jésus-Christ',
    'Sancti/01-29': 'Saint François de Sales, Évêque, Confesseur et Docteur de l’Église',
    'Sancti/02-15': 'Saints Faustin et Jovite, Martyrs', 'Sancti/03-04cc': 'Saint Lucius Ier, Pape et Martyr',
    'Sancti/04-11': 'Saint Léon Ier, Pape, Confesseur et Docteur de l’Église',
    'Sancti/05-11r': 'Saints Philippe et Jacques, Apôtres', 'Sancti/06-30': 'Commémoraison de saint Paul, Apôtre',
    'Sancti/06-12': 'Saint Jean de Saint-Facond, Confesseur',
    'Sancti/08-13': 'Saints Hippolyte et Cassien, Martyrs',
    'Sancti/08-16': 'Saint Joachim, Père de la Bienheureuse Vierge Marie, Confesseur',
    'Tempora/Quad3-0': '3e dimanche de Carême',
}
# Titres que Divinum Officium n'a pas en français : ceux des fiches de l'ordo
FICHES = {'Tempora/Pasc3-0r': 'sun_easter_3', 'Tempora/Pent01-0r': 'sun_pentecost_1', 'Tempora/Pent03-0r': 'sun_pentecost_3',
          'Tempora/Pent06-0': 'sun_pentecost_6', 'Tempora/Quad6-6r': 'sat_lent_6', 'Sancti/07-16sab': 'sat_bmv'}
SAINTE = re.compile(r', (?:Vierge|Veuve|Martyre|Pénitente|Reine)\b')


def developper(titre: str) -> str:
    """« S. Agnès, Vierge et Martyre » -> « Sainte Agnès, Vierge et Martyre »"""
    if titre.startswith('S. ') and SAINTE.search(titre):
        titre = 'Sainte' + titre[2:]
    for abrege, plein in (('B. V. M.', 'Bienheureuse Vierge Marie'), ('T.S.', 'Très Sainte'), ('Bse', 'Bienheureuse')):
        titre = titre.replace(abrege, plein)
    titre = re.sub(r'\b[Ss]s\.', 'saints', titre)
    titre = re.sub(r'\bSt(es?)\b', lambda m: 'saint' + m[1], titre)
    titre = re.sub(r'\bS\. ', 'saint ', titre)
    return titre[:1].upper() + titre[1:]


# --- Rites et couleurs ------------------------------------------------------------------------------

RITES = {R.PREMIERE: ('Double de 1re classe', 'D. 1re cl.'), R.SECONDE: ('Double de 2e classe', 'D. 2e cl.'),
         R.MAJEUR: ('Double majeur', 'D. maj.'), R.DOUBLE: ('Double', 'Double'), R.SIMPLE: ('Simple', 'Simple')}


def rite(c: R.Celebration) -> tuple[str, str]:
    """Rite en toutes lettres, puis en abrégé pour la liste."""
    if c.nature == R.DIMANCHE:
        return {R.PREMIERE: ('Dimanche de 1re classe', '1re cl.'), R.SECONDE: ('Dimanche de 2e classe', '2e cl.')}.get(
            c.rite, ('Dimanche', ''))
    if c.nature == R.FERIE:
        return ('Férie privilégiée', 'Fér. priv.') if c.privilegiee else \
            ('Férie majeure', 'Fér. maj.') if c.majeure else ('Férie', '')
    if c.nature == R.VIGILE:
        return ('Vigile privilégiée', 'Vig. priv.') if c.privilegiee else ('Vigile', 'Vigile')
    if c.nature == R.SAMEDI:
        return RITES[R.SIMPLE]
    return RITES[c.rite]


BLANCS = {'01-18', '01-25', '02-22', '08-01', '12-27'}      # fêtes d'Apôtres qui ne sont pas celles de leur martyre
ROUGES = {'05-03', '05-06', '07-01', '08-29', '09-14'}


def couleur(c: R.Celebration, jour: date) -> int:
    """Rubriques générales du missel (édition de 1957), titre XVIII."""
    if c.ident in (R.DEFUNTS, 'Quad6-5'):
        return NOIR
    if c.ident in ('Adv3-0', 'Quad4-0'):
        return ROSE
    if c.ident == '12-28':
        return ROUGE if feria(jour) == 0 else VIOLET
    if c.ident in ROUGES:
        return ROUGE
    if c.nature == R.FETE:
        if c.ident in BLANCS or c.personne not in (R.APOTRES, R.EVANGELISTES, R.SAINTS):
            return BLANC
        return ROUGE if c.personne != R.SAINTS or re.search('[Mm]artyr', c.titre) else BLANC
    if c.nature == R.SAMEDI or c.nature == R.OCTAVE and not c.privilegiee or c.ident == 'Pasc5-3':
        return BLANC
    if c.nature == R.VIGILE and c.ident != 'Pasc6-6' or c.nature == R.FERIE and c.majeure:
        return VIOLET
    p = paques(jour.year)
    return couleur_du_temps(jour, p - timedelta(63), p, p + timedelta(49), avent(jour.year))


# --- Des données aux célébrations -------------------------------------------------------------------

@lru_cache(maxsize=None)
def donnees(nom: str, rubrique: str = '1955') -> dict:
    return json.loads((DONNEES / rubrique / f'{nom}.json').read_text(encoding='utf-8'))


def _de_1954(nom: str, code: str) -> dict:
    source = next(s for n, c, s in DE_1954 if (n, c) == (nom, code))
    entrees = donnees(nom, '1954')[code]
    return next(e for e in (entrees if isinstance(entrees, list) else [entrees]) if e['source'] == source)


def _personne(ident: str) -> int:
    if ident in DU_SEIGNEUR:
        return R.SEIGNEUR
    return next((p for p, fetes in PERSONNES.items() if ident in fetes), R.SAINTS)


def _rite(entree: dict) -> int:
    """« Duplex I classis », « Duplex 2 class » : le rite écrit, car le nombre qui l'accompagne sert aux calculs d'ailleurs."""
    rang = entree['rang']
    if not rang.startswith('Duplex'):
        return R.SIMPLE if rang == 'Semiduplex' else R.SANS_OFFICE      # CN II, 20 et 21
    if m := re.search(r'\b(II|I|2|1)(?:nd|\.)? ?class', rang, re.I):
        return R.PREMIERE if m[1] in ('I', '1') else R.SECONDE
    return R.MAJEUR if 'majus' in rang else R.DOUBLE


class Ordo1955:
    """Mêmes méthodes que controllers.Ordinarium.Ordination ; seul le calendrier universel existe en 1955."""
    rubrique, regles = '1955', R

    def __init__(self) -> None:
        cm = ControllerManager()
        self.temporal_ctrl = cm.get_temporal_ctrl()
        self.sanctoral_ctrl = cm.get_sanctoral_ctrl()
        self.diocese_ctrl = cm.get_diocese_ctrl()
        self._annee = lru_cache(maxsize=16)(lambda annee: self.regles.Annee(annee, lru_cache(maxsize=400)(self._celebrations)))

    # --- Célébrations d'un jour ---

    def _titre(self, entree: dict, ident: str) -> str:
        source = entree['source']
        if source in TITRES:
            return TITRES[source]
        if source in FICHES:
            return self.temporal_ctrl.get_by_id(FICHES[source])['title']
        if not entree['titre'] and re.fullmatch(r'\d\d-\d\d', ident):
            return self.sanctoral_ctrl.get_fest(datetime(2001, int(ident[:2]), int(ident[3:])))['title']
        return developper(entree['titre'])

    def _fete(self, ident: str, entree: dict, **options) -> R.Celebration:
        r = _rite(entree)
        inseparable = INSEPARABLES.get(ident)
        return replace(R.Celebration(
            ident, self._titre(entree, ident), r, R.MEMOIRE if r == R.SANS_OFFICE else R.FETE, _personne(ident),
            ident in SOLENNELLES, ident in SECONDAIRES, toujours=r == R.PREMIERE,
            inseparables=(inseparable,) if inseparable else (), fiche=entree), **options)

    def _dimanche(self, code: str, entree: dict, jour: date) -> R.Celebration:
        premiere = bool(DIMANCHES_DE_1RE.fullmatch(code))
        rite_ = R.PREMIERE if premiere else R.SECONDE if DIMANCHES_DE_2DE.fullmatch(code) else R.DOUBLE
        return R.Celebration(code, self._titre(entree, code) + self._repris(code, jour), rite_, R.DIMANCHE,
                             privilegiee=premiere, toujours=True, fiche=entree)

    @staticmethod
    def _repris(code: str, jour: date) -> str:
        """RB IV, 4 : les dimanches que l'Épiphanie n'a pas eus se reprennent en novembre."""
        return ', repris après la Pentecôte' if code.startswith('Epi') and jour.month > 6 else ''

    def _du_temps(self, jour: date) -> list[R.Celebration]:
        s, f, temporal = semaine(jour), feria(jour), donnees('temporal')
        fixe = f'{jour:%m-%d}'
        if s.startswith('Nat'):
            return self._temps_de_noel(jour, fixe, f)
        code = f'{s}-{f}'
        if s == 'Epi1' and jour.day <= 13:
            return self._apres_l_epiphanie(jour, fixe, f)
        if f and jour.month == 9 and jour == self._quatre_temps(jour.year) + timedelta(f - 3) and f in (3, 5, 6):
            code = f'093-{f}'
        entree = temporal[code]
        titre = self._titre(entree, code) + self._repris(code, jour)
        base = R.Celebration(code, titre, R.SIMPLE, R.FERIE, fiche=entree)
        if code == 'Pent01-0':
            # MR : « Deinde fit Commemoratio de Dominica prima post Pentecosten »
            return [self._fete(code, entree), R.Celebration(
                'Pent01-0/dimanche', '1er dimanche après la Pentecôte', R.DOUBLE, R.DIMANCHE, toujours=True)]
        if f == 0:
            return [self._dimanche(code, entree, jour)]
        if code in ('Pasc5-4', 'Pent01-4', 'Pent02-5'):
            return [self._fete(code, entree)]
        if code == 'Pasc5-3':
            return [replace(base, nature=R.VIGILE)]
        if code == 'Pasc6-6':
            return [replace(base, nature=R.VIGILE, rite=R.DOUBLE, privilegiee=True)]     # CN II, 2 et 8
        if PRIVILEGIEES.fullmatch(code):
            if s in ('Pasc0', 'Pasc7'):
                premiere = R.PREMIERE if f < 3 else R.DOUBLE                             # CN II, 12
                return [replace(base, nature=R.OCTAVE, rite=premiere, privilegiee=True)]
            return [replace(base, privilegiee=True, rite=R.PREMIERE if code >= 'Quad6-4' and s == 'Quad6' else R.SIMPLE)]
        if FERIES_MAJEURES.fullmatch(code):
            base = replace(base, majeure=True, toujours=code != 'Pasc5-1', laudes_seules=code.startswith('093'))
        presentes = [base]
        if code == 'Quad5-5':
            presentes.append(self._fete(code, _de_1954('temporal', code)))
        return presentes

    def _temps_de_noel(self, jour: date, fixe: str, f: int) -> list[R.Celebration]:
        temporal = donnees('temporal')
        presentes = []
        if '12-26' <= fixe <= '12-31':
            entree = temporal[f'Nat{jour.day}']
            presentes.append(R.Celebration(f'Nat{jour.day}', self._titre(entree, fixe), R.DOUBLE, R.OCTAVE,
                                           fiche=entree))
            if f == 0:
                presentes.append(self._dimanche('Nat1-0', temporal['Nat1-0'], jour))
        elif '01-02' <= fixe <= '01-12':
            presentes.append(self._ferie_de_janvier(jour))
        # MR : le dimanche entre la Circoncision et l'Épiphanie ; à défaut, le 2 janvier
        premier = date(jour.year, 1, 1)
        dimanche = next((d for d in (premier + timedelta(n) for n in range(1, 5)) if feria(d) == 0), premier + timedelta(1))
        if jour == dimanche:
            presentes.append(self._fete('Nom', temporal['Nat2-0']))
        return presentes

    def _apres_l_epiphanie(self, jour: date, fixe: str, f: int) -> list[R.Celebration]:
        """CN II, 15 et 16 : féries du 7 au 12 janvier ; la sainte Famille, sans mémoire si c'est le 13."""
        if f == 0:
            presentes = [self._fete('Epi1-0', donnees('temporal')['Epi1-0'])]
            if fixe != '01-13':
                presentes.append(R.Celebration('Epi1-0/dimanche', "1er dimanche après l'Épiphanie", R.DOUBLE, R.DIMANCHE,
                                               toujours=True))
            return presentes
        if fixe == '01-13':
            return []
        return [self._ferie_de_janvier(jour)]

    @staticmethod
    def _ferie_de_janvier(jour: date) -> R.Celebration:
        """CN II, 14 et 15 : du 2 au 5 et du 7 au 12 janvier, féries de rite simple."""
        return R.Celebration(f'Nat{jour.day:02d}', f'Férie du {jour.day} janvier', R.SIMPLE, R.FERIE)

    @staticmethod
    def _quatre_temps(annee: int) -> date:
        """Le mercredi après l'Exaltation de la sainte Croix (RB V ; MR, Kalendarium : Quatuor anni Tempora)."""
        jour = date(annee, 9, 15)
        while feria(jour) != 3:
            jour += timedelta(1)
        return jour

    def _celebrations(self, jour: date) -> list[R.Celebration]:
        from controllers.Ordinarium import date_du_sanctoral
        presentes = self._du_temps(jour) if jour.strftime('%m-%d') not in ('12-25', '01-01', '01-06') else []
        if (jour.month, jour.day) == (12, 24):
            # MR : la vigile a son office propre ; seul le dimanche s'y commémore
            presentes = [c for c in presentes if c.nature == R.DIMANCHE]
        propre = date_du_sanctoral(jour)
        if propre:
            presentes += self._du_sanctoral(f'{propre:%m-%d}', jour)
        if jour.month == 11 and (jour.day == 2 and feria(jour) or jour.day == 3 and feria(jour) == 1):
            entree = donnees('sanctoral')['11-02'][0]
            presentes.append(replace(self._fete('11-02', entree), ident=R.DEFUNTS))     # AV IV, 6
        if jour.month == 10 and feria(jour) == 0 and jour.day > 24:
            presentes.append(self._fete('10-DU', donnees('mobiles')['Sancti/10-DUr']))
        if feria(jour) == 6:
            presentes.append(R.Celebration('sabbato', self._titre(donnees('mobiles')['Sancti/07-16sab'], ''), R.SIMPLE,
                                           R.SAMEDI, R.VIERGE))
        return presentes

    def _du_sanctoral(self, fixe: str, jour: date) -> list[R.Celebration]:
        entrees = list(donnees('sanctoral').get(fixe, []))
        if fixe == '06-28':
            entrees.append(_de_1954('sanctoral', fixe))
        presentes = []
        for entree in entrees:
            titre = entree['titre'] or ''
            if fixe == '11-02' or '01-07' <= fixe <= '01-12' and entree['rang'] == 'Feria':
                continue                                        # placés plus haut
            if fixe == '01-13' and feria(jour) == 0:
                continue                                        # CN II, 16
            if titre.startswith('Vigile'):
                noel = fixe == '12-24'
                # CN II, 10 : une vigile commune qui tombe un dimanche s'omet
                if noel or feria(jour):
                    presentes.append(R.Celebration(fixe, self._titre(entree, fixe), R.DOUBLE if noel else R.SIMPLE,
                                                   R.VIGILE, privilegiee=noel, fiche=entree))
                continue
            presentes.append(self._fete(fixe if not presentes else f'{fixe}/{len(presentes)}', entree))
        return presentes

    # --- Pour l'interface ---------------------------------------------------------------------------

    def verifier(self, country: str, diocese: str, congregation: str = '') -> None:
        self.diocese_ctrl.verifier(country, diocese)
        if diocese or congregation or country and self.diocese_ctrl.a_des_fetes(country):
            raise ValueError(f'Rubriques de {self.rubrique} : seul le calendrier universel est disponible, '
                             'les calendriers propres sont ceux de 1960.')

    def journee(self, country: str, diocese: str, congregation: str, day: date) -> R.Journee:
        self.verifier(country, diocese, congregation)
        return self._annee(day.year).journee(date(day.year, day.month, day.day))

    def vepres(self, day: date) -> R.Vepres:
        return self.regles.vepres(self.journee('', '', '', day), self.journee('', '', '', day + timedelta(1)))

    def office(self, country: str, diocese: str, congregation: str, day: datetime) -> dict:
        """
        Office du jour, mêmes champs que Ordination.office, avec :
            rank, rank_short  rite en toutes lettres et en abrégé ; degree est None, les quatre classes sont de 1960
            vespers_of        'today', 'tomorrow', ou 'feria' quand l'office du jour finit après none
        """
        from controllers.Ordinarium import date_du_sanctoral
        j = self.journee(country, diocese, congregation, day)
        v = self.vepres(day)
        long_, court = self._rite(j.office)
        propre = date_du_sanctoral(j.jour)
        fiche = self.sanctoral_ctrl.get_fest(datetime(propre.year, propre.month, propre.day)) if propre else None
        memoires = [c.titre for c in j.commemoraisons]
        return {
            'title': j.office.titre, 'degree': None, 'rank': long_, 'rank_short': court, 'category': None,
            'color': self.sanctoral_ctrl.color_dao.get_by_id(self._couleur(j)),
            'commemorations': [{'title': c.titre, 'lauds_only': c.laudes_seules, 'privileged': c.privilegiee}
                               for c in j.commemoraisons],
            'com': '; '.join(memoires), 'mass': {'commemoration': '; '.join(memoires)},
            'vespers_of': v.de, 'vespers': self._phrase(v) + (
                f". Commémoration: {'; '.join(c.titre for c in v.commemoraisons)}" if v.commemoraisons else ''),
            'vespers_commemorations': [c.titre for c in v.commemoraisons],
            'note': ' '.join(self._notes(j)),
            'transferred_from': j.transferee_du.isoformat() if j.transferee_du else None,
            'martyrology': (fiche or {}).get('martyrology'),
        }

    _rite = staticmethod(rite)

    @staticmethod
    def _couleur(j: R.Journee) -> int:
        return couleur(j.office, j.jour)

    @staticmethod
    def _phrase(v: R.Vepres) -> str:
        if v.de == 'today':
            return "De l'office du jour"
        if v.de == 'feria':
            return "De la férie : l'office du jour finit après none"
        return ('Psaumes du jour, puis du capitule : ' if v.du_chapitre else 'Premières vêpres : ') + v.office.titre

    def _notes(self, j: R.Journee) -> list[str]:
        notes = []
        if j.au_choix:
            notes.append(f"Au choix, hors du chœur : l'office et la messe de « {j.au_choix.titre} » "
                         '(Cum nostra hac aetate, II, 22).')
        if j.jour == litanies_majeures(j.jour.year, avant_1960=True):
            notes.append('Litanies majeures : la mémoire des Rogations ne s\'omet jamais à la messe (III, 2).')
        for c in self._annee(j.jour.year).empechees(j.jour):
            if c.rite == R.PREMIERE and j.office.ident.startswith('Adv'):
                notes.append(f'Messes de « {c.titre} » permises, sauf la messe conventuelle (II, 4).')
        return notes

    def _preparer(self, country: str, diocese: str, congregation: str, day: date) -> tuple:
        return Office1955.preparer(self.journee(country, diocese, congregation, day),
                                   self.journee(country, diocese, congregation, day + timedelta(1)))

    def heures(self, country: str, diocese: str, congregation: str, day: date) -> dict:
        """Ce qu'il faut dire à chaque heure : voir Office1960.mettre_en_forme."""
        return Office1960.mettre_en_forme(*self._preparer(country, diocese, congregation, day))

    def messes(self, country: str, diocese: str, congregation: str, day: date) -> list[dict]:
        """Les messes du jour, partie par partie : voir Messe1960.presenter."""
        return Messe1960.presenter(Messe1955.messes(self.journee(country, diocese, congregation, day)))

    def abrege(self, country: str, diocese: str, congregation: str, day: date) -> list[dict]:
        """La messe et l'office en quelques lignes : voir Abrege1960.resumer."""
        return Abrege1960.resumer(Messe1955.messes(self.journee(country, diocese, congregation, day)),
                                  self._preparer(country, diocese, congregation, day))

    def sans_propre(self, *_) -> bool:
        return False

    def annee(self, country: str, diocese: str, congregation: str, year: int) -> list[dict]:
        """Ordo d'une année civile : l'essentiel de chaque jour."""
        jours = self.get_office_for_period(datetime(year, 1, 1), datetime(year, 12, 31), country=country, diocese=diocese,
                                           congregation=congregation)
        return [{'date': jour.date().isoformat(), 'color': getattr(fest['color'], 'label', None),
                 **{k: fest[k] for k in ('title', 'degree', 'rank', 'rank_short', 'commemorations', 'vespers_of',
                                         'transferred_from')}} for jour, fest in jours.items()]

    def get_office_for_period(self, start_date: datetime, end_date: datetime, **kwargs) -> dict:
        """Offices d'une période, par date. kwargs : country, diocese, congregation."""
        jours = (start_date + timedelta(n) for n in range((end_date - start_date).days + 1))
        return {jour: self.office(day=jour, **kwargs) for jour in jours}
