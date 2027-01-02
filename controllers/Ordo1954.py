# -*- encoding:utf-8 -*-
"""
    Office du jour selon les rubriques de 1954, avant le décret de 1955 ; calendrier universel.

    Lit models/do/1954 (données de Divinum Officium, voir scripts/import_divinum_officium.py), calcule les octaves,
    les vigiles et les dimanches avancés au samedi, et laisse Rubriques1954 décider. Sigles : voir Rubriques1954.
    Les rites sont vérifiés, jour par jour, sur le calendrier du missel de 1957 (tests/test_rubriques_1954.py).
"""
import re
from datetime import date, datetime, timedelta

from controllers import Abrege1960, Messe1954, Messe1960, Office1954
from controllers import Ordo1955 as O55
from controllers import Rubriques1954 as R
from controllers.Office1960 import avent, feria, litanies_majeures, paques, semaine
from controllers.Ordo1955 import Ordo1955, donnees
from controllers.Rubriques1960 import BLANC, NOIR, ROSE, ROUGE, VIOLET, couleur_du_temps

SOLENNELLES = O55.SOLENNELLES | {'Pasc2-3'}
PERSONNES = O55.PERSONNES | {R.JOSEPH: {'03-19', 'Pasc2-3'}, R.APOTRES: O55.PERSONNES[R.APOTRES] | {'05-01'}}

# MR, 18 et 25 janvier, 22 février, 30 juin, 1er août : saint Paul suit saint Pierre, et saint Pierre saint Paul
INSEPARABLES = {ident: R.Celebration(c.ident, c.titre, R.SIMPLE, R.MEMOIRE, R.APOTRES) for ident, c in O55.INSEPARABLES.items()}

# --- Octaves (Tabellae ; MR, Kalendarium) -------------------------------------------------------

# Fête -> ordre de l'octave, titre, mot qui la désigne dans les données. Celle de la Nativité de Notre-Dame n'y est pas :
# son seul jour, le 15 septembre, est toujours pris par les Sept Douleurs (AV IV, 7)
OCTAVES = {
    '12-25': (3, 'de la Nativité', 'Nativ'), '01-06': (2, 'de l’Épiphanie', 'Epiph'), 'Pasc5-4': (3, 'de l’Ascension', ''),
    'Pent01-4': (2, 'du Très Saint Corps du Christ', ''), 'Pent02-5': (3, 'du Très Sacré-Cœur de Jésus', ''),
    'Pasc2-3': (R.COMMUNE, 'de saint Joseph', ''), '06-24': (R.COMMUNE, 'de la Nativité de saint Jean-Baptiste', 'Joannis'),
    '06-29': (R.COMMUNE, 'des saints Apôtres Pierre et Paul', 'Petri'), '08-15': (R.COMMUNE, 'de l’Assomption', 'Assumption'),
    '11-01': (R.COMMUNE, 'de la Toussaint', 'Omnium'), '12-08': (R.COMMUNE, 'de l’Immaculée Conception', 'Concept'),
    '08-10': (R.OCTAVE_SIMPLE, 'de saint Laurent, Martyr', 'Laurentii'), '12-26': (R.OCTAVE_SIMPLE, 'de saint Étienne', 'Stephani'),
    '12-27': (R.OCTAVE_SIMPLE, 'de saint Jean, Apôtre et Évangéliste', 'Joannis'), '12-28': (R.OCTAVE_SIMPLE, 'des saints Innocents', 'Innocentium'),
}
FETES_ROUGES_A_OCTAVE = {'06-29', '08-10', '12-26', '12-28'}    # MR, XVIII, 3

FERIES_DU_TEMPS = re.compile(r'Adv\d-[1-6]|Quadp3-[3-6]|Quad\d-[1-6]')          # leur mémoire se fait aussi à vêpres
FERIES_MAJEURES = re.compile(r'Adv\d-[1-6]|Quadp3-[4-6]|Quad[1-5]-[1-6]|093-[356]|Pasc5-1')
PRIVILEGIEES = re.compile(r'Quadp3-3|Quad6-[1-6]')
DIMANCHES_DE_1RE = re.compile(r'Adv1-0|Quad\d-0|Pasc[017]-0')                   # Tabellae : Dominicae majores
DIMANCHES_DE_2DE = re.compile(r'Adv[234]-0|Quadp\d-0')

TITRES = {
    'Sancti/01-05': 'Vigile de l’Épiphanie', 'Sancti/05-01': 'Saints Philippe et Jacques, Apôtres',
    'Sancti/08-09t': 'Vigile de saint Laurent, Martyr', 'Sancti/02-15': 'Saints Faustin et Jovite, Martyrs',
    'Tempora/Quad6-0': 'Dimanche des Rameaux', 'Tempora/Quad6-6': 'Samedi Saint',
    'Tempora/Pasc6-5': 'Vendredi après l’octave de l’Ascension',
    'Tempora/Pasc5-3': 'Mercredi des Rogations, Vigile de l’Ascension',
    'Tempora/Pent02-0': '2e dimanche après la Pentecôte, dans l’octave du Très Saint Corps du Christ',
    'Tempora/Pent03-0': '3e dimanche après la Pentecôte, dans l’octave du Très Sacré-Cœur',
}

RITES = O55.RITES | {R.SEMIDOUBLE: ('Semi-double', 'Semid.'), R.SIMPLE: ('Simple', 'Simple')}


def rite(c: R.Celebration) -> tuple[str, str]:
    """Rite en toutes lettres, puis en abrégé pour la liste."""
    if c.nature in (R.FETE, R.SAMEDI) or c.nature == R.OCTAVE and c.ident not in R.JOURS_DE_1RE:
        return RITES[c.rite]
    if c.ident in R.JOURS_DE_1RE and c.nature == R.OCTAVE:
        return RITES[R.PREMIERE]
    if c.nature == R.DIMANCHE:
        return {R.PREMIERE: ('Dimanche de 1re classe', '1re cl.'), R.SECONDE: ('Dimanche de 2e classe', '2e cl.')}.get(
            c.rite, ('Dimanche avancé au samedi' if c.anticipe else 'Dimanche', ''))
    if c.ident == R.VEILLE_DE_L_EPIPHANIE:
        return 'Vigile privilégiée', 'Vig. priv.'
    return O55.rite(c)


class Ordo1954(Ordo1955):
    rubrique, regles = '1954', R
    Office, Missel, personnes = Office1954.Office, Messe1954.Missel, PERSONNES
    _rite, celebrer = staticmethod(rite), R.Celebration
    simples = {'Sancti/10-09t'}         # MR : saint Denis se commémore ; ces données le disent semi-double
    absents = set()                     # fêtes que ces données ont, mais non le calendrier
    octaves, rite_du_jour_octave = OCTAVES, R.MAJEUR
    solennelles, secondaires, du_seigneur = SOLENNELLES, O55.SECONDAIRES, O55.DU_SEIGNEUR
    fetes_du_temporal = ('Pasc2-3', 'Pasc5-4', 'Pent01-4', 'Pent02-5')

    # --- Des données aux célébrations ---

    def _titre(self, entree: dict, ident: str) -> str:
        return TITRES.get(entree['source']) or super()._titre(entree, ident)

    def _fete(self, ident: str, entree: dict, **options) -> R.Celebration:
        rang = entree['rang']
        if rang.startswith('Duplex'):
            r = O55._rite(entree)
        else:
            r = R.SEMIDOUBLE if rang.startswith('Semiduplex') and entree['source'] not in self.simples else R.SIMPLE
        jour = ident.split('/')[0]
        premier = not re.search(r'/\d', ident)      # « 01-14/1 » : l'autre saint du même jour
        inseparable = INSEPARABLES.get(ident)
        return self.celebrer(ident, self._titre(entree, jour), r, R.FETE, self._personne(jour) if premier else R.SAINTS,
                             premier and jour in self.solennelles, premier and jour in self.secondaires,
                             inseparables=(inseparable,) if inseparable else (), fiche=entree, **options)

    @classmethod
    def _personne(cls, ident: str) -> int:
        if ident in cls.du_seigneur:
            return R.SEIGNEUR
        return next((p for p, fetes in cls.personnes.items() if ident in fetes), R.SAINTS)

    def _dimanche(self, code: str, jour: date, **options) -> R.Celebration:
        entree = donnees('temporal', self.rubrique)[code]
        r = R.PREMIERE if DIMANCHES_DE_1RE.fullmatch(code) else R.SECONDE if DIMANCHES_DE_2DE.fullmatch(code) else R.SEMIDOUBLE
        return self.celebrer(code, self._titre(entree, code) + self._repris(code, jour), r, R.DIMANCHE, fiche=entree, **options)

    # --- Octaves ---

    def _jour_d_octave(self, fete: str, n: int, jour: date) -> R.Celebration:
        ordre, de, _ = self.octaves[fete]
        dernier = n == 8
        rang = R.SIMPLE if ordre == R.OCTAVE_SIMPLE else self.rite_du_jour_octave if dernier else R.SEMIDOUBLE
        return self.celebrer(f'{fete}+{n}', f'Octave {de}' if dernier else f'{n}e jour dans l’octave {de}', rang, R.OCTAVE,
                             self._personne(fete), octave=fete, ordre=ordre, jour_octave=dernier,
                             fiche=self._fiche_d_octave(fete, jour))

    def _fiche_d_octave(self, fete: str, jour: date) -> dict | None:
        """L'entrée des données pour ce jour ; elles l'omettent quand une fête l'empêche toujours."""
        if '-' in fete[:3] and fete != '12-25':
            fixes = donnees('sanctoral', self.rubrique).get(f'{jour:%m-%d}', [])
            return next((e for e in fixes if self._est_d_une_octave(e) and self.octaves[fete][2] in e['titre_latin']), None)
        return donnees('temporal', self.rubrique).get(f'Nat{jour.day}' if fete == '12-25' else f'{semaine(jour)}-{feria(jour)}')

    def _octaves(self, jour: date) -> list[R.Celebration]:
        presentes = []
        for fete, (ordre, *_) in self.octaves.items():
            if '-' in fete[:3]:
                annee = jour.year if (jour.month, fete[:2]) != (1, '12') else jour.year - 1
                debut = date(annee, int(fete[:2]), int(fete[3:]))
            else:
                # Mercredi après le 2e dimanche de Pâques, Ascension, Fête-Dieu, Sacré-Cœur
                debut = paques(jour.year) + timedelta({'Pasc2-3': 17, 'Pasc5-4': 39, 'Pent01-4': 60, 'Pent02-5': 68}[fete])
            n = (jour - debut).days + 1
            if n == 8 or 1 < n < 8 and ordre != R.OCTAVE_SIMPLE:
                presentes.append(self._jour_d_octave(fete, n, jour))
        # MR, 1er janvier : « Circumcisio Domini et Octava Nativitatis »
        return [c for c in presentes if c.ident != '12-25+8']

    # --- Temporal ---

    def _du_temps(self, jour: date) -> list[R.Celebration]:
        s, f, fixe = semaine(jour), feria(jour), f'{jour:%m-%d}'
        temporal = donnees('temporal', self.rubrique)
        if fixe >= '12-25' or fixe <= '01-13':
            return self._de_noel_a_l_octave_de_l_epiphanie(jour, fixe, f)
        code = f'{s}-{f}'
        if f and jour.month == 9 and f in (3, 5, 6) and jour == self._quatre_temps(jour.year) + timedelta(f - 3):
            code = f'093-{f}'
        if f == 0:
            return self._le_dimanche(code, jour)
        if code in self.fetes_du_temporal:
            return [self._fete(code, temporal[code])]
        entree = temporal[code]
        if s in ('Pasc0', 'Pasc7'):
            return [self.celebrer(code, self._titre(entree, code), R.PREMIERE if f < 3 else R.SEMIDOUBLE, R.OCTAVE, R.SEIGNEUR,
                                  octave=f'{s}-0', ordre=1, fiche=entree)]
        if code == R.APRES_L_ASCENSION:
            return [self.celebrer(code, self._titre(entree, code), R.SEMIDOUBLE, R.OCTAVE, R.SEIGNEUR, octave='Pasc5-4',
                                  ordre=R.COMMUNE, fiche=entree)]
        if code in ('Pasc5-3', R.VEILLE_DE_LA_PENTECOTE):
            privilegiee = code != 'Pasc5-3'
            return [self.celebrer(code, self._titre(entree, code), R.SEMIDOUBLE if privilegiee else R.SIMPLE, R.VIGILE,
                                  privilegiee=privilegiee, fiche=entree)]
        fete_ce_jour = code == 'Quad5-5'            # les Sept Douleurs : la férie garde sa place dans le temps
        titre = 'Vendredi dans la semaine de la Passion' if fete_ce_jour else self._titre(entree, code) + self._repris(code, jour)
        presentes = [self.celebrer(code, titre, R.SIMPLE, R.FERIE, privilegiee=bool(PRIVILEGIEES.fullmatch(code)),
                                   majeure=bool(FERIES_MAJEURES.fullmatch(code)),
                                   feries_du_temps=bool(FERIES_DU_TEMPS.fullmatch(code)), fiche=None if fete_ce_jour else entree)]
        if fete_ce_jour:
            presentes.append(self._fete(code + '/fête', entree))
        return presentes + self._dimanche_avance(jour)

    def _le_dimanche(self, code: str, jour: date) -> list[R.Celebration]:
        if code == 'Pent01-0':
            # MR : « Deinde fit Commemoratio de Dominica prima post Pentecosten »
            return [self._fete(code, donnees('temporal', self.rubrique)[code]),
                    self.celebrer('Pent01-0/dimanche', '1er dimanche après la Pentecôte', R.SEMIDOUBLE, R.DIMANCHE)]
        return [self._dimanche(code, jour, dans_octave=code == 'Pent02-0')]

    def _de_noel_a_l_octave_de_l_epiphanie(self, jour: date, fixe: str, f: int) -> list[R.Celebration]:
        temporal = donnees('temporal', self.rubrique)
        if '12-29' <= fixe <= '12-31':
            # AV IV, 2 : du 25 au 28 décembre rien du dimanche ; son office se dit le 30
            avant = f in range(2, 6) and jour.day == 30     # le dimanche tombait du 25 au 28
            return [self._dimanche('Nat1-0', jour)] if f == 0 or avant else []
        if '01-02' <= fixe <= '01-05':
            # MR : le dimanche entre la Circoncision et l'Épiphanie ; à défaut, le 2 janvier
            premier = date(jour.year, 1, 1)
            dimanche = next((d for d in (premier + timedelta(n) for n in range(1, 5)) if feria(d) == 0), premier + timedelta(1))
            return [self._fete('Nom', temporal['Nat2-0'])] if jour == dimanche else []
        if '01-07' <= fixe <= '01-12':
            # La sainte Famille le dimanche ; le samedi 12 si le dimanche est le jour octave
            if f == 0:
                return [self._fete('Epi1-0', temporal['Epi1-0']), self.celebrer(
                    'Epi1-0/dimanche', "1er dimanche après l'Épiphanie", R.SEMIDOUBLE, R.DIMANCHE)]
            if fixe == '01-12' and f == 6:
                return [self._fete('Epi1-0', temporal['Epi1-0'])]
        return []

    def _dimanche_avance(self, jour: date) -> list[R.Celebration]:
        """RB IV, 4 et 5 : le dimanche qui n'a pas de place se dit le samedi d'avant ; AV IV, 2 et NOT 12."""
        if feria(jour) != 6:
            return []
        p, fin = paques(jour.year), avent(jour.year)
        apres_la_pentecote = (fin - p).days // 7 - 8        # dimanches de la Trinité au dernier
        if jour == p - timedelta(64):
            suivant = int(semaine(jour)[3:]) + 1            # le premier que l'Épiphanie n'a pas eu
            reprises = max(0, apres_la_pentecote - 24)      # ceux de novembre, à partir du sixième
            if suivant <= 6 - reprises:
                return [self._dimanche(f'Epi{suivant}-0', jour, anticipe=True)]
        if jour == fin - timedelta(8) and apres_la_pentecote == 23:
            return [self._dimanche('Pent23-0', jour, anticipe=True)]
        return []

    # --- Sanctoral ---

    def _celebrations(self, jour: date) -> list[R.Celebration]:
        from controllers.Ordinarium import date_du_sanctoral
        presentes = self._du_temps(jour) + self._octaves(jour)
        if (jour.month, jour.day) == (12, 24):
            presentes = [c for c in presentes if c.nature == R.DIMANCHE]       # MR : la vigile a son office propre
        presentes += self._vigiles(jour)
        propre = date_du_sanctoral(jour)
        if propre:
            presentes += self._du_sanctoral(f'{propre:%m-%d}')
        presentes += self._mobiles(jour)
        if feria(jour) == 6:
            presentes.append(self.celebrer('sabbato', self._titre(donnees('mobiles')['Sancti/07-16sab'], ''), R.SIMPLE,
                                           R.SAMEDI, R.VIERGE))
        return presentes

    def _mobiles(self, jour: date) -> list[R.Celebration]:
        """Fêtes du sanctoral dont la date suit le dimanche."""
        presentes = []
        if jour.month == 11 and (jour.day == 2 and feria(jour) or jour.day == 3 and feria(jour) == 1):
            entree = donnees('sanctoral', self.rubrique)['11-02'][0]
            presentes.append(self.celebrer(R.DEFUNTS, self._titre(entree, '11-02'), R.DOUBLE, R.FETE, fiche=entree))    # AV IV, 6
        if jour.month == 10 and feria(jour) == 0 and jour.day > 24:
            presentes.append(self._fete('10-DU', donnees('mobiles', self.rubrique)['Sancti/10-DU']))
        return presentes

    def _du_sanctoral(self, fixe: str) -> list[R.Celebration]:
        presentes = []
        for entree in donnees('sanctoral', self.rubrique).get(fixe, []):
            # Vigiles, jours d'octave, Défunts et saint Nom de Jésus se placent ailleurs
            if self._est_vigile(entree) or fixe in ('11-02', '01-00') or '01-07' <= fixe <= '01-13' and 'cc' not in entree['source'] \
                    or self._est_d_une_octave(entree) or entree['source'] in self.absents:
                continue
            presentes.append(self._fete(fixe if not presentes else f'{fixe}/{len(presentes)}', entree))
        return presentes

    @staticmethod
    def _est_d_une_octave(entree: dict) -> bool:
        return bool(re.search(r'Octav(a|am) ', entree['titre_latin'] or ''))

    @staticmethod
    def _est_vigile(entree: dict) -> bool:
        return 'Vigilia' in (entree['titre_latin'] or '')

    def _vigiles(self, jour: date) -> list[R.Celebration]:
        """RB VI, 2 ; NOT 3 : une vigile qui tombe le dimanche s'avance au samedi, sauf celles de Noël et de l'Épiphanie."""
        from controllers.Ordinarium import date_du_sanctoral
        presentes = []
        for veille in (jour, jour + timedelta(1)):
            fete = date_du_sanctoral(veille + timedelta(1))     # année bissextile : saint Matthias le 25 février
            if not fete:
                continue
            fixe = f'{date(2001, fete.month, fete.day) - timedelta(1):%m-%d}'
            ident = f'{fixe}/vigile'
            privilegiee = ident == R.NOEL_VEILLE
            fidele = privilegiee or ident == R.VEILLE_DE_L_EPIPHANIE
            if fidele != (veille == jour) if feria(veille) == 0 else veille != jour:
                continue
            for entree in donnees('sanctoral', self.rubrique).get(fixe, []):
                if self._est_vigile(entree):
                    r = R.PREMIERE if privilegiee else R.SEMIDOUBLE if fidele else R.SIMPLE
                    presentes.append(self.celebrer(ident, self._titre(entree, fixe), r, R.VIGILE, privilegiee=privilegiee,
                                                   fiche=entree))
        return presentes

    # --- Pour l'interface ---

    @staticmethod
    def _couleur(j: R.Journee) -> int:
        """Rubriques générales du missel, titre XVIII."""
        c, jour = j.office, j.jour
        octave = c.octave or c.nature == R.DIMANCHE and next(
            (m.celebration.octave for m in j.commemoraisons if m.celebration.octave and m.celebration.ordre < R.OCTAVE_SIMPLE), '')
        if octave and octave[:4] not in ('Pasc',) and not (c.nature == R.DIMANCHE and couleur_du_dimanche(jour) in (VIOLET, ROSE)):
            return ROUGE if octave in FETES_ROUGES_A_OCTAVE else BLANC
        if c.nature == R.OCTAVE:
            return ROUGE if c.ident.startswith('Pasc7') else BLANC
        if c.nature == R.VIGILE and c.ident in (R.VEILLE_DE_L_EPIPHANIE, 'Pasc5-3'):
            return BLANC
        if c.ident == R.DEFUNTS:
            return NOIR
        if c.anticipe:
            return couleur_du_dimanche(jour)
        return O55.couleur(c, jour)

    def _notes(self, j: R.Journee) -> list[str]:
        notes = []
        if j.office.anticipe or any(m.celebration.anticipe for m in j.commemoraisons):
            notes.append('Ce dimanche ne trouve pas de place cette année : il se dit le samedi (rubriques du bréviaire, IV, 4 et 5).')
        if j.jour == litanies_majeures(j.jour.year, avant_1960=True):
            notes.append('Litanies majeures : la mémoire des Rogations se fait à toutes les messes privées.')
        notes += self._vigiles_a_la_messe(j)
        return notes

    def _vigiles_a_la_messe(self, j: R.Journee) -> list[str]:
        ferie, vigiles = self._vigiles_omises(j)
        titres = [c.titre for c in vigiles]
        if not titres:
            return []
        if ferie.ident.startswith('Adv') and not self._est_des_quatre_temps(ferie.ident):
            return [f'À la messe : {t}, avec mémoire de la férie, même si l’office n’en dit rien (rubriques du missel, III, 4).'
                    if j.office is ferie else f'À la messe : mémoire de la {t[0].lower() + t[1:]}.' for t in titres]
        return [f'À la messe : mémoire de la {t[0].lower() + t[1:]}, dont l’office ne dit rien (rubriques du missel, III, 5).'
                for t in titres]

    def _vigiles_omises(self, j: R.Journee) -> tuple[R.Celebration | None, list[R.Celebration]]:
        """MR, III, 4 et 5 : la vigile que l'office omet pendant l'avent, le carême et les Quatre-Temps, et la férie qui l'efface."""
        inscrites = self._celebrations(j.jour)
        ferie = next((c for c in inscrites if c.nature == R.FERIE and (c.majeure or c.privilegiee)), None)
        dites = {j.office, *(m.celebration for m in j.commemoraisons)}
        vigiles = [c for c in inscrites if c.categorie == 'VIG' and c not in dites]
        # MR, 7 décembre : cette vigile n'est qu'au missel ; un samedi 6, elle s'avance
        if (j.jour.month, j.jour.day) == (12, 7) and feria(j.jour) or (j.jour.month, j.jour.day) == (12, 6) and feria(j.jour) == 6:
            vigiles.append(self.celebrer(Messe1954.VEILLE_DE_L_IMMACULEE, 'Vigile de l’Immaculée Conception', R.SIMPLE, R.VIGILE, R.VIERGE))
        return (ferie, vigiles) if ferie and j.office.categorie != 'I' else (None, [])

    @staticmethod
    def _est_des_quatre_temps(code: str) -> bool:
        return bool(re.fullmatch(r'(?:Adv3|Quad1|093)-[356]', code))

    # --- Débuts des livres de l'Écriture (RB XXVI, 6 à 8) ---

    def _debut(self, jour: date) -> str:
        """Fichier du temporal où commence un livre ce jour-là, ou rien."""
        livret = self._ecriture(jour).ecriture
        if livret.nom in ('Tempora/Pasc2-3', 'Tempora/Pasc5-4', 'Tempora/Pent01-0', 'Tempora/Pent01-4', 'Tempora/Pent02-5'):
            return ''                                       # leçons de la fête, et non de l'Écriture qui suit son cours
        if livret.nom == 'Tempora/Epi1-0':
            return 'Tempora/Epi1-0a'                        # la sainte Famille y a pris la place du dimanche
        return self._lu(jour) if Office1954.debute_un_livre(livret) else ''

    def _ecriture(self, jour: date) -> Office1954.Office:
        return self.Office(self.journee('', '', '', jour).office, jour)

    def reports(self, jour: date) -> tuple[tuple, tuple]:
        """
        Débuts de livres qu'une fête empêche : reportés au premier jour libre qui suit, avant l'Écriture de ce jour ; ceux des
        épîtres catholiques et des petits prophètes ne sortent pas de leur semaine et s'avancent plutôt au jour libre d'avant.
        """
        if not self._ecriture(jour).lit_l_ecriture:
            return (), ()
        avant, apres = [], []
        for sens, noms in ((-1, avant), (1, apres)):
            autre = jour + timedelta(sens)
            while not self._ecriture(autre).lit_l_ecriture and abs((autre - jour).days) < 10:
                debut = self._debut(autre)
                if debut and self._se_reporte(debut, autre, jour):
                    noms.insert(0 if sens < 0 else len(noms), debut)
                autre += timedelta(sens)
        return tuple(avant), tuple(apres)

    def _lu(self, jour: date) -> str:
        """Fichier où est l'Écriture de ce jour ; d'août à novembre, celui du mois."""
        livret = self._ecriture(jour).ecriture
        return livret.mois if 'Lectio1' in livret.parties(livret.mois) else livret.nom

    def _se_reporte(self, debut: str, du: date, au: date) -> bool:
        meme_semaine = (du + timedelta(1)).isocalendar()[:2] == (au + timedelta(1)).isocalendar()[:2]
        dans_la_semaine = bool(re.fullmatch(r'Tempora/(?:11[45]|Pasc[4-6])-[1-6]', debut))      # RB XXVI, 7
        if not dans_la_semaine:
            famille = [re.match(r'Quadp|[A-Z][a-z]+|\d\d', nom.partition('/')[2])[0] for nom in (debut, self._lu(au))]
            return au > du and famille[0] == famille[1]
        if au > du:
            return meme_semaine
        libres = (du + timedelta(n) for n in range(1, 7 - feria(du)))
        return meme_semaine and not any(self._ecriture(j).lit_l_ecriture for j in libres)

    def _preparer(self, country: str, diocese: str, congregation: str, day: date) -> tuple:
        return Office1954.preparer(self.journee(country, diocese, congregation, day),
                                   self.journee(country, diocese, congregation, day + timedelta(1)), Office=self.Office, **self.options(day))

    def options(self, day: date) -> dict:
        """Ce que l'office d'un jour doit aux jours voisins : voir Office1954.Office."""
        avant, apres = self.reports(day)
        office, veille = self.journee('', '', '', day).office, self.vepres(day - timedelta(1))
        return {'avant': avant, 'apres': apres, 'octaves': tuple(self._octaves(day)), 'sans_premieres': veille.office != office}

    # --- Messe ---

    def _messes(self, country: str, diocese: str, congregation: str, day: date) -> list[Messe1960.Messe]:
        day = date(day.year, day.month, day.day)
        j = self.journee(country, diocese, congregation, day)
        return Messe1954.messes(j, Messe1954.Contexte(tuple(self._octaves(day)), tuple(self._vigiles_omises(j)[1]),
                                                      self._dimanche_repris(day), self._oraison_des_defunts(day)), self.Missel)

    def _dimanche_repris(self, jour: date) -> R.Celebration | None:
        """
        Missel, Additiones, I, 6 : la messe d'un dimanche empêché, si aucune férie de la semaine ne la redit, se reprend le
        premier jour de l'office le moins noble : simple, Vierge le samedi, jour octave simple, jour dans une octave.
        """
        if not feria(jour):
            return None
        d = jour - timedelta(feria(jour))
        dimanche = next((c for c in self._celebrations(d) if c.nature == R.DIMANCHE), None)
        if not dimanche or self.journee('', '', '', d).office == dimanche:
            return None
        rangs = {}
        for n in range(1, 7):
            j = self.journee('', '', '', d + timedelta(n))
            c, inscrites = j.office, self._celebrations(j.jour)
            occupee = any(x.categorie == 'VIG' or x.nature == R.FERIE and (x.majeure or x.privilegiee) for x in inscrites)
            if c.categorie == 'F':
                return None                         # la messe du dimanche s'y dit déjà
            rang = {'SIM': 1, 'SAB': 2, 'OS': 3, 'IC': 4, 'I2': 5, 'I3': 5}.get(c.categorie)
            if not rang or occupee or rang == 5 and not any(o.octave == c.octave for o in self._octaves(d)):
                continue
            rangs.setdefault(rang, j.jour)
        return dimanche if rangs and rangs[min(rangs)] == jour else None

    def _oraison_des_defunts(self, jour: date) -> bool:
        """Missel, Additiones, III, 2 et 3 : le premier jour libre du mois et le lundi, aux féries ordinaires."""
        def libre(j: date) -> bool:
            c, s = self.journee('', '', '', j).office, semaine(j)
            careme = s.startswith(('Quad1', 'Quad2', 'Quad3', 'Quad4', 'Quad5', 'Quad6', 'Pasc')) or s == 'Quadp3' and feria(j) >= 3
            return c.categorie in ('F', 'FM') and not careme and not self._est_des_quatre_temps(c.ident) \
                and not any(x.nature == R.VIGILE for x in self._celebrations(j)) and not self._redit_le_dimanche(j)
        if not libre(jour):
            return False
        sans = jour.month == 11 or semaine(jour).startswith('Adv')
        return feria(jour) == 1 or not sans and not any(libre(date(jour.year, jour.month, n)) for n in range(1, jour.day))

    def _redit_le_dimanche(self, jour: date) -> bool:
        """« Aut primo resumenda sit Missa Dominicae praecedentis impedita »"""
        d = jour - timedelta(feria(jour))
        return self.journee('', '', '', d).office.nature != R.DIMANCHE and not any(
            self.journee('', '', '', d + timedelta(n)).office.categorie == 'F' for n in range(1, feria(jour)))

    def messes(self, country: str, diocese: str, congregation: str, day: date) -> list[dict]:
        return Messe1960.presenter(self._messes(country, diocese, congregation, day))

    def abrege(self, country: str, diocese: str, congregation: str, day: date) -> list[dict]:
        return Abrege1960.resumer(self._messes(country, diocese, congregation, day), self._preparer(country, diocese, congregation, day))


def couleur_du_dimanche(jour: date) -> int:
    if semaine(jour) in ('Adv3', 'Quad4') and feria(jour) == 0:
        return ROSE
    p = paques(jour.year)
    return couleur_du_temps(jour, p - timedelta(63), p, p + timedelta(49), avent(jour.year))
