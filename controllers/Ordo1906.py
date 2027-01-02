# -*- encoding:utf-8 -*-
"""
    Office du jour selon les rubriques de 1906, avant la bulle « Divino afflatu » (1911) ; calendrier universel.

    Lit models/do/1906 (données de Divinum Officium, voir scripts/import_divinum_officium.py) et laisse Rubriques1906 décider.
    Le calendrier est vérifié, jour par jour, sur celui d'un bréviaire de 1906 (B06), qui corrige ces données :
    tests/test_rubriques_1906.py. Sigles : voir Rubriques1906.
"""
from datetime import date, timedelta

from controllers import Ordo1955 as O55
from controllers import Rubriques1906 as R
from controllers.Office1960 import feria, litanies_majeures
from controllers.Ordo1954 import OCTAVES, PERSONNES, RITES, Ordo1954
from controllers.Ordo1955 import donnees
from controllers.Rubriques1960 import ROUGE

A_VENIR = 'Rubriques de 1906 : l’office du jour, les mémoires et les vêpres sont prêts ; les textes des heures et de la messe ne le sont pas encore.'

# Toutes vont du lendemain au huitième jour (RG VII, 1 ; Kalendarium)
DE_1906 = {'08-10': ('de saint Laurent, Martyr', 'Laurentii'), '12-26': ('de saint Étienne', 'Stephani'),
           '12-27': ('de saint Jean, Apôtre et Évangéliste', 'Joannis'), '12-28': ('des saints Innocents', 'Innocentium'),
           '09-08': ('de la Nativité de Notre-Dame', 'Nativitatis')}
OCTAVES_1906 = {f: (R.COMMUNE, de, mot) for f, (_, de, mot) in OCTAVES.items() if f not in ('Pasc2-3', 'Pent02-5')} | {
    f: (R.COMMUNE, *noms) for f, noms in DE_1906.items()}

# Kalendarium : le dimanche entre ces deux jours
DIMANCHES = {'Nom': ('01-14', '01-20'), '07-DP': ('07-01', '07-07'), '08-DO': ('08-16', '08-22'), '09-DO': ('09-09', '09-15'),
             '09-DT': ('09-15', '09-21'), '10-DP': ('10-01', '10-07')}
SOURCES = {'Nom': 'Sancti/01-00', '07-DP': 'Sancti/07-DP', '08-DO': 'Sancti/08-dom-oct', '09-DO': 'Sancti/09-dom-oct',
           '09-DT': 'Sancti/09-DT', '10-DP': 'Sancti/10-DP'}
# Tabella Festorum : « Festa secundaria »
SECONDAIRES = {'Pent02-5', 'Nom', '05-03', '07-DP', '10-DP', 'Pasc3-0', '09-14', 'Quad5-5', '09-DT', '07-16', '09-DO', '09-24',
               '11-21', '05-08', '08-29', '01-18', '02-22', '08-01', '01-25', '06-30', '05-06'}
DU_SEIGNEUR = (O55.DU_SEIGNEUR - {'07-01', '10-DU', 'Epi1-0'}) | {'07-DP'}
PERSONNES_1906 = PERSONNES | {
    R.VIERGE: PERSONNES[R.VIERGE] - {'02-11', '05-31', '08-22', '09-12', '09-15', '10-07', '10-11'} | {'09-DO', '09-DT', '10-DP'},
    R.JOSEPH: {'03-19', 'Pasc3-0'}, R.APOTRES: PERSONNES[R.APOTRES] - {'05-11'}}
# Kalendarium : « Conf. et Doct. »
DOCTEURS = {'01-14', '01-27', '01-29', '02-09', '02-23', '03-07', '03-12', '03-18', '03-27', '04-04', '04-11', '04-21', '05-02',
            '05-09', '05-27', '06-14', '07-14', '08-02', '08-20', '08-28', '09-30', '12-04', '12-07'}

LES_DEFUNTS = 'Commémoraison de tous les Fidèles défunts'

# --- Ce que le calendrier de B06 dit autrement que ces données --------------------------------------

RANGS = {'Sancti/07-31': 'Duplex', 'Sancti/03-06': 'Simplex'}
AU_CHOIX = {
    '01-19': 'Saint Canut est « semi-double ad libitum » : son office est au choix.',
    '10-01': 'Saint Remi peut se dire semi-double, au choix (« ad libitum ») ; il est simple de précepte.',
}
TITRES = {
    'Sancti/05-09': 'Saint Grégoire de Nazianze, Évêque, Confesseur et Docteur de l’Église',
    'Sancti/11-24': 'Saint Jean de la Croix, Confesseur',
    'Sancti/09-DT': 'Les Sept Douleurs de la Bienheureuse Vierge Marie',
    'Sancti/10-DP': 'Solennité de Notre-Dame du Rosaire',
    'Sancti/08-dom-oct': 'Saint Joachim, Père de la Bienheureuse Vierge Marie, Confesseur',
    'Tempora/Pent03-0o': '3e dimanche après la Pentecôte',
}


def rite(c: R.Celebration) -> tuple[str, str]:
    """Rite en toutes lettres, puis en abrégé pour la liste."""
    if c.anticipe:
        return 'Dimanche avancé dans la semaine', ''
    return RITES[R.SEMIDOUBLE] if c.ident == R.VEILLE_DE_L_EPIPHANIE else Ordo1954._rite(c)


class Ordo1906(Ordo1954):
    rubrique, regles = '1906', R
    _rite, celebrer = staticmethod(rite), R.Celebration
    personnes, secondaires, du_seigneur, solennelles = PERSONNES_1906, SECONDAIRES, DU_SEIGNEUR, set()
    octaves, rite_du_jour_octave = OCTAVES_1906, R.DOUBLE
    fetes_du_temporal = ('Pasc5-4', 'Pent01-4', 'Pent02-5')
    simples = set()

    # --- Des données aux célébrations ---

    def _titre(self, entree: dict, ident: str) -> str:
        return TITRES.get(entree['source']) or super()._titre(entree, ident)

    def _fete(self, ident: str, entree: dict, **options) -> R.Celebration:
        entree = entree | {'rang': RANGS.get(entree['source'], entree['rang'])}
        return super()._fete(ident, entree, docteur=ident in DOCTEURS, **options)

    def _le_dimanche(self, code: str, jour: date) -> list[R.Celebration]:
        if code == 'Pasc3-0':
            return [self._fete(code, donnees('temporal', self.rubrique)[code]),
                    R.Celebration('Pasc3-0/dimanche', '3e dimanche après Pâques', R.SEMIDOUBLE, R.DIMANCHE)]
        return super()._le_dimanche(code, jour)

    def _de_noel_a_l_octave_de_l_epiphanie(self, jour: date, fixe: str, f: int) -> list[R.Celebration]:
        if fixe >= '12-29':
            return super()._de_noel_a_l_octave_de_l_epiphanie(jour, fixe, f)
        # PR : du 2 au 4 janvier et le 13, rien du dimanche ; celui du 13 se dit la veille (RG IV, 2)
        if '01-07' <= fixe <= '01-12' and (f == 0 or fixe == '01-12' and f == 6):
            return [self._dimanche('Epi1-0', jour)]
        return []

    def _octaves(self, jour: date) -> list[R.Celebration]:
        # PR : le saint Nom de Marie, « si incidat in diem Octavam, fit de eo absque commemoratione diei Octavae »
        sans = '09-08+8' if f'{jour:%m-%d}' == '09-15' and feria(jour) == 0 else ''
        return [c for c in super()._octaves(jour) if c.ident != sans]

    def _du_sanctoral(self, fixe: str) -> list[R.Celebration]:
        if fixe == '05-15':     # au calendrier depuis 1904 (B06), absent de ces données : pris dans celles de 1954
            return [self._fete(fixe, donnees('sanctoral', '1954')[fixe][0])]
        return super()._du_sanctoral(fixe)

    def _mobiles(self, jour: date) -> list[R.Celebration]:
        """Kalendarium : les fêtes que B06 attache à un dimanche."""
        if feria(jour):
            return []
        return [self._fete(ident, donnees('mobiles', self.rubrique)[SOURCES[ident]])
                for ident, (debut, fin) in DIMANCHES.items() if debut <= f'{jour:%m-%d}' <= fin]

    @staticmethod
    def _jour_des_morts(annee: int) -> date:
        return date(annee, 11, 3 if feria(date(annee, 11, 2)) == 0 else 2)

    # --- Pour l'interface ---

    def annee(self, country: str, diocese: str, congregation: str, year: int) -> list[dict]:
        """`also` : ce jour-là, l'office des Défunts s'ajoute à celui du jour ; la recherche doit le trouver."""
        jours = super().annee(country, diocese, congregation, year)
        quand = self._jour_des_morts(year).isoformat()
        return [j | {'also': LES_DEFUNTS} if j['date'] == quand else j for j in jours]

    def _couleur(self, j: R.Journee) -> int:
        return ROUGE if j.office.ident == R.PRECIEUX_SANG else Ordo1954._couleur(j)

    def _notes(self, j: R.Journee) -> list[str]:
        jour, fixe, notes = j.jour, f'{j.jour:%m-%d}', []
        if j.office.anticipe or any(m.celebration.anticipe for m in j.commemoraisons):
            notes.append('Ce dimanche ne trouve pas de place cette année : il se dit dans la semaine, comme une férie '
                         '(rubriques du bréviaire, IV, 4 et 5).')
        if fixe in AU_CHOIX and (j.office.ident == fixe or any(m.celebration.ident == fixe for m in j.commemoraisons)):
            notes.append(AU_CHOIX[fixe])
        if jour == litanies_majeures(jour.year, avant_1960=True):
            notes.append('Litanies majeures : hors de la procession, elles se disent en particulier après les laudes.')
        if jour == self._jour_des_morts(jour.year) - timedelta(1):
            notes.append('Après les vêpres du jour, vêpres des Défunts.')
        if jour == self._jour_des_morts(jour.year):
            notes.append(f'{LES_DEFUNTS} : après les laudes du jour, matines et laudes des Défunts.')
        notes += [f'L’office ne dit rien de la {c.titre[0].lower() + c.titre[1:]} (rubriques du bréviaire, VI, 2).'
                  for c in self._vigiles_omises(j)[1]]
        return notes

    def _vigiles_omises(self, j: R.Journee) -> tuple[R.Celebration | None, list[R.Celebration]]:
        """RG VI, 2 : la vigile que l'avent, le carême, les Quatre-Temps ou une solennité effacent."""
        dites = {j.office, *(m.celebration for m in j.commemoraisons)}
        return j.ferie, [c for c in self._celebrations(j.jour) if c.categorie == 'VIG' and c not in dites]

    # --- Heures et messe : à venir ---

    def heures(self, country: str, diocese: str, congregation: str, day: date) -> dict:
        self.verifier(country, diocese, congregation)
        return {'notices': [A_VENIR], 'hours': []}

    def messes(self, country: str, diocese: str, congregation: str, day: date) -> list[dict]:
        self.verifier(country, diocese, congregation)
        return []

    def abrege(self, country: str, diocese: str, congregation: str, day: date) -> list[dict]:
        self.verifier(country, diocese, congregation)
        v = self.vepres(day)
        lignes = [{'label': 'Vêpres', 'text': self._phrase(v)}]
        if v.commemoraisons:
            lignes.append({'label': 'Mémoires à vêpres', 'text': ' ; '.join(c.titre for c in v.commemoraisons)})
        return lignes
