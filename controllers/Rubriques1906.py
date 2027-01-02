# -*- encoding:utf-8 -*-
"""
    Règles du calendrier de 1906, avant la bulle « Divino afflatu » (1911) : préséance, transferts, commémoraisons, vêpres.

    RG : Rubricae generales Breviarii du bréviaire de 1906 (titre, numéro).
    OCC, CONC : ses deux tables, d'occurrence et de concurrence ; NOT : les remarques qui les suivent (table, numéro).
    PR : rubrique du propre, au jour dit.
    L'édition et son adresse sont dans tests/README.md, sigle B06.

    Ce module ne lit aucun fichier : il reçoit des célébrations et décide. Ordo1906.py l'alimente.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from controllers import Rubriques1954 as R54
from controllers.Rubriques1954 import (  # noqa: F401  (mêmes noms pour tous les jeux de règles)
    ANGES, APOTRES, APRES_L_ASCENSION, APRES_NOEL, CIRCONCISION, COMMUNE, DIMANCHE, DOUBLE, EVANGELISTES, FERIE, FETE,
    JEAN_BAPTISTE, JOSEPH, JOURS_DE_1RE, MAJEUR, MEMOIRE, NOEL_VEILLE, OCTAVE, OCTAVE_SIMPLE, PREMIERE, SAINTS, SAMEDI,
    SAMEDI_SAINT, SECONDE, SEIGNEUR, SEMIDOUBLE, SIMPLE, TRIDUUM, VEILLE_DE_LA_PENTECOTE, VEILLE_DE_L_EPIPHANIE, VIERGE, VIGILE,
    Journee, Memoire, Vepres, meme_personne)
from controllers.Office1960 import paques

OCTAVE_DE_LA_FETE_DIEU, PRECIEUX_SANG, SAINT_NOM = 'Pent01-4+8', '07-DP', 'Nom'
SEPT_DOULEURS_DE_LA_PASSION, SEPT_DOULEURS_DE_SEPTEMBRE = 'Quad5-5/fête', '09-DT'
DIMANCHE_IN_ALBIS, DEUXIEME_APRES_L_EPIPHANIE = 'Pasc1-0', 'Epi2-0'
OCTAVES_TOUJOURS_COMMEMOREES = {'12-25', '01-06', 'Pent01-4'}           # RG IX, 6
OCTAVES_DU_SEIGNEUR = {'01-06', 'Pasc5-4', 'Pent01-4'}                  # NOT 2, 1 et 2

# --- Les deux tables, telles qu'imprimées ------------------------------------------------------

# Colonnes : vigile ; férie majeure ; la Vierge le samedi ; simple ; semi-double ; jour octave ; jour dans une octave ;
# double mineur ; double d'un Docteur ; double majeur ; 2e classe ; 1re classe ; dimanche ordinaire ; dimanche de 2e, de 1re classe
COLONNES_OCC = 'VIG FM SAB SIM SEM OC IC MIN DOC MAJ II I DA D2 D1'.split()
OCC = {
    'I':   '6 4 0 6 6 4 6 6 2 2 2 8 4 4 1',
    'II':  '4 4 0 4 4 4 6 4 2 2 8 1 4 1 1',
    'MAJ': '4 4 0 4 4 1 4 4 2 8 1 1 4 1 1',
    'DOC': '4 4 0 4 4 1 4 0 0 1 1 1 4 1 1',
    'MIN': '4 4 0 4 4 3 4 7 0 3 3 5 4 3 3',
    'IC':  '4 4 0 4 3 3 7 3 3 3 5 5 3 3 3',
    'OC':  '4 4 0 4 4 7 4 4 2 2 3 3 4 3 3',
    'SEM': '4 4 0 4 7 3 4 3 3 3 3 5 3 3 3',
    'SIM': '3 3 3 0 3 3 3 3 3 3 3 5 3 3 3',
    'SAB': '5 5 0 4 0 0 0 0 0 0 0 0 0 0 0',
    'FM':  '6 0 6 4 3 3 3 3 3 3 3 3 0 0 0',
    'VIG': '0 5 6 4 3 3 3 3 3 3 3 5 0 0 0',
}
# 1 transfert du premier, office du second ; 2 l'inverse ; 3 mémoire du premier, office du second ; 4 l'inverse ;
# 5 rien du premier, office du second ; 6 l'inverse ; 7 office du plus noble, mémoire de l'autre ; 8 du plus noble, transfert

# Colonnes : la Vierge le samedi ; dans une octave ; jour octave ; simple ; semi-double ; double mineur ; double majeur ;
# 2e classe ; 1re classe ; dimanche. La table a aussi les patrons, qui ne sont pas du calendrier universel
COLONNES_CONC = 'SAB IC OC SIM SEM MIN MAJ II I DOM'.split()
CONC = {
    'D':   '0 4 3 4 4 3 3 3 3 0',
    'DA':  '0 4 3 4 4 3 3 1 1 0',
    'I':   '2 2 4 2 4 4 4 4 6 4',
    'II':  '4 4 4 4 4 4 4 6 3 4',
    'MAJ': '4 4 4 4 4 4 6 3 1 4',
    'MIN': '4 4 5 4 4 5 3 3 1 4',
    'SEM': '4 4 3 4 5 3 3 1 1 5',
    'OC':  '4 4 5 4 4 5 3 3 1 4',
    'IC':  '0 0 3 4 3 3 3 1 1 5',
}
# 1 tout du suivant, rien du précédent ; 2 l'inverse ; 3 tout du suivant, mémoire du précédent ; 4 l'inverse ;
# 5 du suivant dès le capitule, mémoire du précédent ; 6 tout du plus noble, mémoire de l'autre ; à égalité, du suivant dès le capitule

# Des offices rangés du plus fort au plus faible ; un test vérifie que cet ordre et OCC disent la même chose
ORDRE = ('FP', 'D1', 'I', 'D2', 'II', 'OC', 'MAJ', 'DOC', 'MIN', 'DA', 'SEM', 'IC', 'FM', 'VIG', 'SAB', 'SIM', 'F')
# RG IX, 11
ORDRE_DES_MEMOIRES = {c: n for n, groupe in enumerate(
    ('D1 D2', 'OC', 'MAJ', 'DOC MIN', 'DA', 'Fête-Dieu', 'SEM', 'IC', 'FM FP VIG', 'SAB', 'SIM')) for c in groupe.split(' ')}


@dataclass(frozen=True)
class Celebration(R54.Celebration):
    docteur: bool = False           # « Duplex Doctoris Ecclesiae » : il se transfère

    @property
    def categorie(self) -> str:
        """Ligne ou colonne de la table d'occurrence."""
        n, r = self.nature, self.rite
        if n == OCTAVE:
            return 'FP' if self.ordre == 1 else 'OC' if self.jour_octave else 'IC'
        if n == DIMANCHE:
            if self.anticipe:                                   # RG IV, 4 : une férie ; PR, 13 janvier : sauf le deuxième
                return 'DA' if self.ident == DEUXIEME_APRES_L_EPIPHANIE else 'FM'
            return {PREMIERE: 'D1', SECONDE: 'D2'}.get(r, 'DA')
        if n == VIGILE:
            return 'FP' if self.privilegiee else 'SEM' if self.ident == VEILLE_DE_L_EPIPHANIE else 'VIG'
        if n == FERIE:
            return 'FP' if self.privilegiee else 'FM' if self.majeure else 'F'
        if n == SAMEDI:
            return 'SAB'
        if r == DOUBLE and self.docteur:
            return 'DOC'
        return {PREMIERE: 'I', SECONDE: 'II', MAJEUR: 'MAJ', DOUBLE: 'MIN', SEMIDOUBLE: 'SEM'}.get(r, 'SIM')

    @property
    def noblesse(self) -> tuple:
        """RG X, 6 : le rite, la fête primaire avant la secondaire, la dignité de la personne."""
        return self.rite, self.secondaire, self.personne

    @property
    def transferable(self) -> bool:
        """RG X, 1 : les doubles de 1re et de 2e classe, les majeurs, et les mineurs des Docteurs."""
        return self.nature == FETE and self.categorie in ('I', 'II', 'MAJ', 'DOC') and self.ident not in JOURS_DE_1RE

    @property
    def place(self) -> tuple:
        n = ORDRE.index(self.categorie)
        if self.ident == OCTAVE_DE_LA_FETE_DIEU:
            n = ORDRE.index('I') + 0.5                          # RG X, 1 : il ne cède qu'à saint Jean, à saint Pierre et saint Paul
        elif self.octave == 'Pent01-4':
            n = ORDRE.index('SEM') - 0.5                        # RG VII, 3 et X, 5 : on n'y fait que des doubles
        return n, self.noblesse, self.ident


# --- Occurrence -------------------------------------------------------------------------------

def _premiere(c: Celebration) -> bool:
    """RG IX, 5 : les solennités ; Pâques, la Pentecôte et les deux jours qui les suivent en sont."""
    return c.categorie == 'I' or c.ident in JOURS_DE_1RE


def _memoire(office: Celebration, c: Celebration, jour: date) -> Optional[Memoire]:
    """Ce qu'il reste, dans l'office du jour, d'une célébration empêchée ; None s'il n'en reste rien."""
    la, premiere, seconde = c.categorie, _premiere(office), office.categorie == 'II'
    if la in ('F', 'SAB') or office.ident in TRIDUUM or meme_personne(office, c):
        return None                                             # RG VIII, 2
    if office.ident == NOEL_VEILLE:
        return Memoire(c, False, True, False, False) if c.nature == DIMANCHE else None
    if c.anticipe and la == 'FM':
        return Memoire(c, False, True, False, False)            # RG IV, 4
    if la == 'FM':                                              # RG IX, 7
        secondes = c.feries_du_temps and jour.weekday() != 5
        return Memoire(c, False, not secondes, False, secondes)
    if la == 'VIG':
        return None if premiere else Memoire(c, False, True, False, False)      # RG VI, 2 ; IX, 6
    if la == 'SIM':
        return None if premiere else Memoire(c, False, seconde, not seconde, False)         # RG IX, 4 et 6
    if la == 'IC' and (premiere or seconde) and c.octave not in OCTAVES_TOUJOURS_COMMEMOREES and office.ident not in APRES_NOEL:
        return None                                             # RG VII, 3 ; IX, 4 et 6 ; PR, 27 et 28 décembre : ces jours, toutes
    if premiere and la in ('MAJ', 'DOC', 'MIN', 'SEM'):
        return None                                             # RG IX, 7
    return Memoire(c, False, False)


def _ordre(m, office: Celebration) -> tuple:
    c = m.celebration
    n = ORDRE_DES_MEMOIRES.get('Fête-Dieu' if c.octave == 'Pent01-4' and not c.jour_octave else c.categorie, 99)
    # PR, 29 décembre : la Nativité, puis saint Étienne, saint Jean et les Innocents
    return n, c.octave if c.octave in APRES_NOEL else '', c.noblesse


def resoudre(jour: date, celebrations: list, transferee_du: Optional[date] = None) -> Journee:
    """Office du jour et commémoraisons. Les transferts sont déjà faits."""
    office = min(celebrations, key=lambda c: c.place)
    if any(c.categorie in ('FM', 'FP') for c in celebrations if c.nature == FERIE):
        celebrations = [c for c in celebrations if c.categorie != 'VIG']        # RG VI, 2
    memoires = [m for c in celebrations if c is not office and (m := _memoire(office, c, jour))]
    memoires.sort(key=lambda m: _ordre(m, office))
    return Journee(jour, office,
                   (*R54._inseparables(office), *(x for m in memoires for x in (m, *R54._inseparables(m.celebration, m)))),
                   transferee_du, next((c for c in celebrations if c.nature == DIMANCHE), None),
                   next((c for c in celebrations if c.nature == FERIE), None))


# --- Transferts -------------------------------------------------------------------------------

class Annee(R54.Annee):
    """
    RG X : au premier jour libre de double et de semi-double ; quelques fêtes ont un siège, que leur propre désigne.
    Puis RG IV, 4 et 5 : le dimanche qui n'a pas de place se dit le samedi, sinon un autre jour libre de cette semaine.
    """
    resoudre = staticmethod(resoudre)

    @staticmethod
    def _libre(jour: date, presentes: list, fete: Optional[Celebration] = None) -> bool:
        if {c.categorie for c in presentes} - {'IC', 'FM', 'VIG', 'SAB', 'SIM', 'F'}:
            return False
        # RG VII, 3 : rien ne se transfère dans l'octave de la Fête-Dieu, sauf la 1re et la 2e classe
        return fete.categorie in ('I', 'II') or not any(c.octave == 'Pent01-4' for c in presentes)

    def _transferer(self) -> None:
        attente: list[tuple[Celebration, date]] = []
        sieges: dict[date, tuple[Celebration, date]] = {}
        self._deplaces: dict[date, Celebration] = {}            # dimanches dits avant le samedi
        jour = date(self.annee, 1, 1)
        while jour.year == self.annee:
            presentes = self._lire(jour)
            ajout = sieges.pop(jour, None)
            if not ajout:
                ajout = next((a for a in sorted(attente, key=lambda a: a[0].noblesse) if self._libre(jour, presentes, a[0])), None)
                if ajout:
                    attente.remove(ajout)
            if ajout:
                presentes = [*presentes, ajout[0]]
            office = min(presentes, key=lambda c: c.place)
            for c in presentes:
                if c is office or not c.transferable:
                    continue
                if ajout and c is ajout[0]:
                    origine, ajout = ajout[1], None
                else:
                    origine = jour
                    self._retraits.setdefault(jour, {})[c.ident] = c
                siege = self._siege(c, jour)
                if siege:
                    sieges[siege] = c, origine
                else:
                    attente.append((c, origine))
            if ajout:
                self._ajouts[jour] = ajout
            jour += timedelta(1)
        self._avancer_les_dimanches()

    def _siege(self, c: Celebration, jour: date) -> Optional[date]:
        """Jour que le propre de la fête lui donne quand celui-ci est empêché."""
        p, demain = paques(self.annee), jour + timedelta(1)
        if c.ident == SAINT_NOM:
            return date(self.annee, 1, 28)                      # PR : si c'est la Septuagésime
        if c.ident in ('02-02', '06-24'):
            return demain                                       # RG X, 1 : le lendemain, même empêché
        if c.ident in ('03-19', '03-25'):
            if jour == p - timedelta(14):
                return demain                                   # PR : du dimanche de la Passion au lundi
            return p + timedelta(10 if c.ident == '03-19' else 8)       # PR : mercredi, lundi après l'octave de Pâques
        if c.ident == SEPT_DOULEURS_DE_LA_PASSION:
            return demain                                       # PR : le samedi, sinon rien ; il est libre de 1900 à 2100
        if c.ident == SEPT_DOULEURS_DE_SEPTEMBRE:
            return jour + timedelta(7) if jour.month < 11 else None     # PR : le dimanche suivant
        if c.ident == PRECIEUX_SANG:                            # PR : ne l'empêche qu'un double de 1re ou de 2e classe
            while any(x.categorie in ('I', 'II', 'D1', 'D2') for x in self._lire(demain)):
                demain += timedelta(1)
            return demain
        return None

    def _celebrations(self, jour: date) -> list[Celebration]:
        """Inscrites ce jour-là, transferts compris."""
        ajout = self._ajouts.get(jour)
        return [c for c in self._lire(jour) if c.ident not in self._retraits.get(jour, ())] + ([ajout[0]] if ajout else [])

    def _avancer_les_dimanches(self) -> None:
        def occupe(d: date, semidoubles: bool = True) -> bool:
            rites = ('I', 'II', 'OC', 'MAJ', 'DOC', 'MIN') + (('SEM', 'IC') if semidoubles else ())
            return any(c.categorie in rites for c in self._celebrations(d))

        samedi = date(self.annee, 1, 1)
        samedi += timedelta((5 - samedi.weekday()) % 7)
        while samedi.year == self.annee:
            dimanche = next((c for c in self._lire(samedi) if c.anticipe), None)
            if dimanche and occupe(samedi):
                if dimanche.ident == DEUXIEME_APRES_L_EPIPHANIE:
                    # PR, 13 janvier : le premier jour après l'octave ; le semi-double n'y est plus qu'une mémoire
                    libre = next((d for d in (date(self.annee, 1, 14) + timedelta(n) for n in range(6))
                                  if d < samedi and not occupe(d, semidoubles=False)), None)
                else:
                    libre = next((d for d in (samedi - timedelta(n) for n in range(1, 6)) if not occupe(d)), None)
                if libre:
                    self._deplaces[libre] = dimanche
            samedi += timedelta(7)

    def empechees(self, jour: date) -> list[Celebration]:
        return list(self._retraits.get(jour, {}).values())

    def journee(self, jour: date) -> Journee:
        celebrations = [c for c in self._celebrations(jour) if c not in self._deplaces.values()]
        if jour in self._deplaces:
            celebrations.append(self._deplaces[jour])
        return self.resoudre(jour, celebrations, self._ajouts.get(jour, (None, None))[1])


# --- Concurrence ------------------------------------------------------------------------------

def _dans_conc(c: Celebration, ligne: bool) -> str:
    """Ligne (l'office qui finit) ou colonne (celui qui commence) de la table de concurrence."""
    n = c.categorie
    if c.ident == VEILLE_DE_LA_PENTECOTE:
        return 'IC'
    if n in ('D1', 'D2', 'DA'):
        return 'DOM' if not ligne else 'DA' if n == 'DA' else 'D'
    return 'MIN' if n == 'DOC' else n


def concurrence(a: Celebration, b: Celebration) -> int:
    """Numéro de la table pour a, office de ce jour, et b, office du lendemain."""
    ici, la = _dans_conc(a, True), _dans_conc(b, False)
    if b.octave and b.octave in (a.octave, a.ident) and not b.jour_octave:
        return 0                                                # un seul office continue
    if a.ident == OCTAVE_DE_LA_FETE_DIEU:
        return 2                                                # PR : « sine ulla commemoratione »
    if a.ident in APRES_NOEL:
        return 4                                                # PR, 26 décembre : vêpres de la fête, avec les psaumes de Noël
    if (a.ident, b.ident) == ('09-17', '09-18'):
        return 3                                                # PR, 17 septembre : « de sequenti », et non « a Capitulo »
    if b.jour_octave:
        if b.octave in OCTAVES_DU_SEIGNEUR and ici in ('MAJ', 'MIN') or ici == 'MIN' and _privilegiee(b):
            return 3                                            # NOT 2, 1 et 3
        if a.jour_octave and a.noblesse < b.noblesse:
            return 4                                            # RG XI, 7
    if a.ident == DIMANCHE_IN_ALBIS or a.jour_octave and a.octave in OCTAVES_DU_SEIGNEUR:
        if la in ('MAJ', 'MIN'):
            return 4                                            # NOT 2, 2
    if a.jour_octave and la == 'MIN' and _privilegiee(a):
        return 4                                                # NOT 2, 3
    return int(CONC[ici].split()[COLONNES_CONC.index(la)])


def _privilegiee(c: Celebration) -> bool:
    """NOT 2, 3 : jour octave d'une fête de la Vierge, des Anges, de saint Jean-Baptiste, de saint Joseph ou des Apôtres."""
    return c.personne in (VIERGE, ANGES, JEAN_BAPTISTE, JOSEPH, APOTRES)


def _premieres_vepres(j: Journee) -> Optional[Celebration]:
    """RG V, 2 ; VI, 3 et XI, 9 : tout office a les siennes, sauf les féries et les vigiles."""
    c = j.office
    if c.ident == NOEL_VEILLE:
        return j.dimanche                                       # la vigile commence à matines
    if c.nature == FERIE or c.ordre == 1 or c.anticipe or c.nature == VIGILE and c.ident not in (
            VEILLE_DE_L_EPIPHANIE, VEILLE_DE_LA_PENTECOTE):
        return None
    return c


def _finit_a_none(j: Journee) -> bool:
    """RG V, 2 ; VI, 3 ; VII, 2 ; VIII, 3 ; XI, 8."""
    c = j.office
    return c.nature in (VIGILE, SAMEDI) or c.categorie == 'SIM' or c.anticipe or (
        j.jour.weekday() == 5 and (c.nature == FERIE or c.ordre == 1))


def _admise(vepres: Celebration, m: Memoire, de_ce_jour: bool, veille: bool) -> bool:
    """RG IX, 4 à 7 : ce que les fêtes des deux premiers ordres laissent de l'office précédent, et du suivant."""
    c, la = m.celebration, m.celebration.categorie
    premiere, seconde = _premiere(vepres), vepres.categorie == 'II'
    if not (premiere or seconde) or c.octave in OCTAVES_TOUJOURS_COMMEMOREES or la in ('D1', 'D2'):
        return True
    if veille and de_ce_jour:
        # RG IX, 6 et 7 : premières vêpres de 2e classe, le double que ce jour n'a pu que commémorer ; ni dimanche, ni semi-double
        return la == 'FM' or seconde and la in ('MAJ', 'DOC', 'MIN')
    if veille or de_ce_jour:
        return True                                             # mémoires de la fête même
    return la != 'IC' and not (premiere and la == 'SIM')        # NOT 2, 4


def vepres(j: Journee, lendemain: Journee) -> Vepres:
    """RG IX et XI ; tables et remarques."""
    ici, suivant = j.office, _premieres_vepres(lendemain)
    if ici.ident == SAMEDI_SAINT:
        return Vepres('tomorrow', suivant)
    if ici.ident in TRIDUUM:
        return Vepres('today', ici)

    n, au_chapitre = 0, False
    if _finit_a_none(j):
        de, office = ('tomorrow', suivant) if suivant else ('feria', j.ferie or ici)
    elif not suivant or ici.ordre == 1:
        de, office = 'today', ici
    elif ici.nature == FERIE:
        de, office, n = 'tomorrow', suivant, 3 if ici.feries_du_temps else 1
    else:
        n = concurrence(ici, suivant)
        au_chapitre = n == 5 or n == 6 and ici.noblesse == suivant.noblesse
        de, office = ('tomorrow', suivant) if n in (1, 3, 5) or n == 6 and suivant.noblesse <= ici.noblesse else ('today', ici)

    veille = de == 'tomorrow'       # les vêpres sont les premières du lendemain
    if veille and office.ident == CIRCONCISION:
        return Vepres(de, office)                               # PR, 1er janvier : « Et nulla fit commemoratio »
    candidates: list[tuple] = []    # mémoire, vient de ce jour, office en concurrence
    if n in (3, 4, 5, 6):
        # PR, 29 décembre : « cum commem. Dominicae et Octavarum » ; l'octave de Noël ne passe pas avant le dimanche
        premiere = veille or suivant.octave != '12-25' or suivant.nature != OCTAVE
        candidates.append((Memoire(ici if veille else suivant, False, False), veille, premiere))
    candidates += [(m, True, False) for m in j.commemoraisons if m.secondes and m.celebration.nature != MEMOIRE]
    candidates += [(m, False, False) for m in lendemain.commemoraisons if m.premieres and m.celebration.nature != MEMOIRE]
    if office.ident == OCTAVE_DE_LA_FETE_DIEU and not veille:
        candidates = [x for x in candidates if x[0].celebration.octave == '06-24' and x[0].celebration.jour_octave]     # RG XI, 7
    concurrent = {m.celebration.ident for m, _, c in candidates if c}
    retenues = R54.retenir(office, candidates, lambda m, de_ce_jour: m.celebration.ident in concurrent or _admise(
        office, m, de_ce_jour, veille), _ordre)
    return Vepres(de, office, (*R54._inseparables(office), *(x for m in retenues for x in (m, *R54._inseparables(m.celebration)))),
                  au_chapitre)
