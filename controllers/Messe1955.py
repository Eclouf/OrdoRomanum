# -*- encoding:utf-8 -*-
"""
    Messe du jour, rubriques de 1955 : ce qui diffère de celle de 1960 (voir Messe1960).

    CN : décret Cum nostra hac aetate, titre V et titre III, 5 b. MR : rubriques du missel, édition de 1957
    (AV : ses Additiones et Variationes), pour tout ce que le décret ne nomme pas. Autres sigles : voir Rubriques1955.
"""
import re
from dataclasses import replace
from datetime import date
from typing import Optional

from controllers import Messe1960 as M
from controllers import Office1955
from controllers import Rubriques1955 as R
from controllers.Messe1960 import ROGATIONS, Ligne, Messe, Partie, litanies_majeures

# CN V, 7 : « in festis natalitiis Apostolorum et Evangelistarum » ; ni les Chaires, ni la Conversion de saint Paul
NATALICES = {'02-24', '04-25', '05-11', '06-11', '06-29', '07-25', '08-24', '09-21', '10-18', '10-28', '11-30', '12-21', '12-27'}
# « Et Doctorum universae Ecclesiae » : ceux que nomme MR XI
DOCTEURS = {'01-14', '01-27', '01-29', '02-09', '02-23', '03-07', '03-12', '03-18', '03-27', '04-04', '04-11', '04-21', '04-27',
            '05-02', '05-09', '05-13', '05-27', '06-13', '06-14', '06-18', '07-14', '08-02', '08-20', '08-28', '09-30', '11-15',
            '11-24', '12-04', '12-07'}
# MR : cette préface n'est que des messes de la Dédicace et de saint Jean-Baptiste de quelques lieux ; ailleurs, la commune
SANS_PREFACE_PROPRE = {'Baptista', 'Dedicatio', 'Sanctis'}
# CN II, 18 et 19 : octaves supprimées ; sans leur mémoire, leur préface cède à celle de la Trinité ou à la commune (MR)
OCTAVES_SUPPRIMEES = re.compile(r'Tempora/Pent(?:01-[56]|02-[0-46]|03-[0-5])')


class Formulaire(M.Formulaire):
    rubriques = '1955'

    def __init__(self, nom: Optional[str], jour: date, commun: Optional[str] = None) -> None:
        super().__init__(nom, jour, commun)
        if re.fullmatch(r'Sancti/01-(0[7-9]|1[012])', self.nom):
            self.commun = 'Sancti/01-06'        # CN II, 15 : la messe de l'Épiphanie tous ces jours


class Missel(M.Missel):
    """Ce que les rubriques de 1955 décident pour la messe d'un jour."""
    Formulaire, Office, fichier = Formulaire, Office1955.Office, staticmethod(Office1955.fichier)
    SAUF = 'sauf aux messes chantées'           # CN III, 4 a
    mutuelles = 'Sancti/02-22'                  # MR, 18 janvier et 22 février : les mêmes

    def nom(self, c: R.Celebration, jour: date) -> str:
        """MR, Litanies : lundi et mardi des Rogations, la messe de la férie est celle des Rogations."""
        rogations = c.nature == R.FERIE and M.semaine(jour) == 'Pasc5' and M.feria(jour) in (1, 2)
        return ROGATIONS if rogations else self.fichier(c, jour)

    def credo(self, office: Office1955.Office, commun: Optional[str]) -> bool:
        """CN V, 7 : « dumtaxat » ; et dans les octaves de Noël, de Pâques et de la Pentecôte (MR XI ; CN II, 12 et 13)."""
        c = office.c
        if office.des_defunts or office.triduum:
            return False
        if office.feria == 0 or c.nature == R.OCTAVE or office.semaine in ('Pasc0', 'Pasc7') or '12-26' <= f'{office.jour:%m-%d}':
            return True
        return c.nature == R.FETE and (c.rite == R.PREMIERE or c.du_seigneur or c.de_la_vierge or c.ident in NATALICES
                                       or c.ident in DOCTEURS)

    @staticmethod
    def credo_aux_rogations(office: Office1955.Office) -> bool:
        return False                            # MR, Litanies : « absque Credo, etiam in Dominica »

    @staticmethod
    def _preface_inscrite(formulaire: Formulaire) -> Optional[str]:
        if OCTAVES_SUPPRIMEES.match(formulaire.nom):
            return None
        # D'une messe à l'autre la préface ne suit pas : saint Étienne, le 3 août, n'a pas celle de Noël
        commun = formulaire.commun if (formulaire.commun or '').startswith('Commune/') else None
        for regles in (formulaire.regles, formulaire.parties(commun).get('Rule', '')):
            if (m := re.search(r'Prefatio=(\w+)', regles)) and m[1] not in SANS_PREFACE_PROPRE | {'Communis'}:
                return m[1]
        return None

    def preface(self, office: Office1955.Office, formulaire: Formulaire) -> str:
        """CN V, 8 : propre à la messe, sinon du temps, sinon commune. Celle d'une mémoire ne se dit plus (CN III, 5 b)."""
        if office.des_defunts:
            return 'Defunctorum'
        jour, propre = office.jour, self._preface_inscrite(formulaire)
        octave = jour.month == 12 and jour.day >= 25 or (jour.month, jour.day) == (1, 1)
        if propre == 'Trinitate' and office.c.nature == R.FERIE:
            propre = None                       # MR : pas en semaine, à la messe reprise du dimanche
        if propre and not (octave and propre not in M._MYSTERES):
            return propre                       # MR, AV VIII, 2 : dans l'octave de Noël, sa préface à toutes les messes
        if office.c.du_seigneur and office.semaine.startswith('Quad') and jour.month != 1:
            return 'Communis'                   # MR, AV VIII, 2 : pas celle du carême aux fêtes du Seigneur
        return self._preface_du_temps(office, octave) or 'Communis'

    @staticmethod
    def _inseparable(c: R.Celebration) -> bool:
        return c.ident in (Office1955.PIERRE, Office1955.PAUL)

    def memoires(self, journee: R.Journee, office: Office1955.Office) -> list[Ligne]:
        """CN III : les mémoires de l'office, et celle des Rogations aux jours des litanies."""
        jour, commemoraisons = journee.jour, list(journee.commemoraisons)
        lignes = [self._memoire_inscrite(journee, c) for c in commemoraisons]
        majeures = jour == litanies_majeures(jour.year, avant_1960=True)
        if not majeures and not (office.semaine == 'Pasc5' and office.feria in (2, 3)):
            return lignes                       # le lundi, l'office même en fait mémoire
        if office.c.privilegiee or self.nom(journee.office, jour) == ROGATIONS:
            return lignes                       # CN II, 12 : l'octave de Pâques n'admet aucune mémoire
        rogations = self._memoire(ROGATIONS, jour, 'Rogations', reserve='si la messe des Rogations n’est pas dite')
        toujours = [l for l, c in zip(lignes, commemoraisons) if c.privilegiee]
        autres = [l for l, c in zip(lignes, commemoraisons) if not c.privilegiee]
        if majeures:                            # CN III, 2 e : jamais omises, avant les mémoires ordinaires
            return (toujours + [rogations] + autres)[:max(2, len(toujours) + 1)]
        # MR, AV V : les deux autres jours aussi, mais dans les limites de CN III, 4
        limite = 0 if office.c.rite == R.PREMIERE else 1 if office.c.rite == R.SECONDE else 2
        return toujours + (autres + [rogations])[:limite]

    @staticmethod
    def procession_permise(office: Office1955.Office) -> bool:
        return office.c.nature != R.FERIE or office.c.privilegiee     # MR, Litanies : sinon la messe du jour est déjà celle-là

    def au_choix(self, journee: R.Journee) -> list[Messe]:
        """CN II, 22 : en carême, la férie ou la fête. CN V, 5 : aux féries de l'année, le saint commémoré."""
        office = journee.office
        if journee.au_choix:
            autre = R.de_l_autre(journee)
            return [self._messe_au_choix(autre, autre.office.titre, 'Hors du chœur, à la place de celle du jour (II, 22)')]
        if office.nature != R.FERIE or not M.semaine(journee.jour).startswith(('Epi', 'Pent')) or office.majeure:
            return []
        return [self._messe_au_choix(replace(journee, office=replace(c.celebration, nature=R.FETE, rite=R.SIMPLE), commemoraisons=()),
                                     c.titre, 'Comme à une fête, à la place de celle de la férie (V, 5)')
                for c in journee.commemoraisons if c.celebration.nature in (R.MEMOIRE, R.FETE)]

    def _messe_au_choix(self, journee: R.Journee, titre: str, permission: str) -> Messe:
        office = self.Office(journee.office, journee.jour)
        formulaire = self.Formulaire(self.nom(journee.office, journee.jour), journee.jour,
                                     office.livret.commun if office.sans_propre else None)
        return Messe(f'messe-{journee.office.ident}', f'Au choix : {titre}',
                     self.composer(office, formulaire, self.memoires(journee, office)), permission)

    def _particularites(self, office: Office1955.Office, passion: bool, cinq_lecons: bool, avec_gloria: bool) -> list[str]:
        notes = super()._particularites(office, passion, False, avec_gloria)
        if not avec_gloria and not office.des_defunts:
            notes.append('À la fin : Benedicámus Dómino')           # MR XIII
        return notes

    def _fin_particuliere(self, nom: str) -> list[Partie]:
        if nom == 'Sancti/12-25m3':             # CN V, 9
            return [Partie('notes', (Ligne(note='Dernier évangile : celui de l’Épiphanie, Matt 2:1-12'),))]
        return super()._fin_particuliere(nom)

    def messes(self, journee: R.Journee) -> list[Messe]:
        """Les numéros du code de 1960 n'ont pas cours ici."""
        return [replace(m, forme=_sans_renvoi(m.forme), parties=tuple(
            replace(p, lignes=tuple(replace(l, note=_sans_renvoi(l.note)) for l in p.lignes)) for p in m.parties))
            for m in super().messes(journee)]


def _sans_renvoi(note: str) -> str:
    return re.sub(r' \(RG [^)]*\)', '', note)


def messes(journee: R.Journee) -> list[Messe]:
    return Missel().messes(journee)
