# -*- encoding:utf-8 -*-
"""
    Règles du calendrier de 1955 (en vigueur au 1er janvier 1956) : préséance, transferts, commémoraisons, vêpres.

    CN : décret Cum nostra hac aetate, 23 mars 1955 (titre, numéro). « Ce qui n'y est pas nommé ne change pas » (I, 1).
    AV : Additiones et Variationes ad normam Bullae « Divino afflatu », que le décret laisse en vigueur.
    RB : Rubriques générales du bréviaire.
    MR : Missale Romanum, édition de 1957 ; les rites de son calendrier précèdent la réduction du décret.

    Ce module ne lit aucun fichier : il reçoit des célébrations et décide. Ordo1955.py l'alimente.
"""
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Callable, Optional

from controllers.Rubriques1960 import DIMANCHE, FERIE, FETE, MEMOIRE, OCTAVE, SAMEDI, VIGILE, Commemoraison

# Rites (CN II, 1 et 20 : l'ancien semi-double devient simple ; II, 21 : l'ancien simple n'est plus qu'une mémoire)
PREMIERE, SECONDE, MAJEUR, DOUBLE, SIMPLE, SANS_OFFICE = range(1, 7)

# Dignité des personnes (AV II, 1 d)
SEIGNEUR, VIERGE, ANGES, JEAN_BAPTISTE, JOSEPH, APOTRES, EVANGELISTES, SAINTS = range(8)

DEFUNTS, NOEL, CIRCONCISION, SAMEDI_SAINT = 'defunts', '12-25', '01-01', 'Quad6-6'
APRES_NOEL = {'12-26', '12-27', '12-28'}


@dataclass(frozen=True)
class Celebration:
    ident: str                      # MM-JJ du sanctoral, ou code du temporal (« Adv1-0 »)
    titre: str
    rite: int
    nature: str
    personne: int = SAINTS
    solennelle: bool = False        # fête chômée, même si elle ne l'est plus (AV II, 1 b)
    secondaire: bool = False        # AV II, 1 c
    majeure: bool = False           # férie majeure non privilégiée
    privilegiee: bool = False       # l'emporte sur toute fête
    toujours: bool = False          # sa mémoire ne s'omet jamais (CN III, 2)
    laudes_seules: bool = False     # Quatre-Temps de septembre
    inseparables: tuple = ()        # saint Pierre et saint Paul
    fiche: Optional[dict] = field(default=None, compare=False, repr=False)

    # Ce que les heures et la messe demandent aussi aux célébrations de 1960 : pas de calendrier propre en 1955,
    # et saint Paul commémoré avec saint Pierre l'est comme les autres, antienne et verset compris
    particuliere, inseparable, universel, mobile = False, False, None, False

    @property
    def classe(self) -> int:
        return min(self.rite, 3)

    @property
    def de_la_vierge(self) -> bool:
        return self.personne == VIERGE

    @property
    def du_seigneur(self) -> bool:
        return self.nature == FETE and self.personne == SEIGNEUR

    @property
    def transferable(self) -> bool:
        """AV IV, 3 et 4 : les doubles de 1re et de 2e classe, eux seuls."""
        return self.nature == FETE and self.rite <= SECONDE and self.ident != DEFUNTS

    @property
    def noblesse(self) -> tuple:
        """AV II, 1 : le rite, la solennité, la fête primaire avant la secondaire, la dignité de la personne."""
        return self.rite, not self.solennelle, self.secondaire, self.personne

    @property
    def place(self) -> tuple:
        """Table d'occurrence ; le plus petit l'emporte."""
        return self._numero(), self.noblesse, self.ident

    def _numero(self) -> int:
        n, r = self.nature, self.rite
        if self.privilegiee:
            # MR, 24 décembre : la vigile de Noël l'emporte sur le 4e dimanche de l'Avent, dont on fait mémoire
            return 0 if n == VIGILE else 1          # CN II, 3, 8 et 12 ; AV, table des féries privilégiées
        if self.ident == DEFUNTS:
            return 2                                # AV IV, 6
        if n == FETE and r == PREMIERE:
            return 3
        if n == DIMANCHE and r == SECONDE:
            return 4                                # Septuagésime, Sexagésime, Quinquagésime
        if n == FETE and r == SECONDE:
            return 5
        if self.du_seigneur:
            return 6                                # AV IV, 2 ; CN II, 7
        if n == DIMANCHE:
            return 7
        if n == FETE and r <= DOUBLE:
            return 8 if r == MAJEUR else 9
        if n == OCTAVE:
            return 10                               # octave de Noël : elle ne cède pas aux simples (AV, tables)
        if n == FERIE and self.majeure:
            return 11
        # RB VIII, 1 : « De Festo Simplici, in Sabbato occurrente, fit tantum commemoratio »
        return {VIGILE: 12, SAMEDI: 13, FETE: 14, FERIE: 15}.get(n, 16)


@dataclass(frozen=True)
class Journee:
    """Ce que les règles d'occurrence donnent pour un jour."""
    jour: date
    office: Celebration
    commemoraisons: tuple = ()
    transferee_du: Optional[date] = None
    dimanche: Optional[Celebration] = None      # le dimanche inscrit ce jour-là, même s'il cède la place
    ferie: Optional[Celebration] = None         # l'office du temps, qui reprend aux vêpres d'un simple
    au_choix: Optional[Celebration] = None      # CN II, 22 : en carême, l'autre office permis


@dataclass(frozen=True)
class Vepres:
    de: str                                     # « today », « tomorrow » ou « feria »
    office: Celebration
    commemoraisons: tuple = ()
    du_chapitre: bool = False                   # psaumes du jour, puis tout du lendemain


# --- Occurrence -------------------------------------------------------------------------------

def _commemorer(c: Celebration, jour: date) -> Commemoraison:
    """Dimanches, fêtes et octave de Noël à laudes et à vêpres ; simples, vigiles et mémoires à laudes seules."""
    if c.nature == FERIE:
        seules = c.laudes_seules or not c.toujours or jour.weekday() == 5
    else:
        seules = c.nature in (VIGILE, MEMOIRE, SAMEDI) or (c.nature == FETE and c.rite >= SIMPLE)
    return Commemoraison(c, c.toujours, seules)


def _suivies(commemoraisons: list) -> list:
    """MR, 18 et 25 janvier, 22 février, 30 juin, 1er août : saint Paul suit saint Pierre, et saint Pierre saint Paul."""
    return [x for c in commemoraisons
            for x in (c, *(Commemoraison(i, c.privilegiee, c.laudes_seules) for i in c.celebration.inseparables))]


def _admettre(office: Celebration, dimanche: bool, candidates: list) -> tuple:
    """CN III, 2 à 4 : ce qui ne s'omet jamais d'abord, puis une ou deux mémoires, et jamais plus de trois oraisons."""
    if office.ident == DEFUNTS or office.nature == OCTAVE and office.privilegiee:
        return ()                               # AV VII, 3 ; CN II, 12
    # AV IV, 7 : de deux fêtes de la Vierge, la moindre s'omet
    candidates = [c for c in candidates
                  if not (office.personne == VIERGE and c.celebration.personne == VIERGE)]
    propres = _suivies([Commemoraison(office, False, False)])[1:]           # MR : « ante omnes alias »
    candidates.sort(key=lambda c: c.celebration.place)
    toujours = propres + [c for c in candidates if c.celebration.toujours]
    # L'octave de Noël se commémore comme avant (CN II, 13), après les doubles (AV VII, 5), s'il reste une oraison
    octave = [c for c in candidates if c.celebration.nature == OCTAVE]
    autres = [c for c in candidates if not c.celebration.toujours and c not in octave]
    if office.privilegiee or office.rite == PREMIERE:
        autres = []
    elif office.rite == SECONDE or dimanche:
        autres = _suivies(autres[:1])
    else:
        autres = _suivies(autres)
    return tuple((toujours + autres + octave)[:max(2, len(toujours))])


def resoudre(jour: date, celebrations: list[Celebration], transferee_du: Optional[date] = None) -> Journee:
    """Office du jour et commémoraisons. Les transferts sont déjà faits."""
    office = min(celebrations, key=lambda c: c.place)
    candidates = [_commemorer(c, jour) for c in celebrations
                  if c is not office and c.nature != SAMEDI and (c.nature != FERIE or c.majeure)]
    ferie = next((c for c in celebrations if c.nature in (FERIE, OCTAVE)), None)
    au_choix = None
    if ferie and ferie.majeure and ferie.ident.startswith('Quad'):
        # CN II, 22 : du mercredi des Cendres au samedi avant les Rameaux, de la férie ou de la fête
        au_choix = ferie if office.nature == FETE and office.rite > SECONDE else min(
            (c for c in celebrations if office is ferie and c.nature == FETE), key=lambda c: c.place, default=None)
    return Journee(jour, office, _admettre(office, jour.weekday() == 6, candidates), transferee_du,
                   next((c for c in celebrations if c.nature == DIMANCHE), None), ferie, au_choix)


def de_l_autre(j: Journee) -> Journee:
    """La même journée, avec l'office que CN II, 22 permet au lieu du premier, qui passe en mémoire."""
    reste = [c for c in j.commemoraisons if c.celebration not in (j.au_choix, *j.office.inseparables)]
    return replace(j, office=j.au_choix, au_choix=j.office,
                   commemoraisons=_admettre(j.au_choix, j.jour.weekday() == 6, reste + [_commemorer(j.office, j.jour)]))


# --- Transferts -------------------------------------------------------------------------------

Lecteur = Callable[[date], list]


class Annee:
    """Résout les jours d'une année, transferts compris. `lire(jour)` donne les célébrations inscrites à ce jour."""
    resoudre = staticmethod(resoudre)

    def __init__(self, annee: int, lire: Lecteur) -> None:
        self.annee, self._lire = annee, lire
        self._ajouts: dict[date, tuple[Celebration, date]] = {}
        self._retraits: dict[date, dict[str, Celebration]] = {}
        self._transferer()

    @staticmethod
    def _libre(jour: date, presentes: list[Celebration], fete: Optional[Celebration] = None) -> bool:
        """AV IV, 3 : ni double de 1re ou de 2e classe, ni dimanche, ni jour privilégié."""
        return jour.weekday() != 6 and min(presentes, key=lambda c: c.place).place[0] > 5

    def _transferer(self) -> None:
        """AV IV, 3 et RB X, 7 : au premier jour libre ; de plusieurs fêtes, la plus noble d'abord."""
        attente: list[tuple[Celebration, date]] = []
        jour = date(self.annee, 1, 1)
        while jour.year == self.annee:
            presentes = self._lire(jour)
            choisie = next((a for a in sorted(attente, key=lambda a: a[0].noblesse) if self._libre(jour, presentes, a[0])), None)
            if choisie:
                attente.remove(choisie)
                self._ajouts[jour] = choisie
            office = min(presentes, key=lambda c: c.place)
            for c in presentes:
                if c is not office and c.transferable:
                    self._retraits.setdefault(jour, {})[c.ident] = c
                    attente.append((c, jour))
            jour += timedelta(1)

    def empechees(self, jour: date) -> list[Celebration]:
        """Fêtes de ce jour transférées à un autre."""
        return list(self._retraits.get(jour, {}).values())

    def journee(self, jour: date) -> Journee:
        celebrations = [c for c in self._lire(jour) if c.ident not in self._retraits.get(jour, ())]
        ajout, origine = self._ajouts.get(jour, (None, None))
        return self.resoudre(jour, celebrations + ([ajout] if ajout else []), origine)


# --- Concurrence ------------------------------------------------------------------------------

def _premieres_vepres(j: Journee) -> Optional[Celebration]:
    """CN IV, 11 : les dimanches, les doubles de 1re et de 2e classe, et eux seuls."""
    c = j.office
    if c.nature == VIGILE and j.dimanche:
        return j.dimanche                       # MR, 24 décembre un dimanche : la vigile commence à matines
    if c.nature == DIMANCHE or c.nature == FETE and (
            c.rite <= SECONDE or c.du_seigneur and j.jour.weekday() == 6):
        return c                                # CN II, 7 : la fête du Seigneur prend la place du dimanche
    return None


def _finit_a_none(j: Journee) -> bool:
    """RB VI, 3 et XI, 8 : vigiles, simples, office de la Vierge le samedi ; et tout le temps, le samedi."""
    c = j.office
    if c.ident == SAMEDI_SAINT:
        return False
    return c.nature in (VIGILE, SAMEDI) or c.ident == DEFUNTS or (c.nature == FETE and c.rite >= SIMPLE) or (
        j.jour.weekday() == 5 and (c.nature == FERIE or c.nature == OCTAVE and c.privilegiee))


def _rang_aux_vepres(c: Celebration) -> int:
    """CN II, 3 ; AV VI, 1 et 2 : les dimanches mineurs cèdent aux fêtes du Seigneur, les autres aux deux 1res classes."""
    if c.privilegiee:
        return 0
    if c.nature == DIMANCHE:
        return 3 if c.rite == SECONDE else 5
    if c.nature == FETE and c.rite <= SECONDE:
        return c.rite
    return 4 if c.du_seigneur else 6


def vepres(j: Journee, lendemain: Journee) -> Vepres:
    """RB XI ; AV VI et VII ; CN III et IV, 11."""
    office, suivant = j.office, _premieres_vepres(lendemain)
    # Pierre ou Paul reviennent avec la fête qu'ils suivent
    du_jour = [c for c in j.commemoraisons if not c.laudes_seules and c.celebration.nature != MEMOIRE]
    # Le dimanche qu'une fête remplace demain se commémore dès ce soir (AV IV, 2)
    demain = [c for c in lendemain.commemoraisons if suivant is lendemain.office and c.celebration.nature == DIMANCHE]

    if _finit_a_none(j):
        # Rien de l'office fini ; reste la mémoire du temps, s'il ne finit pas lui aussi (RB XI, 9)
        temps = [c for c in du_jour if c.celebration.nature != FETE]
        if suivant:
            return Vepres('tomorrow', suivant,
                          _admettre(suivant, lendemain.jour.weekday() == 6, temps + demain)
                          if suivant.ident not in (NOEL, CIRCONCISION) else ())
        return Vepres('feria', j.ferie or office, tuple(c for c in temps if c.celebration is not j.ferie))

    if not suivant or office.ident == SAMEDI_SAINT:
        return Vepres('today', office, _admettre(office, j.jour.weekday() == 6, du_jour))

    ici, la = _rang_aux_vepres(office), _rang_aux_vepres(suivant)
    # Après Noël chaque fête garde ses vêpres, avec les psaumes de Noël (AV VI, 3 ; CN II, 13)
    if (la, suivant.noblesse) <= (ici, office.noblesse) and office.ident not in APRES_NOEL:
        candidates = du_jour + demain
        if office.nature != FERIE or office.toujours and j.jour.weekday() != 5:
            candidates.append(_commemorer(office, j.jour))
        # AV VII, 2 : à la Circoncision, ni le dimanche ni les doubles ; l'octave est du même mystère
        if suivant.ident == CIRCONCISION:
            candidates = []
        return Vepres('tomorrow', suivant, _admettre(suivant, lendemain.jour.weekday() == 6, candidates),
                      (la, suivant.noblesse) == (ici, office.noblesse))
    return Vepres('today', office, _admettre(office, j.jour.weekday() == 6,
                                             du_jour + [_commemorer(suivant, lendemain.jour)] + demain))
