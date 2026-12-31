# -*- encoding:utf-8 -*-
"""
    Règles du calendrier de 1960 : préséance, transferts, commémoraisons, vêpres.
    Les numéros « RG » renvoient aux Rubriques générales du Bréviaire et du Missel (1960).

    Ce module ne lit aucun fichier : il reçoit des célébrations et décide. Ordinarium.py l'alimente.
"""
import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Callable, Optional

# --- Célébrations -----------------------------------------------------------------------------

DIMANCHE, FERIE, VIGILE, OCTAVE, FETE, MEMOIRE, SAMEDI = (
    'dimanche', 'férie', 'vigile', 'octave', 'fête', 'mémoire', 'samedi')

# Fêtes du Seigneur : « Tables of Liturgical Days » (1960). La Purification est tenue pour telle
# (Variationes in Breviario et Missali, n. 45).
DU_SEIGNEUR = {'1', 'holy_name', 'easter_sunday', 'thur_ascension', 'pentecost', 'sun_pentecost_1',
               'thur_corpus_christi', 'sacred_heart', 'christ_king',
               '01-01', '01-06', '01-13', '02-02', '07-01', '08-06', '09-14', '11-09', '12-25'}
DE_LA_VIERGE = re.compile(r'Vierge Marie\b|Notre[- ]Dame|Immaculée Conception', re.I)
SES_PARENTS = re.compile(r'Époux|(?:Mère|Père) de la|Ordre des', re.I)  # saint Joseph, sainte Anne, saint Joachim, les Servites
DEFUNTS = '11-02'

# RG 91, jours de 1re classe nommés un par un
PLACES = {'12-25': 1, 'easter_sunday': 1, 'pentecost': 1,
          'thu_lent_6': 2, 'fri_lent_6': 2, 'sat_lent_6': 2,
          '01-06': 3, 'thur_ascension': 3, 'sun_pentecost_1': 3, 'thur_corpus_christi': 3,
          'sacred_heart': 3, 'christ_king': 3,
          '12-08': 4, '08-15': 4, '12-24': 5, '01-01': 5, DEFUNTS: 8, 'vigil_pentecost': 9}


@dataclass(frozen=True)
class Celebration:
    ident: str                      # identifiant du temporal, ou MM-JJ
    titre: str
    classe: int                     # 1 à 4 ; 5 pour une simple mémoire
    nature: str
    particuliere: bool = False      # calendrier d'un diocèse ou d'un pays
    mobile: bool = False
    privilegiee: bool = False       # pour une mémoire inscrite dans une fiche
    inseparable: bool = False       # saint Pierre et saint Paul, RG 110
    universel: str = ''             # fête propre : MM-JJ du même saint dans le calendrier universel
    memoires: tuple = ()            # commémoraisons inscrites ce jour-là
    fiche: Optional[dict] = field(default=None, compare=False, repr=False)

    @property
    def nom(self) -> str:
        """« Saint Antonin, Évêque et Confesseur » -> « Saint Antonin »"""
        return self.titre.split(',')[0].strip()

    @property
    def du_seigneur(self) -> bool:
        return self.ident in DU_SEIGNEUR

    @property
    def de_la_vierge(self) -> bool:
        return self.nature == SAMEDI or bool(
            not self.du_seigneur and DE_LA_VIERGE.search(self.titre) and not SES_PARENTS.search(self.titre))

    @property
    def de_la_saison(self) -> bool:
        return self.nature in (DIMANCHE, FERIE, OCTAVE)

    @property
    def place(self) -> tuple:
        """Rang dans la table de préséance (RG 91) ; le plus petit l'emporte, à égalité le mobile avant le fixe."""
        return self._numero(), not self.mobile

    def _numero(self) -> int:
        if self.ident in PLACES:
            return PLACES[self.ident]
        n, c = self.nature, self.classe
        if c == 1:
            return {DIMANCHE: 6, FERIE: 7, OCTAVE: 10}.get(n, 12 if self.particuliere else 11)
        if c == 2:
            if n == FETE and self.du_seigneur:
                return 14
            return {DIMANCHE: 15, OCTAVE: 17, FERIE: 18, VIGILE: 21}.get(n, 19 if self.particuliere else 16)
        if c == 3:
            if n == FERIE:
                return 25 if 'advent' in self.ident else 22
            return 26 if n == VIGILE else 23 if self.particuliere else 24
        return {SAMEDI: 27, FERIE: 28}.get(n, 29)


@dataclass(frozen=True)
class Commemoraison:
    celebration: Celebration
    privilegiee: bool
    laudes_seules: bool

    @property
    def titre(self) -> str:
        return self.celebration.titre


@dataclass(frozen=True)
class Journee:
    """Ce que les règles d'occurrence donnent pour un jour."""
    jour: date
    office: Celebration
    commemoraisons: tuple = ()      # admises, dans l'ordre
    transferee_du: Optional[date] = None
    dimanche: Optional[Celebration] = None      # le dimanche inscrit ce jour-là, même s'il cède la place

    @property
    def tient_lieu_de_dimanche(self) -> bool:
        return self.jour.weekday() == 6


@dataclass(frozen=True)
class Vepres:
    du_lendemain: bool
    office: Celebration
    commemoraisons: tuple = ()


# --- Couleur ----------------------------------------------------------------------------------

BLANC, ROUGE, VERT, VIOLET, NOIR, ROSE = range(6)  # models/fr/Color


def couleur_du_temps(jour: date, septuagesime: date, paques: date, pentecote: date, avent: date) -> int:
    """Couleur d'une férie sans fiche (RG 119, 123, 127 et 128)."""
    if jour < date(jour.year, 1, 14) or jour > date(jour.year, 12, 24):
        return BLANC
    if septuagesime <= jour < paques or jour >= avent:
        return VIOLET
    if paques <= jour < pentecote - timedelta(1):
        return BLANC
    return ROUGE if pentecote - timedelta(1) <= jour < pentecote + timedelta(7) else VERT


# --- Occurrence -------------------------------------------------------------------------------

def _privilegiee(c: Celebration) -> bool:
    """RG 109. Les féries de 4e classe ne sont jamais commémorées (RG 26)."""
    return (c.privilegiee or c.nature == DIMANCHE or c.classe == 1 or c.nature == OCTAVE
            or (c.nature == FERIE and c.classe <= 3))


def _exclue(c: Celebration, office: Celebration) -> bool:
    """RG 112 : même Personne divine, dimanche et mystère du Seigneur, deux offices du temps, Vierge et Vierge."""
    if office.du_seigneur and (c.du_seigneur or c.nature == DIMANCHE):
        return True
    if office.nature == DIMANCHE and c.du_seigneur:
        return True
    if office.de_la_saison and c.de_la_saison:
        return True
    return office.de_la_vierge and c.de_la_vierge


def _admettre(office: Celebration, dimanche: bool, candidates: list[Commemoraison]) -> tuple:
    """RG 111, 113 et 114 : nombre et ordre des commémoraisons admises."""
    inseparables = [c for c in candidates if c.celebration.inseparable]
    candidates = [c for c in candidates if c not in inseparables and not _exclue(c.celebration, office)]
    # Celles du temps d'abord, puis l'ordre de la table
    candidates.sort(key=lambda c: (not (c.privilegiee and c.celebration.de_la_saison), c.celebration.place))
    if office.classe == 1:
        # RG 23 et 30 : les vigiles de 1re classe n'admettent rien
        admises = [] if office.nature == VIGILE else [c for c in candidates if c.privilegiee][:1]
    elif office.classe == 2 and dimanche:
        privilegiees = [c for c in candidates if c.privilegiee]
        admises = (privilegiees or [c for c in candidates if c.celebration.classe == 2])[:1]
    else:
        admises = candidates[:1 if office.classe == 2 else 2]
    return tuple(inseparables + admises)


def _commemorer(c: Celebration, jour: date) -> Commemoraison:
    """RG 108 : une commémoraison privilégiée se fait à laudes et à vêpres, une commémoraison ordinaire à laudes seules."""
    privilegiee = _privilegiee(c)
    laudes_seules = not (privilegiee or c.inseparable)
    if c.nature == FERIE:
        laudes_seules = jour.weekday() == 5  # RG 27 : l'office de la férie finit après none le samedi
    return Commemoraison(c, privilegiee, laudes_seules)


def resoudre(jour: date, celebrations: list[Celebration], transferee_du: Optional[date] = None) -> Journee:
    """Office du jour et commémoraisons (RG 92-95, 106-114). Les transferts sont déjà faits."""
    office = min(celebrations, key=lambda c: c.place)
    candidates = []
    for c in celebrations:
        # RG 95 et 112 d : le même saint deux fois (calendrier propre et calendrier universel) ne se commémore pas
        if c is not office and c.titre and c.nom != office.nom and (
                _privilegiee(c) or c.nature in (FETE, VIGILE, MEMOIRE)):
            candidates.append(_commemorer(c, jour))
        # RG 110 c : les inséparables suivent leur fête, célébrée ou commémorée
        for m in c.memoires:
            if not m.inseparable or c is office:
                candidates.append(_commemorer(m, jour))
    return Journee(jour, office, _admettre(office, jour.weekday() == 6, candidates), transferee_du,
                   next((c for c in celebrations if c.nature == DIMANCHE), None))


# --- Transferts -------------------------------------------------------------------------------

Lecteur = Callable[[date], list]


class Annee:
    """Résout les jours d'une année, transferts compris. `lire(jour)` donne les célébrations inscrites à ce jour."""

    def __init__(self, annee: int, lire: Lecteur) -> None:
        self.annee, self._lire = annee, lire
        self._ajouts: dict[date, tuple[Celebration, date]] = {}
        self._retraits: dict[date, set[str]] = {}
        self._transferer()

    def _inscrites(self, jour: date) -> list[Celebration]:
        presentes = [c for c in self._lire(jour) if c.ident not in self._retraits.get(jour, ())]
        if jour in self._ajouts:
            presentes.append(self._ajouts[jour][0])
        return presentes

    def _celebrations(self, jour: date) -> list[Celebration]:
        presentes = self._inscrites(jour)
        # D'une vigile omise il ne reste que les mémoires inscrites ce jour-là (saint Romain, le 9 août)
        return [replace(c, titre='', classe=5, nature=MEMOIRE)
                if c.nature == VIGILE and c.classe in (2, 3) and not self._vigile_observee(c, jour, presentes) else c
                for c in presentes]

    def _vigile_observee(self, vigile: Celebration, jour: date, presentes: list[Celebration]) -> bool:
        """RG 33 : omise le dimanche, un jour de fête de 1re classe, ou si sa fête est transférée ou commémorée."""
        if jour.weekday() == 6 or any(c.classe == 1 and c.nature == FETE for c in presentes):
            return False
        suivant = jour + timedelta(1)
        fete = min(self._inscrites(suivant), key=lambda c: c.place)
        # Une vigile du sanctoral attend la fête inscrite au lendemain ; celle de l'Ascension la précède toujours
        return vigile.mobile or fete.ident == vigile.ident.replace(f'{jour:%m-%d}', f'{suivant:%m-%d}')

    def _transferer(self) -> None:
        """RG 95-99 : seules les fêtes de 1re classe se transfèrent, au premier jour qui n'est ni de 1re ni de 2e classe."""
        empechees = []
        jour = date(self.annee, 1, 1)
        while jour.year == self.annee:
            presentes = self._lire(jour)
            # RG 16 b : le dimanche l'emporte sur la Commémoration des défunts
            office = min((c for c in presentes if c.ident != DEFUNTS or jour.weekday() != 6), key=lambda c: c.place)
            for c in presentes:
                if c is not office and c.classe == 1 and c.nature == FETE:
                    self._retraits.setdefault(jour, set()).add(c.ident)
                    # RG 95 : deux fêtes de la même Personne divine : la moindre est omise
                    if not (c.du_seigneur and office.du_seigneur):
                        empechees.append((c, jour))
            jour += timedelta(1)
        # RG 96 a : l'Annonciation a pour siège propre le lundi après le dimanche in albis ; elle se place avant les autres
        for c, origine in sorted(empechees, key=lambda e: (e[0].ident != '03-25', e[0].place, e[1])):
            cible = origine + timedelta(1)
            while c.ident != DEFUNTS and min(self._inscrites(cible), key=lambda x: x.place).classe <= 2:
                cible += timedelta(1)
            self._ajouts[cible] = (replace(c, mobile=True), origine)

    def journee(self, jour: date) -> Journee:
        origine = self._ajouts[jour][1] if jour in self._ajouts else None
        resultat = resoudre(jour, self._celebrations(jour), origine)
        # Une fête transférée ailleurs évincée par plus digne ne se signale pas
        if origine and resultat.office.ident != self._ajouts[jour][0].ident:
            return replace(resultat, transferee_du=None)
        return resultat


# --- Concurrence ------------------------------------------------------------------------------

def premieres_vepres(j: Journee) -> bool:
    """RG 13 et 37 : les dimanches, les fêtes de 1re classe, et celles du Seigneur qui tiennent lieu de dimanche."""
    c = j.office
    if c.nature == DIMANCHE or c.ident == '01-01':
        return True
    if c.nature == VIGILE and j.dimanche:
        return True  # 24 décembre un dimanche : premières vêpres du 4e dimanche de l'Avent
    if c.nature != FETE or c.ident == DEFUNTS:
        return False
    return c.classe == 1 or (c.classe == 2 and c.du_seigneur and j.tient_lieu_de_dimanche)


def _finit_a_none(j: Journee) -> bool:
    """RG 27, 34, 76 et 79 : féries et octaves le samedi, vigiles, office de la Vierge le samedi."""
    c = j.office
    # Commémoraison des défunts : usage constaté dans Divinum Officium, sans numéro dans les Rubriques générales
    return c.nature in (VIGILE, SAMEDI) or c.ident == DEFUNTS or (
        j.jour.weekday() == 5 and c.nature in (FERIE, OCTAVE) and c.ident != '01-01')


def _dimanche_empeche(j: Journee) -> list[Commemoraison]:
    """RG 108 : le dimanche qu'une fête remplace se commémore dès ses premières vêpres."""
    return [c for c in j.commemoraisons if c.celebration.nature == DIMANCHE]


def vepres(j: Journee, lendemain: Journee) -> Vepres:
    """RG 103-105 : la classe la plus haute l'emporte ; à classe égale, vêpres du jour et mémoire du lendemain."""
    office, suivant = j.office, lendemain.office
    if suivant.nature == VIGILE and lendemain.dimanche:
        suivant = lendemain.dimanche
    du_jour = [c for c in j.commemoraisons if not c.laudes_seules]
    # Le Samedi saint garde son office jusqu'à complies (RG 27)
    if not premieres_vepres(lendemain) or office.ident == 'sat_lent_6':
        return Vepres(False, office, tuple(du_jour))
    if _finit_a_none(j):
        return Vepres(True, suivant, tuple(_dimanche_empeche(lendemain)) if suivant is lendemain.office else ())
    if suivant.classe < office.classe:
        candidates = du_jour + [_commemorer(office, j.jour)] + _dimanche_empeche(lendemain)
        # Le jour octave est du même mystère que l'octave
        if suivant.ident == '01-01':
            candidates = []
        return Vepres(True, suivant, _admettre(suivant, lendemain.tient_lieu_de_dimanche,
                                               [c for c in candidates if not c.celebration.inseparable]))
    return Vepres(False, office, _admettre(office, j.tient_lieu_de_dimanche,
                                           du_jour + [_commemorer(suivant, lendemain.jour)]))
