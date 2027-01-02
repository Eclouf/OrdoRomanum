# -*- encoding:utf-8 -*-
"""
    Règles du calendrier de 1954, avant le décret de 1955 : préséance, transferts, commémoraisons, vêpres.

    AV : Additiones et Variationes in rubricis breviarii ad normam Bullae « Divino afflatu » (titre, numéro).
    OCC, CONC : ses deux tables, d'occurrence et de concurrence ; NOT : les Notanda qui les suivent.
    RB : Rubriques générales du bréviaire.
    MR : Missale Romanum, édition de 1957, dont le calendrier est encore celui d'avant le décret.

    Ce module ne lit aucun fichier : il reçoit des célébrations et décide. Ordo1954.py l'alimente.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from controllers import Rubriques1955 as R55
from controllers.Rubriques1955 import (  # noqa: F401  (mêmes noms pour les deux jeux de règles)
    ANGES, APOTRES, APRES_NOEL, CIRCONCISION, DEFUNTS, DOUBLE, EVANGELISTES, JEAN_BAPTISTE, JOSEPH, MAJEUR, NOEL, PREMIERE,
    SAINTS, SAMEDI_SAINT, SECONDE, SEIGNEUR, VIERGE, Commemoraison, Journee, Vepres)
from controllers.Rubriques1960 import DIMANCHE, FERIE, FETE, MEMOIRE, OCTAVE, SAMEDI, VIGILE  # noqa: F401

SEMIDOUBLE, SIMPLE = 5, 6

# Ordre des octaves (Tabellae) : privilégiées du 1er, du 2e et du 3e ordre, communes, simples
COMMUNE, OCTAVE_SIMPLE = 4, 5

NOEL_VEILLE, VEILLE_DE_L_EPIPHANIE = '12-24/vigile', '01-05/vigile'
EPIPHANIE, SAINTE_FAMILLE = '01-06', 'Epi1-0'
APRES_L_ASCENSION, VEILLE_DE_LA_PENTECOTE = 'Pasc6-5', 'Pasc6-6'
JOURS_DE_1RE = {f'{s}-{f}' for s in ('Pasc0', 'Pasc7') for f in range(3)}      # Pâques, Pentecôte et les deux jours suivants
TRIDUUM = {'Quad6-4', 'Quad6-5', SAMEDI_SAINT}
# « Duplicia I classis primaria » du Seigneur : NOT 5, rien de ce qu'elles empêchent, dimanche et temps exceptés
PRIMAIRES_DU_SEIGNEUR = JOURS_DE_1RE | {NOEL, EPIPHANIE, 'Pasc5-4', 'Pent01-0', 'Pent01-4', 'Pent02-5', '10-DU'}

# --- Les deux tables, telles qu'imprimées ------------------------------------------------------

# Colonnes : la Vierge le samedi ; jour octave simple ; férie majeure ; dans une octave commune, du 3e, du 2e ordre ;
# semi-double ; double ; double majeur ; jour octave commun ou du 3e ordre ; jour octave du 2e ordre ; 2e classe ; 1re classe ;
# férie privilégiée, vigile de 1re classe ou octave du 1er ordre ; dimanche mineur ou vigile de l'Épiphanie ;
# dimanche de 2e, de 1re classe
COLONNES_OCC = 'SAB OS FM IC I3 I2 SEM MIN MAJ OC O2 II I FP DM D2 D1'.split()
OCC = {
    'I':   '0 1 3 1 3 3 3 3 3 3 6 5 8 6 3 3 6',
    'II':  '0 3 3 1 3 6 3 3 3 3 6 8 6 6 3 6 6',
    'OC':  '0 3 3 3 3 4 3 3 3 7 4 4 4 0 4 4 4',
    'MAJ': '0 3 3 3 3 4 3 3 7 4 4 4 4 4 4 4 4',
    'MIN': '0 3 3 3 3 4 3 7 4 4 4 4 4 4 4 4 4',
    'SEM': '0 3 3 3 3 4 7 4 4 4 4 4 4 4 4 4 4',
    'IC':  '0 3 3 7 4 4 4 4 4 4 4 2 2 0 4 4 4',
    'VIG': '0 3 2 4 4 4 4 4 4 4 4 4 2 2 0 0 0',
    'OS':  '0 7 4 4 4 4 4 4 4 4 0 4 2 0 4 4 4',
    'SIM': '4 4 4 4 4 4 4 4 4 4 4 4 2 4 4 4 4',
}
# 1 office du premier, rien du second ; 2 l'inverse ; 3 office du premier, mémoire du second ; 4 l'inverse ;
# 5 office du premier, transfert du second ; 6 l'inverse ; 7 du plus noble, mémoire de l'autre ; 8 du plus noble, transfert
INVERSE = {0: 0, 1: 2, 2: 1, 3: 4, 4: 3, 5: 6, 6: 5, 7: 7, 8: 8}

# Colonnes : simple ou jour octave simple ; la Vierge le samedi ; dans une octave commune, privilégiée ; semi-double ; double ;
# double majeur ; jour octave double majeur ; 2e classe ; 1re classe ; dimanche ou vigile de l'Épiphanie
COLONNES_CONC = 'SIM SAB IC IP SEM MIN MAJ OC II I DOM'.split()
CONC = {
    'DOM': '4 0 4 4 4 4 4 4 3 3 0',
    'I':   '2 2 2 4 4 4 4 4 4 5 4',
    'II':  '2 2 2 4 4 4 4 4 5 3 4',
    'OP':  '4 4 4 4 4 4 4 4 3 3 4',
    'OC':  '4 4 4 4 4 4 4 5 3 1 3',
    'MAJ': '4 4 4 4 4 4 5 3 3 1 3',
    'MIN': '4 4 4 4 4 5 3 3 3 1 3',
    'SEM': '4 4 4 4 5 3 3 3 1 1 3',
    'IP':  '4 0 0 0 3 3 3 3 3 3 3',
    'IC':  '4 0 0 0 3 3 3 3 1 1 3',
}
# 1 tout du suivant, rien du précédent ; 2 l'inverse ; 3 tout du suivant, mémoire du précédent ; 4 l'inverse ;
# 5 tout du plus noble, mémoire de l'autre ; à égalité, du suivant dès le capitule

# Des offices rangés du plus fort au plus faible ; un test vérifie que cet ordre et OCC disent la même chose
ORDRE = ('DEFUNTS', 'FP', 'D1', 'I', 'O2', 'D2', 'I2', 'II', 'DM', 'OC', 'MAJ', 'MIN', 'SEM', 'I3', 'IC', 'FM', 'VIG', 'OS',
         'SAB', 'SIM', 'F')
# AV VII, 5 : ordre des mémoires, à laudes comme à vêpres (la Vierge le samedi avant les simples : RB IX, 11)
ORDRE_DES_MEMOIRES = {c: n for n, groupe in enumerate(
    ('D1 D2 DM', 'I2', 'O2 OC', 'II MAJ', 'MIN', 'SEM', 'I3', 'IC', 'FM FP', 'VIG', 'OS', 'SAB', 'SIM')) for c in groupe.split()}


@dataclass(frozen=True)
class Celebration(R55.Celebration):
    octave: str = ''                # fête dont c'est un jour d'octave
    ordre: int = 0                  # de cette octave
    jour_octave: bool = False       # le huitième jour
    anticipe: bool = False          # dimanche avancé au samedi : ni secondes vêpres ni mémoire après none
    dans_octave: bool = False       # dimanche dans une octave du 2e ordre
    feries_du_temps: bool = False   # férie de l'Avent ou du carême, dont la mémoire se fait aussi à vêpres

    @property
    def categorie(self) -> str:
        """Ligne ou colonne de la table d'occurrence."""
        n, r = self.nature, self.rite
        if self.ident == DEFUNTS:
            return 'DEFUNTS'                                    # AV IV, 6
        if n == OCTAVE:
            if self.ident == APRES_L_ASCENSION:
                return 'IC'                                     # NOT 9
            if self.ordre == OCTAVE_SIMPLE:
                return 'OS'
            if self.ordre == 1:
                return 'FP'
            if self.jour_octave:
                return 'O2' if self.ordre == 2 else 'OC'
            return {2: 'I2', 3: 'I3'}.get(self.ordre, 'IC')
        if n == DIMANCHE:
            # AV IV, 2 et 5 : dans l'octave de la Fête-Dieu il ne cède qu'à la 1re classe, comme ceux de 2e classe
            return {PREMIERE: 'D1', SECONDE: 'D2'}.get(r, 'D2' if self.dans_octave else 'DM')
        if n == VIGILE:
            return 'FP' if self.privilegiee else 'DM' if self.ident == VEILLE_DE_L_EPIPHANIE else 'VIG'
        if n == FERIE:
            return 'FP' if self.privilegiee else 'FM' if self.majeure else 'F'
        if n == SAMEDI:
            return 'SAB'
        return {PREMIERE: 'I', SECONDE: 'II', MAJEUR: 'MAJ', DOUBLE: 'MIN', SEMIDOUBLE: 'SEM'}.get(r, 'SIM')

    @property
    def transferable(self) -> bool:
        return self.categorie in ('I', 'II') and self.ident not in JOURS_DE_1RE

    @property
    def place(self) -> tuple:
        c = self.categorie
        n = ORDRE.index(c)
        if self.ident == SAINTE_FAMILLE:
            n = ORDRE.index('I2') - 0.5                         # AV V, 3 et 5 : elle a sa place dans l'octave
        elif c == 'I' and self.secondaire:
            n = ORDRE.index('O2') + 0.5                         # NOT 13 : l'octave de la Fête-Dieu ne cède qu'aux primaires
        elif self.du_seigneur and c in ('MAJ', 'MIN', 'SEM'):
            n = ORDRE.index('DM') - 0.5                         # AV IV, 2 ; NOT 10
        # NOT 9 : le vendredi après l'Ascension passe avant les octaves communes
        return n, self.ident != APRES_L_ASCENSION, self.noblesse, self.ident


@dataclass(frozen=True)
class Memoire(Commemoraison):
    premieres: bool = True          # se fait aux premières vêpres
    secondes: bool = True           # se fait aux secondes vêpres


# --- Occurrence -------------------------------------------------------------------------------

def meme_personne(a: Celebration, b: Celebration) -> bool:
    """AV IV, 7 et VI, 4 : une seule personne, et ce ne sont pas des mystères du Seigneur."""
    apotres = {'06-29', '06-30'}
    ici, la = {a.octave or a.ident}, {b.octave or b.ident}
    # Une octave et sa fête ; saint Paul dans l'octave de saint Pierre et saint Paul
    return ici == la or ici | la == apotres or a.personne == b.personne and a.personne in (VIERGE, JEAN_BAPTISTE, JOSEPH)


def occurrence(a: Celebration, b: Celebration) -> int:
    """Numéro de la table pour a, office premier nommé, et b ; 0 si elle ne prévoit pas la rencontre."""
    ca, cb = a.categorie, b.categorie
    if ca in OCC and cb in COLONNES_OCC and (n := int(OCC[ca].split()[COLONNES_OCC.index(cb)])):
        return n
    if cb in OCC and ca in COLONNES_OCC:
        return INVERSE[int(OCC[cb].split()[COLONNES_OCC.index(ca)])]
    return 0


def _memoire(office: Celebration, c: Celebration, jour: date) -> Optional[Memoire]:
    """Ce qu'il reste, dans l'office du jour, d'une célébration empêchée ; None s'il n'en reste rien."""
    chez, la = office.categorie, c.categorie
    if chez == 'DEFUNTS' or la in ('F', 'SAB') or office.ident in TRIDUUM:
        return None                                             # AV VII, 3 ; RB VIII, 2 ; RB XI, 10
    if meme_personne(office, c):
        return None
    if office.ident == NOEL_VEILLE:
        return Memoire(c, False, True, False, False) if c.nature == DIMANCHE else None      # MR, 24 décembre
    if occurrence(office, c) in (1, 2):
        return None
    if office.ident in PRIMAIRES_DU_SEIGNEUR and la not in ('D1', 'D2', 'DM', 'I2', 'I3', 'O2', 'FM'):
        return None                                             # AV VII, 1 ; NOT 5
    samedi = jour.weekday() == 5
    if la == 'FM':                                              # RB IX, 7 ; NOT 15
        secondes = c.feries_du_temps and not samedi
        return Memoire(c, False, not secondes, False, secondes)
    if la == 'VIG':
        return Memoire(c, False, True, False, False)
    if c.ident == VEILLE_DE_L_EPIPHANIE:
        return Memoire(c, False, False, True, False)
    if c.nature == DIMANCHE:
        return Memoire(c, False, False, True, not c.anticipe)   # NOT 12
    if la in ('SIM', 'OS'):
        premieres = chez != 'II'                                # AV VII, 2 ; NOT 6
        return Memoire(c, False, not premieres, premieres, False)
    if chez == 'I' and la in ('II', 'MAJ', 'MIN', 'SEM', 'OC'):
        return Memoire(c, False, True, False, False)            # AV VII, 1 ; NOT 5
    return Memoire(c, False, False)


def _ordre(m: Commemoraison, office: Celebration) -> tuple:
    c = m.celebration
    n = ORDRE_DES_MEMOIRES.get(c.categorie, 99)
    if c.du_seigneur and c.categorie in ('MAJ', 'MIN', 'SEM') and office.nature != DIMANCHE:
        n = -1                                                  # AV VII, 5 : la fête du Seigneur avant le dimanche
    return n, c.ident != APRES_L_ASCENSION, c.noblesse


def _inseparables(c: Celebration, m: Optional[Memoire] = None) -> list:
    """« Et fit Commemoratio S. Pauli Apostoli, ante omnes alias Commemorationes » (MR, 18 janvier)"""
    m = m or Memoire(c, False, False)
    return [Memoire(i, False, m.laudes_seules, m.premieres, m.secondes) for i in c.inseparables]


def resoudre(jour: date, celebrations: list, transferee_du: Optional[date] = None) -> Journee:
    """Office du jour et commémoraisons. Les transferts sont déjà faits."""
    office = min(celebrations, key=lambda c: c.place)
    if any(c.categorie in ('FM', 'FP') for c in celebrations if c.nature == FERIE):
        celebrations = [c for c in celebrations if c.categorie != 'VIG']    # RB VI, 2 : rien de la vigile
    memoires = [m for c in celebrations if c is not office and (m := _memoire(office, c, jour))]
    memoires.sort(key=lambda m: _ordre(m, office))
    # NOT 8 : « omittitur Commemoratio alterius », entre deux mémoires aussi : saint Paul et l'octave de saint Pierre
    memoires = [m for n, m in enumerate(memoires) if not any(meme_personne(a.celebration, m.celebration) for a in memoires[:n])]
    return Journee(jour, office,
                   (*_inseparables(office), *(x for m in memoires for x in (m, *_inseparables(m.celebration, m)))),
                   transferee_du, next((c for c in celebrations if c.nature == DIMANCHE), None),
                   next((c for c in celebrations if c.nature == FERIE), None))


# --- Transferts -------------------------------------------------------------------------------

class Annee(R55.Annee):
    """Transferts : AV IV, 3 et RB X, 7, comme en 1955 ; l'octave de la Fête-Dieu n'admet que la 1re classe."""
    resoudre = staticmethod(resoudre)

    @staticmethod
    def _libre(jour: date, presentes: list, fete: Optional[Celebration] = None) -> bool:
        categories = {c.categorie for c in presentes}
        exclus = {'DEFUNTS', 'FP', 'D1', 'D2', 'DM', 'I', 'II', 'O2'} | ({'I2'} if fete.categorie == 'II' else set())
        return jour.weekday() != 6 and not categories & exclus


# --- Concurrence ------------------------------------------------------------------------------

def _dans_conc(c: Celebration, jour: date, ligne: bool) -> str:
    """Ligne (l'office qui finit) ou colonne (celui qui commence) de la table de concurrence."""
    n = c.categorie
    if c.ident == VEILLE_DE_LA_PENTECOTE:
        return 'IC'                                             # NOT 9
    if n in ('D1', 'D2', 'DM') or c.du_seigneur and jour.weekday() == 6 and n in ('MAJ', 'MIN', 'SEM'):
        return 'DOM'                                            # AV VI, 2 : la fête du Seigneur tient lieu du dimanche
    if n in ('OC', 'O2'):
        return 'OP' if ligne and c.ordre < COMMUNE else 'OC'
    if n in ('I2', 'I3'):
        return 'IP'
    return 'SIM' if n == 'OS' else n


def concurrence(a: Celebration, jour: date, b: Celebration) -> int:
    """Numéro de la table pour a, office de ce jour, et b, office du lendemain."""
    ici, la = _dans_conc(a, jour, True), _dans_conc(b, jour + timedelta(1), False)
    if b.octave and b.octave in (a.octave, a.ident) and not b.jour_octave:
        return 0                                                # un seul office continue
    mineur = a.categorie in ('D2', 'DM') and a.nature == DIMANCHE and a.rite > SECONDE
    if mineur and (b.du_seigneur or b.jour_octave and b.ordre == 2):
        return 3                                                # AV VI, 2 ; NOT 10
    if a.ident == SAINTE_FAMILLE and b.jour_octave:
        return 3                                                # AV II, 1 b et VI, 4 : le jour octave est plus solennel
    if a.du_seigneur and b.categorie == 'DM' and b.nature == DIMANCHE:
        return 4                                                # AV VI, 2
    return int(CONC[ici].split()[COLONNES_CONC.index(la)])


def _premieres_vepres(j: Journee) -> Optional[Celebration]:
    """RB V, 2 et VI, 3 : tout office a les siennes, sauf les féries et les vigiles."""
    c = j.office
    if c.ident == NOEL_VEILLE:
        return j.dimanche                                       # la vigile commence à matines
    if c.nature == FERIE or c.ordre == 1 or c.ident == DEFUNTS or c.nature == VIGILE and c.ident not in (
            VEILLE_DE_L_EPIPHANIE, VEILLE_DE_LA_PENTECOTE):
        return None
    return c


def _finit_a_none(j: Journee) -> bool:
    """RB VI, 3 ; VII, 2 ; VIII, 3 ; XI, 8 et 9 ; NOT 12."""
    c = j.office
    return c.nature in (VIGILE, SAMEDI) or c.categorie in ('SIM', 'OS', 'DEFUNTS') or c.anticipe or (
        j.jour.weekday() == 5 and (c.nature == FERIE or c.octave and c.ordre == 1))


def _admise(vepres: Celebration, m: Commemoraison, precedent: bool, du_lendemain: bool) -> bool:
    """AV VII, 1 et 2 : ce que la 1re et la 2e classe laissent de l'office précédent, et du suivant."""
    c, la = m.celebration, m.celebration.categorie
    premiere = vepres.categorie == 'I' or vepres.ident in JOURS_DE_1RE
    if not premiere and vepres.categorie != 'II':
        return True
    if precedent:
        privilegie = la in ('I', 'II') or c.octave and c.ordre < COMMUNE
        if vepres.ident == CIRCONCISION:
            return la == 'II'                                   # NOT 13
        if premiere:
            return privilegie or la == 'FM' or c.nature == DIMANCHE and vepres.ident not in (NOEL, EPIPHANIE)
        return la not in ('SEM', 'IC')
    return not du_lendemain or la not in ('IC', 'SIM', 'OS', 'SAB')


def retenir(office: Celebration, candidates: list, admise, ordre) -> list[Commemoraison]:
    """Mémoires de vêpres, chacune une fois et dans l'ordre. Une candidate : mémoire, vient de ce jour, office en concurrence."""
    retenues: list[tuple[tuple, Commemoraison]] = []
    octaves: set[str] = {office.octave or office.ident}
    if any(m.celebration.ident == APRES_L_ASCENSION for m, _, _ in candidates):     # le vendredi et la vigile disent la même oraison
        candidates = [x for x in candidates if x[0].celebration.ident != VEILLE_DE_LA_PENTECOTE]
    # Le jour octave de demain plutôt que le septième (NOT 11)
    for m, de_ce_jour, concurrent in sorted(candidates, key=lambda x: not x[0].celebration.jour_octave):
        c = m.celebration
        if meme_personne(office, c) or c.octave in octaves or not admise(m, de_ce_jour):
            continue
        if any(meme_personne(c, r.celebration) or c.ident == r.celebration.ident for _, r in retenues):
            continue
        if c.octave:
            octaves.add(c.octave)
        # AV VII, 5 : d'abord l'office en concurrence ; à égalité, les premières vêpres avant les secondes
        retenues.append(((not concurrent, *ordre(m, office), de_ce_jour), m))
    return [m for _, m in sorted(retenues, key=lambda r: r[0])]


def vepres(j: Journee, lendemain: Journee) -> Vepres:
    """RB XI ; AV VI et VII ; tables et Notanda."""
    ici, suivant = j.office, _premieres_vepres(lendemain)
    if ici.ident == SAMEDI_SAINT:
        return Vepres('tomorrow', suivant)
    if ici.ident in TRIDUUM:
        return Vepres('today', ici)

    n, egaux = 0, False
    if _finit_a_none(j):
        if not suivant:
            de, office = 'feria', j.ferie or ici
        else:
            de, office = 'tomorrow', suivant
    elif not suivant or ici.octave and ici.ordre == 1:
        de, office = 'today', ici
    elif ici.nature == FERIE:
        de, office, n = 'tomorrow', suivant, 3 if ici.feries_du_temps else 1
    else:
        n = concurrence(ici, j.jour, suivant)
        # AV VI, 4 : à égalité, tout du jour si c'est la même personne ; NOT 14 : de même après Noël
        egaux = ici.noblesse == suivant.noblesse and not meme_personne(ici, suivant)
        plus_noble = n == 5 and (egaux or ici.noblesse > suivant.noblesse) and ici.ident not in APRES_NOEL
        de, office = ('tomorrow', suivant) if n in (1, 3) or plus_noble else ('today', ici)

    veille = de == 'tomorrow'       # les vêpres sont les premières du lendemain
    candidates: list[tuple[Commemoraison, bool, bool]] = []     # mémoire, vient de ce jour, office en concurrence
    if n in (3, 4, 5):
        candidates.append((Memoire(ici if veille else suivant, False, False), veille, True))
    # Saint Pierre et saint Paul reviennent plus bas, avec la fête qu'ils suivent
    candidates += [(m, True, False) for m in j.commemoraisons if m.secondes and m.celebration.nature != MEMOIRE]
    candidates += [(m, False, False) for m in lendemain.commemoraisons if m.premieres and m.celebration.nature != MEMOIRE]

    retenues = retenir(office, candidates, lambda m, de_ce_jour: _admise(
        office, m, precedent=veille and de_ce_jour, du_lendemain=not veille and not de_ce_jour), _ordre)
    return Vepres(de, office, (*_inseparables(office), *(x for m in retenues for x in (m, *_inseparables(m.celebration)))),
                  n == 5 and egaux and veille)
