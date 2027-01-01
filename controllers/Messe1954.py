# -*- encoding:utf-8 -*-
"""
    Messe du jour, rubriques de 1954 : ce qui diffère de celle de 1955 (voir Messe1955 et Messe1960).

    MR : rubriques générales du missel, édition de 1957, titres I à XVI ; AVM : ses « Additiones et Variationes »,
    titres I à X. Rubriques1954 décide de l'office et des mémoires ; Ordo1954, de ce que la messe doit aux autres jours.
    L'ancienne Semaine sainte et l'ancienne vigile de la Pentecôte ne sont plus dans ce missel : elles viennent des
    fichiers de Divinum Officium nommés à chaque fonction.
"""
import re
from dataclasses import dataclass, replace
from datetime import date
from typing import Optional

from controllers import Messe1955 as M55
from controllers import Messe1960 as M
from controllers import Office1954
from controllers import Rubriques1954 as R
from controllers.Messe1960 import PREFACES, ROGATIONS, Ligne, Messe, Partie, feria, litanies_majeures, semaine

VEILLE_DE_L_IMMACULEE = '12-07/vigile'      # au missel seulement : ses oraisons sont dans la messe de saint Ambroise
SAINTE_MADELEINE = '07-22'
VEILLE_DE_L_ASCENSION, FETE_DIEU = 'Pasc5-3', 'Pent01-4'
OCTAVES_AVEC_CREDO = {'06-29', '11-01', 'Pasc2-3'}      # MR XI ; pour saint Joseph, voir credo
JOURS_OCTAVES_AVEC_CREDO = {'06-24', '08-10'}           # MR XI : « In die Octava S. Joannis Baptistae et S. Laurentii »
DU_TEMPS = {'Quad', 'Quad5', 'Pasch', 'Asc', 'Spiritu'}  # « Dicitur in Missis de Tempore »
LECTURES = ('Oratio', 'Secreta', 'Postcommunio')

TEMPS = {'Maria1': 'De la Sainte Vierge', 'Maria2': 'De la Sainte Vierge', 'Maria3': 'De la Sainte Vierge',
         'Spiritu': 'Du Saint-Esprit', 'Sanctorum': 'Pour demander les suffrages des saints',
         'Vivis': 'Pour les vivants et les morts', 'Ecclesiæ': 'Contre les persécuteurs de l’Église', 'Papa': 'Pour le pape'}
AU_CHOIX = 'au choix'
VIGILES_DU_SAINT_ESPRIT = {'08-14/vigile', '10-31/vigile', VEILLE_DE_L_IMMACULEE}       # AVM VI, 1, 8


@dataclass(frozen=True)
class Contexte:
    """Ce que la messe d'un jour doit à ce que l'office n'en dit pas ; c'est Ordo1954 qui le connaît."""
    octaves: tuple = ()                             # celles où tombe ce jour, commémorées ou non
    vigiles: tuple = ()                             # MR III, 4 et 5 ; AVM V, 1 : omises par l'office, non par la messe
    dimanche: Optional[R.Celebration] = None        # AVM I, 6 : le dimanche empêché dont la messe se reprend ce jour-là
    defunts: bool = False                           # AVM III, 2 et 3 : l'oraison « Fidélium » s'ajoute


class Formulaire(M55.Formulaire):
    rubriques = '1954'


class Missel(M55.Missel):
    """`contexte` : voir Contexte. `commemores` : célébrations dont la messe qu'on compose fait mémoire, dans l'ordre."""
    Formulaire, Office, DOCTEURS = Formulaire, Office1954.Office, M55.DOCTEURS
    SAUF = 'aux messes privées seulement'           # AVM V, 1

    def __init__(self, contexte: Contexte = Contexte(), commemores: tuple = ()) -> None:
        self.contexte, self.commemores = contexte, commemores

    @classmethod
    def fichier(cls, c: R.Celebration, jour: date) -> str:
        return cls.Office.fichier(c, jour)

    def _donnees(self, nom: str) -> dict:
        return Office1954.donnees(nom, self.Formulaire.rubriques)

    # --- Gloria et Credo ---

    def gloria(self, office: Office1954.Office) -> bool:
        """MR VIII, 3 ; AVM VII, 1 : comme le Te Deum. Vigile de la Pentecôte : voir le propre."""
        if office.c == self.contexte.dimanche:      # repris en semaine : seulement au temps pascal et pour les octaves privilégiées
            return office.semaine.startswith('Pasc') or office.c.ident.startswith('Epi1-0') or self._octave_privilegiee
        return super().gloria(office) or office.c.ident == R.VEILLE_DE_LA_PENTECOTE

    @property
    def _octave_privilegiee(self) -> bool:
        return any(o.ordre < R.COMMUNE for o in self.contexte.octaves)

    def credo(self, office: Office1954.Office, commun: Optional[str]) -> bool:
        """MR XI ; AVM VII, 3 : à la messe d'un double ou d'un semi-double, s'il convient à elle ou à l'une des mémoires."""
        c = office.c
        if office.des_defunts:
            return False
        if office.triduum:
            return office.feria == 4
        if c == self.contexte.dimanche:
            return self._octave_privilegiee
        festive = c.nature in (R.FETE, R.OCTAVE, R.DIMANCHE) and c.rite <= R.SEMIDOUBLE or c.ident == R.VEILLE_DE_L_EPIPHANIE
        if office.feria == 0 and c.nature != R.VIGILE:
            return True
        return festive and any(map(self._demande_le_credo, (c, *self.commemores, *self.contexte.octaves)))

    def _demande_le_credo(self, c: R.Celebration) -> bool:
        if c.ident == R.APRES_L_ASCENSION:
            return False                            # « sed omittitur Credo »
        if c.octave:
            if c.ordre == R.OCTAVE_SIMPLE:
                return c.jour_octave and c.octave in JOURS_OCTAVES_AVEC_CREDO
            return c.ordre < R.COMMUNE or c.de_la_vierge or c.octave in OCTAVES_AVEC_CREDO \
                or c.jour_octave and c.octave in JOURS_OCTAVES_AVEC_CREDO
        if c.nature == R.DIMANCHE or c.ident == R.VEILLE_DE_L_EPIPHANIE:
            return True
        return c.nature == R.FETE and (
            c.personne in (R.SEIGNEUR, R.VIERGE, R.ANGES, R.JOSEPH, R.APOTRES, R.EVANGELISTES)
            or c.ident in self.DOCTEURS or c.ident in (SAINTE_MADELEINE, '11-01'))

    # --- Préface ---

    def _propre(self, c: R.Celebration, office: Office1954.Office) -> Optional[str]:
        """
        La préface que cette messe a en propre : le 1 de la rubrique de chaque préface (MR, « Praefationes sine cantu »).
        Le dimanche et la férie ont celle du temps ; la fête garde la sienne dans son octave.
        """
        jour, temps = office.jour, self._preface_du_temps(office, False)
        if c == self.contexte.dimanche:
            return None                             # « infra Hebdomadam resumendis » : pas celle de la Trinité
        if c.nature == R.DIMANCHE:
            if c.dans_octave or c.ident == 'Pent03-0' and any(o.octave == 'Pent02-5' for o in self.contexte.octaves):
                return 'Nat' if c.ident == 'Pent02-0' else 'Cord'
            return temps if temps in DU_TEMPS else 'Nat' if jour.month == 12 and jour.day > 25 else 'Trinitate'
        if c.nature == R.FERIE:                     # la messe du dimanche, reprise en semaine, n'en garde pas la préface
            return temps if temps in DU_TEMPS else None
        if c.nature == R.VIGILE or c.ident == VEILLE_DE_L_IMMACULEE:
            return {R.VEILLE_DE_L_EPIPHANIE: 'Nat', VEILLE_DE_L_ASCENSION: 'Pasch', R.VEILLE_DE_LA_PENTECOTE: 'Spiritu'}.get(c.ident)
        if c.nature == R.SAMEDI:
            return 'Maria'
        if c.octave == '12-27':
            return 'Apostolis'                      # MR, 3 janvier
        if c.octave and c.ident != R.APRES_L_ASCENSION and c.ordre > 1:
            fete = self._donnees('sanctoral').get(c.octave) or [self._donnees('temporal')[c.octave]]
            return self._preface_inscrite(self.Formulaire(fete[0]['source'], jour))
        return self._preface_inscrite(self.Formulaire(self.nom(c, jour), jour))

    @staticmethod
    def _preface_inscrite(formulaire: Formulaire) -> Optional[str]:
        commun = formulaire.commun if (formulaire.commun or '').startswith('Commune/') else None
        for regles in (formulaire.regles, formulaire.parties(commun).get('Rule', '')):
            if (m := re.search(r'Prefatio=(\w+)', regles)) and m[1] not in M55.SANS_PREFACE_PROPRE | {'Communis'}:
                return M._AUTRES_NOMS.get(m[1], m[1])
        return None

    def preface(self, office: Office1954.Office, formulaire: Formulaire) -> str:
        """
        AVM VIII et notes de chaque préface : celle de la messe, sinon de la première mémoire qui en a une, sinon de l'octave
        commune, sinon du temps, sinon la commune.
        """
        c, jour = office.c, office.jour
        if office.des_defunts:
            return 'Defunctorum'
        nativite = jour.month == 12 and jour.day >= 25 or (jour.month, jour.day) == (1, 1)
        if nativite:
            propre = self._propre(c, office)
            return propre if propre in M._MYSTERES and c.nature == R.FETE else 'Nat'        # AVM VIII, 2
        temps = self._preface_du_temps(office, False)
        avent = office.semaine.startswith('Adv') and c.nature in (R.FERIE, R.VIGILE, R.DIMANCHE)
        du_seigneur = c.nature == R.FETE and c.du_seigneur
        for x in (c, *self.commemores, *(o for o in self.contexte.octaves if o.ordre <= R.COMMUNE)):
            propre = self._propre(x, office)
            if not propre or avent and propre == 'Maria' or x != c and du_seigneur and propre in ('Maria', 'Joseph', 'Apostolis'):
                continue
            return propre
        if du_seigneur and temps in ('Quad', 'Quad5') and jour.month != 1:
            return 'Communis'                       # AVM VIII, 2 : jamais celle du carême aux fêtes du Seigneur
        if temps == 'Maria' or temps == 'Trinitate' and c.nature != R.DIMANCHE and office.feria:
            temps = None
        return temps or 'Communis'

    def canon(self, office: Office1954.Office) -> str:
        """MR, 6 janvier et Ascension : « propria per totam Octavam », même à la messe d'une fête."""
        if office.triduum and office.feria == 4:
            return 'Communicántes, Hanc ígitur et Qui prídie du Jeudi saint'        # Tempora/Quad6-4
        if office.jour.month == 1 and 6 <= office.jour.day <= 13:
            return 'Communicántes de l’Épiphanie'
        if office.semaine == 'Pasc5' and office.feria >= 4 or office.semaine == 'Pasc6' and office.feria <= 4:
            return 'Communicántes de l’Ascension'
        return super().canon(office)

    # --- Mémoires ---

    def _memoire_inscrite(self, journee: R.Journee, c: R.Commemoraison) -> Ligne:
        if c.celebration.ident == VEILLE_DE_L_IMMACULEE:
            parties = self.Formulaire('Sancti/12-07', journee.jour).parties('Sancti/12-07')
            return Ligne(' — '.join(f"{a} {parties[f'Commemoratio {s}']}" for a, s in zip(('Coll.', 'Secr.', 'Postc.'), LECTURES)),
                         note=c.titre)
        ligne = super()._memoire_inscrite(journee, c)
        privee = c.celebration == self.contexte.dimanche or self._privee(journee.office, c.celebration)
        return replace(ligne, origine=self.SAUF if privee else '')

    @staticmethod
    def _privee(office: R.Celebration, c: R.Celebration) -> bool:
        """AVM V, 1 : mémoires qui ne se font ni aux messes chantées ni aux conventuelles. I, 6 : celle-ci est du dimanche."""
        chez, la = office.categorie, c.categorie
        return chez == 'I' and la in ('OC', 'MAJ', 'MIN', 'SEM') and not c.du_seigneur or chez == 'II' and la in ('OS', 'SIM')

    def commemorees(self, journee: R.Journee) -> list[R.Commemoraison]:
        """AVM V, 1 : celles de laudes, le dimanche à reprendre et les vigiles que l'office a omises ; aucune aux Rameaux ni à la vigile de la Pentecôte."""
        if journee.office.ident in ('Quad6-0', R.VEILLE_DE_LA_PENTECOTE):
            return []
        aussi = [c for c in (self.contexte.dimanche, *self.contexte.vigiles) if c]
        toutes = [*journee.commemoraisons, *(R.Memoire(c, False, False) for c in aussi)]
        return sorted(toutes, key=lambda m: R.ORDRE_DES_MEMOIRES.get(m.celebration.categorie, 99)) if aussi else toutes

    def _rogations(self, journee: R.Journee) -> Optional[Ligne]:
        """AVM I, 3 et V, 1 ; MR, Litanies : à toutes les messes de ces jours, même en 1re classe."""
        jour = journee.jour
        if jour != litanies_majeures(jour.year, avant_1960=True) and not (semaine(jour) == 'Pasc5' and feria(jour) in (2, 3)):
            return None                             # le lundi, l'office même en fait mémoire
        return self._memoire(ROGATIONS, jour, 'Rogations', reserve='si la messe des Rogations n’est pas chantée')

    # --- Oraisons du temps (AVM VI) ---

    def oraisons_du_temps(self, office: Office1954.Office, commemores: tuple, memoires: int) -> list[str]:
        """
        Clés des oraisons qui s'ajoutent à une messe semi-double ou simple : deux, moins une par mémoire ; une seule de la
        Passion au samedi in albis et dans l'octave de la Pentecôte.
        """
        c, s, fixe = office.c, office.semaine, f'{office.jour:%m-%d}'
        semidouble = c.nature in (R.FERIE, R.SAMEDI) or c.nature == R.DIMANCHE and c.ident not in ('Pasc0-0', 'Pasc1-0', 'Pasc7-0') \
            or c.nature in (R.FETE, R.OCTAVE, R.VIGILE) and c.rite >= R.SEMIDOUBLE
        if not semidouble or office.triduum or office.des_defunts or c.ident in ('Quad6-0', R.VEILLE_DE_LA_PENTECOTE, R.NOEL_VEILLE):
            return []
        if any(x.nature in (R.FETE, R.OCTAVE) and x.rite <= R.DOUBLE for x in commemores) \
                or c.nature == R.DIMANCHE and any(x.octave for x in commemores):
            return []
        if s in ('Quad5', 'Quad6', 'Pasc0', 'Pasc7'):
            return [] if memoires else ['Ecclesiæ']
        octave_ou_vigile = any(x.octave or x.nature == R.VIGILE for x in (c, *commemores))
        careme = s.startswith('Quad') and not s.startswith('Quadp') or s == 'Quadp3' and office.feria >= 3
        if any(x.de_la_vierge or x.octave == '11-01' or x.ident in VIGILES_DU_SAINT_ESPRIT for x in (c, *commemores)):
            cles = ['Spiritu', 'Ecclesiæ']
        elif s.startswith('Adv'):
            cles = ['Maria1', 'Ecclesiæ']
        elif fixe >= '12-25' or fixe <= '02-02':
            cles = ['Maria2', 'Ecclesiæ']
        elif s.startswith('Pasc') or octave_ou_vigile:
            cles = ['Maria3', 'Ecclesiæ']
        else:
            cles = ['Sanctorum', 'Vivis' if careme else AU_CHOIX]
        return cles[:max(0, 2 - memoires)]

    def _oraison_du_temps(self, cle: str) -> Ligne:
        if cle == AU_CHOIX:
            return Ligne('Au choix du célébrant', note='Troisième oraison, au choix')
        parties = self._donnees('messes')['Ordo/Suffragium']['parties']
        texte = ' — '.join(f'{a} {parties[f"{s} {cle}"]}' for a, s in zip(('Coll.', 'Secr.', 'Postc.'), LECTURES))
        reserve = f"ou celle pour le pape, {parties['Oratio Papa']}" if cle == 'Ecclesiæ' else ''
        return Ligne(texte, note=TEMPS[cle], origine=reserve)

    # --- Dernier évangile (AVM IX) ---

    def dernier_evangile(self, office: Office1954.Office, commemores: tuple, lu: str) -> str:
        """Celui de la première mémoire qui en a un à lire, s'il n'est pas déjà celui de la messe ; sinon celui de saint Jean."""
        jour, s = office.jour, office.semaine
        commemores = tuple(c for c in commemores if c != self.contexte.dimanche)
        a_lire = [c for c in commemores if self._se_lit_a_la_fin(c, office)] or [c for c in commemores if self._strictement_propre(c, jour)]
        for c in a_lire[:1]:
            ref = 'Matt 1:1-16' if c.ident == VEILLE_DE_L_IMMACULEE else \
                self.Formulaire(self._nom_du_dimanche(c) or self.nom(c, jour), jour).chercher('Evangelium')[0]
            debut = re.sub(r'[-;].*|\W', '', re.sub('^Joannes', 'Joann', ref or ''))
            if ref and debut != re.sub(r'[-;].*|\W', '', re.sub('^Joannes', 'Joann', lu)):
                return f"Dernier évangile : {ref} ({c.titre[0].lower() if c.nature != R.FETE else c.titre[0]}{c.titre[1:]})"
        if office.c.ident == 'Quad6-0':
            return 'Dernier évangile, là où les rameaux ne sont pas bénits : Matt 21:1-9'        # MR XIII, 2
        return ''

    @staticmethod
    def _nom_du_dimanche(c: R.Celebration) -> str:
        return {'Pent01-0/dimanche': 'Tempora/Pent01-0a', 'Epi1-0/dimanche': 'Tempora/Epi1-0a'}.get(c.ident, '')

    @staticmethod
    def _se_lit_a_la_fin(c: R.Celebration, office: Office1954.Office) -> bool:
        if c.nature == R.DIMANCHE:                  # AVM IX, 2
            return office.c.ident != R.NOEL_VEILLE and not '01-02' <= f'{office.jour:%m-%d}' <= '01-04'
        if c.nature == R.FERIE:                     # ni les simples féries de l'Avent
            return c.majeure and not (c.ident.startswith('Adv') and not re.fullmatch('Adv3-[356]', c.ident)) or c.privilegiee
        return c.nature == R.VIGILE or c.octave and (c.ordre == 1 or c.jour_octave and c.octave == R.EPIPHANIE)

    def _strictement_propre(self, c: R.Celebration, jour: date) -> bool:
        """AVM IX, 3 : l'évangile raconte le mystère ou parle du saint ; ni commun, ni repris de la fête dans son octave."""
        if c.nature != R.FETE or c.personne == R.SAINTS and c.ident != SAINTE_MADELEINE:
            return False
        ref = self.Formulaire(None, jour).parties(self.nom(c, jour)).get('Evangelium')
        messes = self._donnees('messes')
        return bool(ref) and all(v['parties'].get('Evangelium') != ref for k, v in messes.items() if k.startswith('Commune/'))

    # --- Une messe ---

    def _messe(self, journee: R.Journee, celebration: R.Celebration, commemoraisons: list, nom: str = 'Messe', forme: str = '',
               ident: str = 'messe') -> Messe:
        """La messe de `celebration`, avec ces mémoires ; `journee` reste celle de l'office."""
        jour, commemores = journee.jour, tuple(m.celebration for m in commemoraisons)
        missel = type(self)(self.contexte, commemores)
        office = self.Office(celebration, jour, commemores=commemores, octaves=self.contexte.octaves)
        fichier = self._nom_du_dimanche(celebration) or self.nom(celebration, jour)
        formulaire = self.Formulaire(fichier, jour, office.livret.commun if office.sans_propre else None)
        memoires = [missel._memoire_inscrite(replace(journee, office=celebration), m) for m in commemoraisons]
        rogations = self._rogations(journee) if fichier != ROGATIONS and celebration.ident != 'Quad6-0' else None
        if rogations:                               # au rang de la férie majeure et de la vigile (MR VII, 5)
            rang = next((n for n, c in enumerate(commemores) if c.categorie in ('OS', 'SAB', 'SIM')), len(memoires))
            memoires.insert(rang, rogations)
        parties = list(missel.composer(office, formulaire, memoires))
        du_temps = [self._oraison_du_temps(cle) for cle in missel.oraisons_du_temps(office, commemores, len(memoires))]
        if self.contexte.defunts and celebration.nature == R.FERIE:
            textes = self.Formulaire('Commune/C9', jour)
            du_temps.insert(max(0, len(du_temps) - 1), Ligne(
                ' — '.join(f'{a} {textes.chercher(s)[0]}' for a, s in zip(('Coll.', 'Secr.', 'Postc.'), LECTURES)),
                note='Pour les défunts', origine='avant-dernière, aux messes privées'))
        rang = next(n for n, p in enumerate(parties) if p.code == 'epitre')
        if du_temps:
            parties.insert(rang, Partie('oraisons', tuple(du_temps)))
        lu = next(p.lignes[0].note for p in parties if p.code == 'evangile')
        notes = [n for n in (self._sequence(celebration), missel.dernier_evangile(office, commemores, lu),
                             self._autres_oraisons(office)) if n]
        if notes:
            deja = next((p for p in parties if p.code == 'notes'), Partie('notes', ()))
            parties = [p for p in parties if p != deja] + [Partie('notes', deja.lignes + _notes(*notes))]
        return Messe(ident, nom, tuple(parties), forme)

    @staticmethod
    def a_une_sequence(office: Office1954.Office, formulaire: Formulaire) -> bool:
        """AVM VII, 2 : aux messes de la fête et de son octave ; le dimanche dans l'octave a la sienne, sans séquence."""
        return bool(formulaire.parties(formulaire.nom).get('Sequentia')) or office.c.octave == FETE_DIEU or office.des_defunts

    @staticmethod
    def _sequence(c: R.Celebration) -> str:
        """AVM VII, 2"""
        return 'La séquence peut s’omettre aux messes lues' if c.octave == FETE_DIEU and not c.jour_octave else ''

    @staticmethod
    def _autres_oraisons(office: Office1954.Office) -> str:
        """AVM VI, 6"""
        c = office.c
        simple = c.nature in (R.FERIE, R.SAMEDI) and not c.privilegiee or c.nature in (R.FETE, R.OCTAVE, R.VIGILE) and c.rite == R.SIMPLE
        return 'Aux messes lues, on peut ajouter d’autres oraisons au choix, jusqu’à sept en tout et en nombre impair' \
            if simple and not office.triduum else ''

    # --- Les messes d'un jour ---

    def messes(self, journee: R.Journee) -> list[Messe]:
        jour, c = journee.jour, journee.office
        office = self.Office(c, jour)
        if office.triduum and office.feria in (5, 6):
            return [vendredi_saint() if office.feria == 5 else samedi_saint()]
        if c.ident in (R.NOEL, R.DEFUNTS):
            return self._sans_renvois(M.Missel.messes(self, journee))
        commemoraisons = self.commemorees(journee)
        principale = c
        if c.nature == R.FERIE and self.contexte.vigiles and c.ident.startswith('Adv') and not re.fullmatch('Adv3-[356]', c.ident):
            principale = self.contexte.vigiles[0]   # AVM V, 1 : « dicitur Missa, cum Commemoratione Feriae »
            commemoraisons = self._autour(journee, principale)
        messe = self._messe(journee, principale, commemoraisons)
        if autour := self._ceremonies(journee, office):
            avant, apres = autour
            messe = replace(messe, parties=(*avant, *messe.parties, *apres))
        resultat = [messe]
        rogations = jour == litanies_majeures(jour.year, avant_1960=True) or office.semaine == 'Pasc5' and office.feria in (1, 2, 3)
        if rogations and self.nom(c, jour) != ROGATIONS:
            resultat.append(Messe('messe-rogations', 'Messe des Rogations', self.composer(
                office, self.Formulaire(ROGATIONS, jour), rogations=True), 'À la procession, en violet, sans mémoire de l’office'))
        return self._sans_renvois(resultat + self.au_choix(journee))

    @staticmethod
    def _sans_renvois(messes: list[Messe]) -> list[Messe]:
        """Les numéros du code de 1960 n'ont pas cours ici."""
        return [replace(m, forme=M55._sans_renvoi(m.forme), parties=tuple(
            replace(p, lignes=tuple(replace(l, note=M55._sans_renvoi(l.note)) for l in p.lignes)) for p in m.parties)) for m in messes]

    @staticmethod
    def _ceremonies(journee: R.Journee, office: Office1954.Office) -> Optional[tuple]:
        """Ce qui précède la messe et ce qui la suit."""
        s, f = office.semaine, office.feria
        if (s, f) == ('Quad6', 0):
            return (Partie('avant', _notes('Bénédiction des rameaux et procession')), Partie('rameaux', benediction_des_rameaux())), ()
        if (s, f) == ('Quad6', 4):
            return (), apres_la_messe_du_jeudi_saint()
        if journee.office.ident == R.VEILLE_DE_LA_PENTECOTE:
            avant = 'Six prophéties, bénédiction de l’eau baptismale et litanies', 'Ornements violets jusqu’à la messe'
            return (Partie('avant', _notes(*avant)), Partie('propheties', veille_de_la_pentecote())), ()
        avant = M._avant(journee, s, f)
        return ((Partie('avant', _notes(avant)),), ()) if avant else None

    # --- Messes qui peuvent se dire à la place de celle du jour ---

    def _autour(self, journee: R.Journee, celebration: R.Celebration, *aussi: R.Celebration) -> list[R.Commemoraison]:
        """Mémoires d'une autre messe que celle de l'office : d'abord l'office, puis les siennes, sauf celle dont on dit la messe."""
        exclues = {celebration, *aussi}
        autres = [m for m in self.commemorees(journee) if m.celebration not in exclues]
        return [R.Memoire(journee.office, False, False), *autres]

    def au_choix(self, journee: R.Journee) -> list[Messe]:
        c, vues = journee.office, []
        if c.categorie in ('I', 'II', 'DEFUNTS', 'FP', 'D1', 'D2', 'DM', 'I2', 'O2'):
            candidates = []                         # AVM I, 1 ; IV, 4 et 5
        else:
            candidates = [m.celebration for m in self.commemorees(journee)]
        feries = [x for x in (c, *candidates) if x.nature == R.FERIE and (x.majeure or x.privilegiee)
                  and not (x.ident.startswith('Adv') and not re.fullmatch('Adv3-[356]', x.ident))]
        vigiles = [x for x in (c, *candidates) if x.nature == R.VIGILE]
        for x in candidates:
            if x in feries or x.nature == R.VIGILE and x.ident != VEILLE_DE_L_IMMACULEE:
                au_choeur = c.nature in (R.FETE, R.OCTAVE)
                forme = 'Aux messes privées' + (' ; au chœur, messe conventuelle après none, sans mémoire de l’office' if au_choeur else '')
                vues.append((x, forme))
            elif x.nature == R.FETE and (x.rite <= R.SEMIDOUBLE or c.rite > R.DOUBLE and not (feries or vigiles or self.contexte.dimanche)):
                vues.append((x, 'Comme à une fête, à la place de celle du jour'))
        messes = [self._messe(journee, x, self._autour(journee, x), f'Au choix : {x.titre}', forme, f'messe-{x.ident}')
                  for x, forme in vues if x != c]
        if dimanche := self.contexte.dimanche:
            messes.insert(0, self._messe(
                journee, dimanche, self._autour(journee, dimanche), f'Au choix : {dimanche.titre}',
                'Messe du dimanche empêché, reprise ce jour ; c’est la messe conventuelle', f'messe-{dimanche.ident}'))
        return messes

    def _fin_particuliere(self, nom: str) -> list[Partie]:
        if nom == 'Sancti/12-25m3':                 # MR XIII, 2
            return [Partie('notes', (Ligne(note='Dernier évangile : celui de l’Épiphanie, Matt 2:1-12'),))]
        return []


# --- L'ancienne Semaine sainte et la vigile de la Pentecôte ------------------------------------

def _notes(*textes: str) -> tuple[Ligne, ...]:
    return tuple(Ligne(note=t) for t in textes)


def benediction_des_rameaux() -> tuple[Ligne, ...]:
    """Tempora/Quad6-0, [Prelude]"""
    return (Ligne('Hosánna fílio David', note='Bénédiction des rameaux ; antienne'),
            Ligne('Deus, quem dilígere et amáre justítia est', note='Oraison'),
            Ligne(note='Leçon : Exod 15:27; 16:1-7'),
            Ligne('Collegérunt pontífices et pharisǽi concílium', note='Répons, ou « In monte Olivéti »'),
            Ligne(note='Évangile : Matt 21:1-9'),
            Ligne('Púeri Hebræórum', note='Distribution des rameaux ; antiennes'),
            Ligne('Glória, laus et honor', note='Procession ; au retour, devant la porte fermée'),
            Ligne(note='Pendant la Passion, on tient les rameaux à la main'))


def apres_la_messe_du_jeudi_saint() -> tuple[Partie, ...]:
    """Tempora/Quad6-4, [Post Missam]"""
    return (Partie('deroulement', (
        Ligne('Pange língua', note='Procession au reposoir ; hymne'), *_notes('Vêpres, sans chant'),
        Ligne('Divisérunt sibi vestiménta mea', note='Dépouillement des autels ; antienne et psaume 21'),
        Ligne('Mandátum novum do vobis', note='Lavement des pieds, à l’heure convenable ; antienne'))),)


def vendredi_saint() -> Messe:
    """Tempora/Quad6-5"""
    return Messe('messe', 'Messe des Présanctifiés', (
        Partie('lecons', (Ligne('Dómine, audívi audítum tuum', 'Osee 6:1-6'),
                          Ligne('Eripe me, Dómine, ab hómine', 'Exod 12:1-11')), 'propre'),
        Partie('oraison', (Ligne('Deus, a quo et Judas reátus sui pœnam', note='après le premier trait'),), 'propre'),
        Partie('passion', (Ligne(note='Joann 18:1-40; 19:1-42'),), 'propre'),
        Partie('deroulement', (
            Ligne(note='Oraisons solennelles : pour l’Église, le pape, le clergé et le peuple, l’empereur, les catéchumènes, '
                       'contre les erreurs, pour les hérétiques et les schismatiques, les Juifs, les païens'),
            Ligne('Ecce lignum Crucis', note='Adoration de la Croix ; puis les impropères et « Crux fidélis »'),
            Ligne('Vexílla Regis', note='Procession au reposoir ; hymne au retour'),
            Ligne('Dirigátur, Dómine, orátio mea', note='Encensement, puis « Oráte, fratres » sans réponse'),
            *_notes('Pater noster et « Líbera nos », à voix haute', 'Communion du célébrant seul'))),
        Partie('notes', _notes('Ni postcommunion ni bénédiction', 'Puis vêpres sans chant, et dépouillement de l’autel')),
    ), 'Après none, en noir ; pas de consécration')


# Prophéties : référence, premiers mots du trait s'il y en a un, oraison
_PROPHETIES = (
    ('Gen 1:1-31; 2:1-2', '', 'Deus, qui mirabíliter creásti hóminem et mirabílius redemísti'),
    ('Gen 5; 6; 7; 8', '', 'Deus, incommutábilis virtus et lumen ætérnum'),
    ('Gen 22:1-19', '', 'Deus, fidélium Pater summe, qui in toto orbe terrárum'),
    ('Exod 14:24-31; 15:1', 'Cantémus Dómino', 'Deus, cujus antíqua mirácula étiam nostris sǽculis coruscáre sentímus'),
    ('Isa 54:17; 55:1-11', '', 'Omnípotens sempitérne Deus, multíplica in honórem nóminis tui'),
    ('Baruch 3:9-38', '', 'Deus, qui Ecclésiam tuam semper géntium vocatióne multíplicas'),
    ('Ezech 37:1-14', '', 'Deus, qui nos ad celebrándum paschále sacraméntum utriúsque Testaménti páginis ínstruis'),
    ('Isa 4:1-6', 'Vínea facta est dilécto', 'Deus, qui in ómnibus Ecclésiæ tuæ fíliis, sanctórum Prophetárum voce manifestásti'),
    ('Exod 12:1-11', '', 'Omnípotens sempitérne Deus, qui in ómnium óperum tuórum dispensatióne mirábilis es'),
    ('Jonæ 3:1-10', '', 'Deus, qui diversitátem géntium in confessióne tui nóminis adunásti'),
    ('Deut 31:22-30', 'Atténde, cælum, et loquar', 'Deus, celsitúdo humílium et fortitúdo rectórum'),
    ('Dan 3:1-24', '', 'Omnípotens sempitérne Deus, spes única mundi'),
)
# Vigile de la Pentecôte : six des mêmes prophéties, avec d'autres oraisons
_DE_LA_PENTECOTE = (
    (2, 'Deus, qui in Abrahæ fámuli tui ópere'), (3, 'Deus, qui primis tempóribus impléta mirácula'),
    (10, 'Deus, glorificátio fidélium et vita justórum'), (7, 'Omnípotens sempitérne Deus, qui, per únicum Fílium tuum'),
    (5, 'Deus, qui nobis per Prophetárum ora præcepísti'), (6, 'Dómine, Deus virtútum, qui collápsa réparas'),
)


def _prophetie(n: int, ref: str, trait: str, oraison: str) -> Ligne:
    return Ligne((f'Trait {trait} — ' if trait else '') + f'Or. {oraison}', ref, note=f'{n}{"re" if n == 1 else "e"} prophétie')


def samedi_saint() -> Messe:
    """Tempora/Quad6-6"""
    def seule(code: str, texte: str = '', note: str = '') -> Partie:
        return Partie(code, (Ligne(texte, note=note),), 'propre' if texte or ':' in note else '')
    return Messe('messe', 'Messe du Samedi saint', (
        Partie('avant', _notes(
            'Bénédiction du feu et du cierge pascal, Exsúltet, douze prophéties, bénédiction de l’eau et litanies',
            'Ornements violets jusqu’à la messe')),
        Partie('lecons', tuple(_prophetie(n, *p) for n, p in enumerate(_PROPHETIES, 1)), 'propre'),
        Partie('deroulement', (Ligne('Sicut cervus desíderat', note='Bénédiction de l’eau baptismale, là où il y a des fonts ; trait'),
                               *_notes('Litanies des saints, puis Kýrie'))),
        seule('gloria', 'Glória in excélsis'),
        seule('oraison', 'Deus, qui hanc sacratíssimam noctem glória Domínicæ Resurrectiónis illústras'),
        seule('epitre', note='Col 3:1-4'),
        Partie('chants', (Ligne('Confitémini Dómino, quóniam bonus', 'Allelúja'), Ligne('Laudáte Dóminum, omnes gentes', 'Trait')), 'propre'),
        seule('evangile', note='Matt 28:1-7'),
        seule('credo', note='Ne se dit pas'),
        seule('secrete', 'Súscipe, quǽsumus, Dómine, preces pópuli tui, cum oblatiónibus hostiárum'),
        seule('preface', note=PREFACES['Pasch']),
        seule('canon', note='Communicántes et Hanc ígitur de Pâques'),
        Partie('vepres', (Ligne('Allelúja, allelúja, allelúja', note='psaume 116'),
                          Ligne('Véspere autem sábbati', note='Magníficat')), 'propre'),
        seule('postcommunion', 'Spíritum nobis, Dómine, tuæ caritátis infúnde'),
        Partie('notes', _notes('Ni introït, ni antiennes d’offertoire et de communion, ni Agnus Dei',
                               'Les vêpres se disent dans la messe, après la communion', 'Ite, missa est, avec deux Allelúja')),
    ), 'Après none')


def veille_de_la_pentecote() -> tuple[Ligne, ...]:
    """Tempora/Pasc6-6, [Prelude]"""
    propheties = [_prophetie(n, *_PROPHETIES[rang][:2], oraison) for n, (rang, oraison) in enumerate(_DE_LA_PENTECOTE, 1)]
    return (*propheties, Ligne(note='Bénédiction de l’eau baptismale, là où il y a des fonts ; puis litanies des saints'))


def messes(journee: R.Journee, contexte: Contexte = Contexte(), Missel: type[Missel] = Missel) -> list[Messe]:
    return Missel(contexte).messes(journee)
