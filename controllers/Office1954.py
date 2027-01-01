# -*- encoding:utf-8 -*-
"""
    Office heure par heure, rubriques de 1954 : ce qui diffère de celui de 1955 (voir Office1955 et Office1960).

    Rubriques1954 décide de l'office, des mémoires et des vêpres ; Ordo1954, des débuts de livres de l'Écriture à reporter.
    Sigles : voir Rubriques1954.
"""
import re
from datetime import date, timedelta
from typing import Optional

from controllers import Office1955 as O55
from controllers import Office1960 as O
from controllers import Rubriques1954 as R
from controllers.Office1960 import ORDINAIRE, Ligne, Partie, donnees


class Livret(O.Livret):
    rubriques = '1954'


FICHIERS = O55.FICHIERS
OCCURRENTE = "de l'Écriture occurrente"
# AV I, 2 : fêtes de neuf leçons qui, avec les doubles de 1re et de 2e classe, gardent tout leur propre
PERSONNES_DE_AV_I_2 = (R.SEIGNEUR, R.VIERGE, R.ANGES, R.JEAN_BAPTISTE, R.JOSEPH, R.APOTRES, R.EVANGELISTES)
DIMANCHES_DES_OCTAVES = (*O55.DIMANCHES_DES_OCTAVES, 'Nat1-0')
# Trois hymnes propres qui se suivent, d'après les tables de Divinum Officium (Tabulae/Transfer, « Hy »)
HYMNES_QUI_SE_SUIVENT = {'03-19', '05-18', '06-24', '07-22', '10-20'}
# RB XXVI, 3 et 10 ; propre de janvier : ces octaves gardent leur neuvième leçon
OCTAVES_SANS_NEUVIEME_D_UN_SAINT = ('Pent01-4', '01-06')


def fichier(c: R.Celebration, jour: date, rubriques: str = '1954') -> str:
    """Fichier de Divinum Officium où sont les parties de cette célébration."""
    if c.fiche and not (c.nature == R.OCTAVE and c.fiche['source'].endswith('-0')):     # le dimanche a sa propre fiche
        return c.fiche['source']
    if c.ident == 'Quad5-5':
        return 'Tempora/Quad5-5Feria'
    if c.octave == '06-29':
        return 'Sancti/07-03oct'                # cette octave a ses propres antiennes
    if c.octave:                                # les données omettent les jours qu'une fête empêche toujours
        fetes = donnees('sanctoral', rubriques).get(c.octave)
        return (fetes[0] if fetes else donnees('temporal', rubriques)[c.octave])['source']
    if c.ident in FICHIERS:
        return FICHIERS[c.ident]
    if c.nature == R.SAMEDI:
        return O._sainte_vierge_au_samedi(jour)
    return O.fichier_du_temporal(jour, rubriques)


def debute_un_livre(livret: O.Livret) -> bool:
    """« Incipit liber Job » : RB XXVI, 6, ces leçons-là ne s'omettent pas."""
    return any(re.match('Inc[ií]p', (livret.propre(f'Lectio{n}')[0] or {}).get('titre', '')) for n in (1, 2, 3))


class Office(O55.Office):
    """
    `commemores` : célébrations dont l'office fait mémoire, dans l'ordre. `avant`, `apres` : fichiers du temporal
    dont le début d'un livre est reporté ou avancé à ce jour, selon qu'il précède ou suit l'Écriture du jour.
    `octaves` : celles où tombe ce jour, commémorées ou non. `sans_premieres` : l'office n'a rien eu des vêpres de la veille.
    """
    Livret, rubriques = Livret, Livret.rubriques
    # Tempora/Quad6-4 à Quad6-6 de Divinum Officium : « dicuntur Vesperæ sine cantu »
    SOIRS_DU_TRIDUUM = {(4, 'vepres'): 'sans chant, après la messe', (5, 'vepres'): 'sans chant, après la messe des Présanctifiés'}

    @classmethod
    def fichier(cls, c: R.Celebration, jour: date) -> str:
        return fichier(c, jour, cls.rubriques)

    def __init__(self, celebration: R.Celebration, jour: date, veille: bool = False, commemores: tuple = (),
                 avant: tuple = (), apres: tuple = (), octaves: tuple = (), sans_premieres: bool = False) -> None:
        super().__init__(celebration, jour, veille, commemores)
        self.octaves, self.sans_premieres = octaves, sans_premieres
        self.regles = re.sub('(?i)horas1960 feria', '', self.regles)
        self.avant, self.apres = ([self.Livret(nom, jour) for nom in noms] for noms in (avant, apres))

    # --- Forme de l'office ---

    @property
    def neuf_lecons(self) -> bool:
        return self.c.nature in (R.FETE, R.OCTAVE) and self.c.rite <= R.SEMIDOUBLE

    @property
    def tout_du_propre(self) -> bool:
        """AV I, 2 : à laudes, aux heures et à complies les psaumes du dimanche ; à matines et à vêpres ceux du propre."""
        c = self.c
        if c.nature == R.OCTAVE:
            return c.personne == R.SEIGNEUR and c.ordre < R.OCTAVE_SIMPLE
        if c.nature == R.DIMANCHE:
            return c.ident in (*DIMANCHES_DES_OCTAVES, 'Pasc0-0', 'Pasc7-0')
        if c.nature == R.VIGILE:
            return c.rite <= R.SEMIDOUBLE
        return c.nature == R.FETE and self.neuf_lecons and (c.rite <= R.SECONDE or c.personne in PERSONNES_DE_AV_I_2)

    @property
    def psaumes_du_dimanche(self) -> bool:
        return self.tout_du_propre and not self.des_defunts and self.c.ident != R.NOEL_VEILLE or super().psaumes_du_dimanche

    @property
    def petites_heures_festives(self) -> bool:
        return self.tout_du_propre or self.c.nature == R.FERIE and self.c.privilegiee

    @property
    def trois_nocturnes(self) -> bool:
        """RB XIII et XXVI, 1"""
        if self.triduum or self.des_defunts or self.c.ident in (R.VEILLE_DE_L_EPIPHANIE, R.VEILLE_DE_LA_PENTECOTE):
            return True
        if self.semaine.startswith(('Pasc0', 'Pasc7')):
            return False
        return self.dominical or self.neuf_lecons

    @property
    def dans_une_octave(self) -> bool:
        """RB XXXIV, 2 et XXXV : l'octave de l'office, ou celle dont il fait mémoire."""
        return bool(self.c.octave) or self.c.ident in DIMANCHES_DES_OCTAVES \
            or self.semaine in ('Pasc0', 'Pasc7')

    def _efface_les_suffrages(self, commemores: tuple) -> bool:
        """
        RB XXXIV, 2 et XXXV, 1 ; AV VIII, 3 : ni suffrage ni prières du dimanche aux doubles, dans les octaves et aux
        jours où l'on fait mémoire d'un double ou d'une octave quelconque.
        """
        c = self.c
        double = c.nature in (R.FETE, R.OCTAVE) and c.rite <= R.DOUBLE \
            or c.ident in ('Pasc0-0', 'Pasc1-0', 'Pasc7-0')         # ces dimanches sont doubles (MR)
        return double or self.dans_une_octave or self.triduum or self.des_defunts or any(
            x.octave or x.nature == R.FETE and x.rite <= R.DOUBLE for x in commemores)

    # --- Suffrage, prières, symbole de saint Athanase ---

    def suffrage(self, commemores: tuple) -> Optional[Partie]:
        """RB XXXV ; AV VIII, 3 : de tous les saints, de l'octave de l'Épiphanie à la Passion et de la Pentecôte à l'Avent."""
        s, fixe = self.semaine, f'{self.jour:%m-%d}'
        if self._efface_les_suffrages(commemores) or self.omis('Suffragium') or self.c.ident == '10-31/vigile' or s.startswith(('Adv', 'Nat', 'Quad5', 'Quad6', 'Pasc6')) \
                or '01-02' <= fixe <= '01-13' or self.c.nature == R.VIGILE and self.c.ident in ('Pasc5-3', R.NOEL_VEILLE):
            return None
        pascal = s.startswith('Pasc')
        cle = 'Paschale' if pascal else 'Divino1' if self.c.de_la_vierge else 'Divino'
        antienne, verset, oraison = self._psautier('Suffrages', f'Suffragium {cle}')
        ligne = Ligne(f'Ant. {antienne} — ℣. {verset} — Or. {oraison}', note='De la croix' if pascal else 'De tous les saints')
        return Partie('suffrage', (ligne,), ORDINAIRE)

    @property
    def _prieres_feriales(self) -> bool:
        """RB XXXIV, 3 : féries de l'Avent, du carême et des Quatre-Temps ; vigiles, sauf celles de Noël et du temps pascal."""
        c = self.c
        if self.omis('Preces') or self.semaine.startswith('Pasc'):
            return False
        return c.nature == R.FERIE and (c.feries_du_temps or c.majeure) or c.nature == R.VIGILE and c.rite == R.SIMPLE

    def preces(self, heure: str) -> bool:
        return False                            # voir prieres, dont les règles ne sont pas celles de 1960

    def prieres(self, heure: str, commemores: tuple) -> Optional[Partie]:
        """RB XXXIV"""
        feriales = self._prieres_feriales and not self.veille
        if heure == 'vepres':
            feriales = feriales and self.c.nature == R.FERIE    # RB XXXIV, 5 : pas aux vêpres des vigiles
        textes = []
        if heure in ('prime', 'complies'):
            exclue = self.c.ident in (R.VEILLE_DE_L_EPIPHANIE, R.VEILLE_DE_LA_PENTECOTE, R.APRES_L_ASCENSION, R.NOEL_VEILLE)
            if not exclue and not self._efface_les_suffrages(commemores) and not self.omis('Preces'):
                textes = ['dominicáles']
        if feriales and heure != 'complies':
            textes.append('feriáles')
        return Partie('preces', (Ligne('Preces ' + ' et '.join(textes)),), ORDINAIRE) if textes else None

    @property
    def symbole_d_athanase(self) -> bool:
        """AV VIII, 2 et 3 : à la Trinité, et aux dimanches après l'Épiphanie et la Pentecôte sans mémoire d'un double ou d'une octave."""
        if self.c.ident == 'Pent01-0':
            return True
        return self.dominical and self.feria == 0 and self.semaine.startswith(('Epi', 'Pent')) \
            and not self._efface_les_suffrages(self.commemores)

    # --- Matines ---

    @property
    def te_deum(self) -> bool:
        return self.c.ident == R.VEILLE_DE_L_EPIPHANIE or super().te_deum     # propre de la vigile : office comme aux fêtes

    def _versets_du_psautier(self, psalmodie: list) -> tuple[list[str], str]:
        if not self.du_temps and self.temps in ('Nat', 'Epi') and self.c.ident != R.NOEL_VEILLE:
            return self._en_versets(psalmodie), f'du {O.JOURS[self.feria]}'       # AV I, 5 et 6 : comme pendant l'année
        return super()._versets_du_psautier(psalmodie)

    @property
    def _octave_du_seigneur(self) -> Optional[O.Livret]:
        """L'octave privilégiée où tombe ce jour : ses répons remplacent ceux de l'Écriture (AV I, 4)."""
        if self.c.nature == R.OCTAVE and self.c.personne == R.SEIGNEUR or self.c.ident in O55.DIMANCHES_DES_OCTAVES:
            return self.livret
        octave = next((c for c in self.octaves if c.personne == R.SEIGNEUR and c.ordre < R.OCTAVE_SIMPLE), None)
        return octave and self.Livret(self.fichier(octave, self.jour), self.jour)

    def _repons(self, n: int) -> str:
        """AV I, 4 : avec l'Écriture occurrente, les répons de la férie, ceux du dimanche s'il est reporté, ou de l'octave."""
        section = f'Responsory{n}'
        if n > 3 and self.c.anticipe and self.c.ident == 'Pent23-0':    # RB XXVII, 6 : ceux des dimanches de novembre
            return self.Livret('Tempora/111-0', self.jour).propre(section)[0] or ''
        if self.c.nature == R.OCTAVE and self.homelie_occurrente:
            return self.livret.chercher(section)[0] or ''       # les leçons de la fête reviennent, avec leurs répons
        if n > 3 or not self.lit_l_ecriture:
            return super()._repons(n)
        if self.c.nature in (R.FETE, R.DIMANCHE) and (propre := self.livret.propre(section)[0]):
            return propre
        if octave := self._octave_du_seigneur:
            return octave.chercher(section)[0] or ''
        if self.avant and re.search('-0a?$|Pent01-1$', self.avant[0].nom) and (repons := self.avant[0].propre(section)[0]):
            return repons
        if repons := self.ecriture.propre(section)[0]:
            return repons
        return super()._repons(n)

    def matines(self) -> list[Optional[Partie]]:
        return self._hymnes_reportees('matines', super().matines())

    def _hymnes_reportees(self, heure: str, parties: list) -> list:
        """
        L'hymne des premières vêpres, si elles ne se sont pas dites, passe à matines, celle de matines à laudes et celle de
        laudes aux secondes vêpres ; si celles-ci ne se disent pas non plus, elle se joint à celle de matines.
        """
        if not self.sans_premieres or self.c.ident not in HYMNES_QUI_SE_SUIVENT:
            return parties
        vepres, matines, laudes = (self.livret.propre(f'Hymnus {h}')[0] for h in ('Vespera', 'Matutinum', 'Laudes'))
        jointes = self.sans_premieres == 'ni secondes'
        ligne = {'matines': Ligne(vepres, note=f'puis {matines}, sous une seule doxologie') if jointes
                 else Ligne(vepres, note='des premières vêpres'),
                 'laudes': Ligne(laudes if jointes else matines), 'vepres': Ligne(laudes)}[heure]
        return [Partie('hymne', (ligne,), 'propre') if p and p.code == 'hymne' else p for p in parties]

    def _heure_majeure(self, heure: str, latin: str, n: int, memoires) -> list[Optional[Partie]]:
        parties = super()._heure_majeure(heure, latin, n, memoires)
        return parties if n == 1 else self._hymnes_reportees(heure, parties)

    def _reportees(self) -> list[tuple[O.Livret, int]]:
        """Les trois premières leçons quand un début de livre est reporté : (livret, rang de la leçon)."""
        jour = self.ecriture if debute_un_livre(self.ecriture) and not self._homelie(self.ecriture) else None
        if self.avant:
            livrets = self.avant + ([jour] if jour else [])
        elif self.apres:
            livrets = [self.ecriture] + self.apres
        else:
            return []
        livrets = livrets[:3]
        # Un livret : ses trois leçons ; deux ou trois : le début de chacun, et la suite de l'Écriture du jour
        if self.apres:
            seules = 3 - len(self.apres)
            return [(self.ecriture, n + 1) for n in range(seules)] + [(l, 1) for l in self.apres]
        return ([(l, 1) for l in livrets] + [(livrets[-1], n) for n in (2, 3)])[:3]

    def _lecture(self, n: int) -> tuple:
        if n <= 3 and self.lit_l_ecriture and (reportees := self._reportees()):
            livret, rang = reportees[n - 1]
            return livret.propre(f'Lectio{rang}')[0], OCCURRENTE if livret is self.ecriture else 'du début d’un livre, reporté'
        return super()._lecture(n)

    @property
    def lit_l_ecriture(self) -> bool:
        """Les leçons du premier nocturne sont celles de l'Écriture occurrente (RB XXVI, 2 ; AV I, 4)."""
        if self.homelie_occurrente:
            return False
        meme_livret = self.c.nature != R.FETE and self.livret.nom == self.ecriture.nom
        return self.c.nature in (R.FERIE, R.DIMANCHE, R.SAMEDI) or meme_livret or super()._lecture(1)[1] == OCCURRENTE

    @property
    def homelie_occurrente(self) -> bool:
        return not self.ecriture.propre('Lectio1')[0] or self._homelie(self.ecriture)

    def _une_lecon(self, livret: O.Livret) -> Optional[dict]:
        """RB XXVI, 3 et 4 : la vie du saint en une seule leçon."""
        return next((lecon for s in ('Lectio94', 'Lectio93', 'Lectio4') if (lecon := livret.propre(s)[0])), None)

    def _lecons(self) -> list[Partie]:
        rangs = list(range(1, 10 if self.trois_nocturnes else 4))
        lecons = [self._lecture(n) for n in rangs]
        if not self.trois_nocturnes and self.c.nature == R.SAMEDI:
            lecons[2] = self.livret.chercher(f'Lectio M{self.jour.month:02d}')
        elif not self.trois_nocturnes and (self.c.nature == R.FETE or self.c.categorie == 'OS'):
            vie = self._une_lecon(self.livret)          # RB XXVI, 4 : une leçon propre, ou du commun
            lecons[2] = (vie, 'propre') if vie else self._lecture(4)
        elif self.trois_nocturnes and (neuvieme := self._neuvieme_lecon()):
            lecons[8] = neuvieme
        elif self.trois_nocturnes and self.livret.propre('Lectio8')[0] and not self.livret.propre('Lectio9')[0] \
                and (not lecons[8][0] or lecons[8][1].startswith('du commun')):
            lecons[8] = {'debut': 'Suite de la huitième leçon', 'titre': 'partagée en deux'}, 'propre'
        repons = [self._repons(n) for n in rangs]
        if self.livret.pascal and len(repons) == 9 and repons[6] in repons[:3]:
            repons[6] = self.livret.parties('Commune/C1p')['Responsory2']   # au temps pascal, au lieu du répété
        if self.te_deum:
            repons[-1] = 'Te Deum'
        return [Partie('lecons', tuple(self._ligne_de_lecon(*l) for l in lecons)),
                Partie('repons', tuple(Ligne(r) for r in repons))]

    def _neuvieme_lecon(self) -> Optional[tuple]:
        """
        RB XXVI, 3 ; IX, 9 et 10 ; AV IV, 5 : l'homélie du dimanche, de la férie ou de la vigile dont on fait mémoire ; sinon la
        vie du premier saint commémoré, sauf le dimanche et aux jours qui ont neuf répons.
        """
        if not self.te_deum:
            return None
        if homelie := super()._neuvieme_lecon():
            return homelie
        # NOT 5 et 6 : en 1re classe un double commémoré ne l'est qu'à laudes, en 2e classe un jour octave aussi
        if self.dominical or self.c.rite == R.PREMIERE or self.c.octave in OCTAVES_SANS_NEUVIEME_D_UN_SAINT:
            return None
        for c in self.commemores:
            if c.nature == R.FETE or c.categorie == 'OS' and self.c.rite > R.SECONDE:
                if lecon := self._une_lecon(self.Livret(self.fichier(c, self.jour), self.jour)):
                    return lecon, f'de la mémoire « {c.titre} »'
        return None

    # --- Mémoires et oraison ---

    def _du_psautier(self, code: str, genre: str, n: int) -> Optional[Partie]:
        # Premières vêpres d'un dimanche avancé au samedi : l'antienne est celle du vendredi
        return super()._du_psautier(code, genre, n) or super()._du_psautier(code, genre, 3)

    def memoire(self, titre: str, n: int, dites: Optional[set] = None) -> Ligne:
        """`dites` : antiennes et versets de l'heure ; un même texte ne s'y répète pas (RB IX, 8)."""
        ligne = super().memoire(titre, n)
        if dites is None:
            return ligne
        if self.c.nature in (R.DIMANCHE, R.FERIE):              # « Antiphona et Versus sumantur ex Proprio de Tempore »
            return ligne
        for genre, section in (('cantique', 'Ant'), ('verset', 'Versum')):
            ici = self._antienne_du_cantique(n) if genre == 'cantique' else self.antienne_ou_verset(genre, section, n)
            if ici and ici.texte in dites:
                autres = (self.livret.chercher(f'{section} {i}')[0] for i in (2, 1, 3))
                if autre := next((a for a in autres if a and a not in dites), None):
                    ligne = Ligne(ligne.texte.replace(ici.texte, autre, 1), note=ligne.note)
                    ici = Partie(genre, (Ligne(autre),))
            if ici:
                dites.add(ici.texte)
        return ligne

    def _oraison(self, n: int = 2) -> tuple:
        if self.c.octave and not any(self.livret.propre(s)[0] for s in ('Oratio', 'Oratio 2', 'Oratio 3')):
            # RB XXX, 2 : « Infra Octavas dicitur Oratio ut in die Festi »
            nom = self.livret.commun or ''
            if valeur := self.livret.parties(nom).get('Oratio'):
                return self._nommer(valeur), O.etiquette(nom, '', self.rubriques)
        if self.semaine == 'Epi1' and self.c.octave and (valeur := self.livret.propre('Oratio')[0]):
            return valeur, 'propre'
        return super()._oraison(n)

    def _christus(self, heure: str) -> Optional[Partie]:
        """Au Triduum, « Pater noster » puis le psaume « Miserére » avant l'oraison, à toutes les heures (RB XXX, 2)."""
        partie = super()._christus(heure)
        return partie and Partie('christus', (Ligne(partie.texte, note='puis Pater noster en silence, et le psaume 50, Miserére'),),
                                 partie.origine)

    # --- Prime ---

    def _verset_de_prime(self) -> tuple:
        """AV VIII, 1 : de l'office, sinon de la première mémoire qui en a un, sinon de l'octave commune, sinon du temps."""
        verset, origine = super()._verset_de_prime()
        if verset or self.du_temps and self.temps == 'Adv':
            return verset, origine
        for c in (*self.commemores, *self.octaves):
            if verset := O.Office._verset_de_prime(type(self)(c, self.jour))[0]:
                return verset, f'de la mémoire « {c.titre} »' if c in self.commemores else f'de l’{c.titre[0].lower()}{c.titre[1:]}'
        return None, ''

    @property
    def _capitule_du_psautier(self) -> str:
        return 'Dominica' if self.tout_du_propre else super()._capitule_du_psautier

    def _lecon_breve(self) -> Partie:
        """RB XV, 3 ; AV I, 5 et 7 : aux fêtes et dans les octaves, le capitule de none, si le propre ou le commun n'en a pas une."""
        if self.c.nature in (R.FETE, R.SAMEDI, R.OCTAVE) or self.c.ident in (*DIMANCHES_DES_OCTAVES, R.NOEL_VEILLE, R.VEILLE_DE_L_EPIPHANIE):
            for section in ('Lectio Prima', 'Capitulum Nona'):
                valeur, origine = self.livret.chercher(section)
                if valeur:
                    return self._en_partie('lecon_breve', valeur, origine)
        return O.Office._lecon_breve(self)


# --- La journée -------------------------------------------------------------------------------

def _soir(journee: R.Journee, lendemain: R.Journee, sans_premieres, Office: type[Office]) -> O.Soir:
    jour, demain, vepres = journee.jour, lendemain.jour, R.vepres(journee, lendemain)
    de_demain = vepres.de == 'tomorrow'
    office = Office(vepres.office, demain if de_demain else jour, veille=de_demain, sans_premieres=not de_demain and sans_premieres)
    du_jour = {c.celebration for c in journee.commemoraisons} | {journee.office}
    du_lendemain = {c.celebration for c in lendemain.commemoraisons} | {lendemain.office, lendemain.dimanche}
    memoires, dites = [], _dites(office, 1 if de_demain else 3)
    for c in vepres.commemoraisons:
        premieres = c.celebration in du_lendemain and c.celebration not in du_jour
        memoires.append(Office(c.celebration, demain if premieres else jour, veille=premieres).memoire(
            c.titre, 1 if premieres else 3, dites))
    return O.Soir(office, tuple(memoires), office.tout_du_propre or office.triduum, Office(journee.office, jour) if vepres.du_chapitre else None)


def _dites(office: Office, n: int) -> set:
    """L'antienne du cantique et le verset de l'office."""
    return {p.texte for p in (office._antienne_du_cantique(n), office.antienne_ou_verset('verset', 'Versum', n)) if p}


def _ajouter(parties: list[Partie], partie: Optional[Partie], *avant: str) -> None:
    """Glisse une partie devant la première des parties nommées, ou à la fin."""
    if partie:
        parties[:] = [p for p in parties if p.code != partie.code]
        rang = next((n for n, p in enumerate(parties) if p.code in avant), len(parties))
        parties.insert(rang, partie)


def _vepres_dans_la_messe() -> list[Partie]:
    """Samedi saint : après la communion, ni capitule, ni hymne, ni verset (missel, « pro Vesperis »)."""
    origine = 'dans la messe, après la communion'
    return [Partie('psaumes', (Ligne('Allelúja, allelúja, allelúja', '116'),), origine),
            Partie('cantique', (Ligne('Véspere autem sábbati'),), origine),
            Partie('oraison', (Ligne('Spíritum nobis, Dómine, tuæ caritátis infúnde'),), origine)]


def preparer(journee: R.Journee, lendemain: R.Journee, avant: tuple = (), apres: tuple = (), octaves: tuple = (),
             sans_premieres: bool = False, Office: type[Office] = Office) -> tuple[Office, O.Soir, dict[str, list[Partie]]]:
    """
    `avant`, `apres`, `octaves`, `sans_premieres` : voir Office ; c'est Ordo1954 qui les connaît.
    `Office` : la classe des rubriques demandées.
    """
    vepres = R.vepres(journee, lendemain)
    commemores = tuple(c.celebration for c in journee.commemoraisons)
    suite = 'ni secondes' if sans_premieres and vepres.de == 'tomorrow' else sans_premieres
    office = Office(journee.office, journee.jour, commemores=commemores, avant=avant, apres=apres, octaves=octaves, sans_premieres=suite)
    soir = _soir(journee, lendemain, suite, Office)
    dites = _dites(office, 2)
    laudes = [Office(c.celebration, journee.jour).memoire(c.titre, 2, dites) for c in journee.commemoraisons]
    du_jour = O.dire(office, laudes, soir)
    au_soir = tuple(c.celebration for c in vepres.commemoraisons)
    for heure in ('laudes', 'prime', 'tierce', 'sexte', 'none'):
        _ajouter(du_jour[heure], office.prieres(heure, commemores), 'oraison')
    for heure in ('vepres', 'complies'):
        _ajouter(du_jour[heure], soir.office.prieres(heure, au_soir), 'oraison')
    rogations = office.semaine == 'Pasc5' and office.feria in (1, 2, 3)
    if rogations:
        _ajouter(du_jour['laudes'], Partie('litanies', (Ligne('Litaníæ Sanctórum'),), "s'il n'y a pas de procession"))
    _ajouter(du_jour['laudes'], office.suffrage(commemores), 'litanies')
    _ajouter(du_jour['vepres'], soir.office.suffrage(au_soir))
    if office.triduum and office.feria < 6:
        # RB XXX, 2 : à toutes les heures l'oraison du jour, complies comprises
        du_jour['complies'] = [office.oraison('complies') if p.code == 'oraison' else p for p in du_jour['complies']]
    elif office.triduum:
        du_jour['vepres'] = _vepres_dans_la_messe()
        du_jour['complies'] = [Partie('cantique', (Ligne('Véspere autem sábbati'),), 'propre') if p.code == 'cantique' else p
                               for p in du_jour['complies']]
    elif not (office.des_defunts or any(p.code == 'litanies' for p in du_jour['laudes'])):
        # RB XXXVI, 2 et 3 : après laudes, si l'on s'arrête là ; ni avec les litanies ni avec l'office des défunts.
        # Le 2 février au matin, c'est encore celle de la veille
        jour = office.jour - timedelta(office.jour.month == 2)
        _ajouter(du_jour['laudes'], Partie('finale', (Ligne(office._antienne_finale(jour), note='si l’office s’arrête après laudes'),), ORDINAIRE))
    return office, soir, du_jour


def heures(journee: R.Journee, lendemain: R.Journee, **options) -> dict[str, list[Partie]]:
    return preparer(journee, lendemain, **options)[2]
