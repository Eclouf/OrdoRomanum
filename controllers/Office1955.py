# -*- encoding:utf-8 -*-
"""
    Office heure par heure, rubriques de 1955 : ce qui diffère de celui de 1960 (voir Office1960).

    Rubriques1955 décide de l'office, des mémoires et des vêpres. Sigles : voir Rubriques1955.
"""
import re
from datetime import date
from typing import Optional

from controllers import Rubriques1955 as R
from controllers import Office1960 as O
from controllers.Office1960 import Ligne, Partie


class Livret(O.Livret):
    rubriques = '1955'


PIERRE, PAUL = 'Pierre/mémoire', 'Paul/mémoire'     # leurs mémoires inséparables (voir Ordo1955)
FICHIERS = {'Epi1-0/dimanche': 'Tempora/Epi1-0a', 'Pent01-0/dimanche': 'Tempora/Pent01-0a',
            PIERRE: 'Sancti/02-22', PAUL: 'Sancti/06-30',
            'Pent02-0': 'Tempora/Pent02-0', 'Pent03-0': 'Tempora/Pent03-0'}
# CN II, 19 : « officium dicitur prouti nunc ». L'octave est supprimée, son office reste au dimanche
DIMANCHES_DES_OCTAVES = {'Pasc6-0': 'Tempora/Pasc5-4', 'Pent02-0': 'Tempora/Pent01-4', 'Pent03-0': 'Tempora/Pent02-5'}


def fichier(c: R.Celebration, jour: date) -> str:
    """Fichier de Divinum Officium où sont les parties de cette célébration."""
    if c.ident in FICHIERS:
        return FICHIERS[c.ident]
    if c.fiche:
        return c.fiche['source']
    if c.nature == R.SAMEDI:
        return O._sainte_vierge_au_samedi(jour)
    fixe = f'{jour:%m-%d}'
    return f'Sancti/{fixe}' if '01-07' <= fixe <= '01-12' else O.fichier_du_temporal(jour, '1955')


class Office(O.Office):
    Livret, rubriques = Livret, Livret.rubriques
    DOXOLOGIES_SANS_VERSET = ()
    fichier = staticmethod(fichier)

    def __init__(self, celebration: R.Celebration, jour: date, veille: bool = False, commemores: tuple = ()) -> None:
        super().__init__(celebration, jour, veille)
        self.commemores = commemores                # célébrations dont on fait mémoire : neuvième leçon
        self.en_memoire = False
        self.regles = self.regles.replace('scriptura1960', '')
        if octave := DIMANCHES_DES_OCTAVES.get(celebration.ident):
            self.livret.lien, self.livret.commun = 'ex', octave
            self.regles += '; ' + self.livret.regles_du_commun

    @staticmethod
    def _mois(jour: date) -> str:
        """RB IV, 7 : le premier dimanche du mois est le plus proche des calendes."""
        return O.semaine_du_mois(jour, avant_1960=True)

    # --- Forme de l'office ---

    @property
    def des_defunts(self) -> bool:
        return self.c.ident == R.DEFUNTS

    @property
    def trois_nocturnes(self) -> bool:
        """RB XV : fêtes doubles, dimanches et octave de Noël ; vigile de la Pentecôte (CN II, 17)."""
        if self.triduum or self.des_defunts or self.c.ident == 'Pasc6-6':
            return True
        if self.semaine.startswith(('Pasc0', 'Pasc7')):
            return False
        return self.dominical or self.c.rite <= R.DOUBLE and self.c.nature in (R.FETE, R.OCTAVE)

    @property
    def petites_heures_festives(self) -> bool:
        """
        Antiennes de laudes, et psaumes du dimanche si l'office en a : fêtes et dimanches de 1re classe (CN IV, 12 a),
        octaves du Seigneur et leurs dimanches, vigiles de Noël et de la Pentecôte (AV I, 2), semaine sainte.
        Les autres fêtes ont le psautier de la férie (CN IV, 12 b et c).
        """
        c = self.c
        return c.nature in (R.FETE, R.DIMANCHE) and c.rite == R.PREMIERE or c.nature == R.OCTAVE or \
            c.nature in (R.VIGILE, R.FERIE) and c.privilegiee or c.ident in (*DIMANCHES_DES_OCTAVES, 'Nat1-0')

    # --- Matines ---

    def _versets_du_psautier(self, psalmodie: list) -> tuple[list[str], str]:
        if self.trois_nocturnes and re.match('Pasc[1-6]', self.semaine) and self.feria:
            return self._en_versets(self._psautier('Psalmi matutinum', 'Pasch Ant Feria')), O.TEMPS['Pasch']
        if self.trois_nocturnes and self.du_temps and self.temps in ('Adv', 'Quad', 'Quad5', 'Pasch'):
            return [self._verset_du_temps(self.temps, n) for n in (1, 2, 3)], O.TEMPS[self.temps]
        return super()._versets_du_psautier(psalmodie)

    def _verset_du_temps(self, saison: str, n: int) -> Optional[str]:
        """CN II, 17 : après l'Ascension, les versets des nocturnes restent ceux du psautier."""
        return super()._verset_du_temps('Pasch' if saison == 'Asc' else saison, n)

    def _versets_des_nocturnes(self, antiennes_propres: bool) -> list[Optional[str]]:
        """AV I, 3 et 5 : avec les psaumes du psautier, ses versets."""
        return super()._versets_des_nocturnes(antiennes_propres) if antiennes_propres else [None] * 3

    def _antiennes_pascales(self) -> list[str]:
        """Le dimanche : une antienne par nocturne."""
        return [a for a, _ in self._psautier('Psalmi matutinum', 'Pasch0') if not a.startswith('V. ')]

    def _lecons(self) -> list[Partie]:
        rangs = list(range(1, 10 if self.trois_nocturnes else 4))
        lecons = [self._lecture(n) for n in rangs]
        if not self.trois_nocturnes and self.c.nature == R.SAMEDI:
            lecons[2] = self.livret.chercher(f'Lectio M{self.jour.month:02d}')
        elif not self.trois_nocturnes and self.c.nature == R.FETE:
            # AV I, 6 et 8 : deux leçons de l'Écriture, la troisième du saint
            # celle des fêtes simplifiées, abrégée, si le saint a les siennes
            vie = self.livret.propre('Lectio4')[0] and self.livret.propre('Lectio94')[0]
            lecons[2] = (vie, 'propre') if vie else self._lecture(4)
        elif self.trois_nocturnes and self.c.nature == R.FETE and (neuvieme := self._neuvieme_lecon()):
            lecons[8] = neuvieme
        elif self.trois_nocturnes and self.livret.propre('Lectio8')[0] and not self.livret.propre('Lectio9')[0] \
                and (not lecons[8][0] or lecons[8][1].startswith('du commun')):
            # La neuvième était celle d'un simple dont CN II, 21 ne garde que la mémoire
            lecons[8] = {'debut': 'Suite de la huitième leçon', 'titre': 'partagée en deux'}, 'propre'
        repons = [self._repons(n) for n in rangs]
        if self.livret.pascal and len(repons) == 9 and repons[6] in repons[:3]:
            repons[6] = self.livret.parties('Commune/C1p')['Responsory2']   # au temps pascal, au lieu du répété
        if self.te_deum:
            repons[-1] = 'Te Deum'
        return [Partie('lecons', tuple(self._ligne_de_lecon(*l) for l in lecons)),
                Partie('repons', tuple(Ligne(r) for r in repons))]

    def _lecture(self, n: int) -> tuple:
        if n <= 3 and 'Lectio1 Quad' in self.regles and not self.careme_strict:
            # Saint Gabriel, saint Casimir : le commun n'est assigné qu'en carême, faute d'Écriture occurrente
            occurrente = self.ecriture.propre(f'Lectio{n}')[0]
            if occurrente and not self._homelie(self.ecriture):
                return occurrente, "de l'Écriture occurrente"
        return super()._lecture(n)

    def _repons(self, n: int) -> str:
        if n <= 3 and self.semaine.startswith('Nat') and self.jour.month == 1 and self.jour.day > 6 \
                or self.semaine == 'Epi1' and self.jour.day < 13 and self.c.nature in (R.FERIE, R.SAMEDI):
            # CN II, 15 : l'Écriture occurrente avec ses répons ; ceux de l'Épiphanie si elle n'en a pas
            jour = self.Livret(f'Sancti/{self.jour:%m-%d}', self.jour)
            livret = self.ecriture if self.ecriture.propre('Responsory1')[0] else jour
            return livret.chercher(f'Responsory{n}')[0]
        repons = super()._repons(n)
        if not repons and n <= 3 and self.feria > 3:
            # Vendredi après la Fête-Dieu, sans son octave : les répons reviennent tous les trois jours
            repons = self.Livret(f'Tempora/{self.semaine}-{self.feria - 3}', self.jour).chercher(f'Responsory{n}')[0]
        return repons or ''

    def _neuvieme_lecon(self) -> Optional[tuple]:
        """RB XXVI, 3 ; AV IV, 2 : l'homélie du dimanche, de la férie ou de la vigile dont on fait mémoire."""
        for c in self.commemores:
            if c.nature not in (R.DIMANCHE, R.FERIE, R.VIGILE):
                continue
            livret = self.Livret(self.fichier(c, self.jour), self.jour)
            lecon = livret.propre('Lectio7' if c.nature == R.DIMANCHE else 'Lectio1')[0]
            deja = (self._lecture(7)[0] or {}).get('ref', '')
            if lecon and 'homelie' in lecon and lecon['ref'].split('-')[0] != deja.split('-')[0]:
                return lecon, f'de la mémoire « {c.titre} »'
        return None

    # --- Mémoires et oraison ---

    def memoire(self, titre: str, n: int) -> Ligne:
        self.en_memoire = True
        # Saint Pierre et saint Paul, l'un avec l'autre, ont partout la même mémoire
        return super().memoire(titre, 1 if self.c.ident in (PIERRE, PAUL) else n)

    def antienne_ou_verset(self, code: str, genre: str, n: int) -> Optional[Partie]:
        if self.en_memoire:
            if genre == 'Versum' and self.c.ident == 'Epi1-0/dimanche':
                return self._en_partie(code, *self.livret.chercher('Versum Tertia'))    # inscrit à la sainte Famille
            if n == 3 and self.livret.propre(f'{genre} 1')[0] and not self.livret.propre(f'{genre} 3')[0]:
                n = 1
        return super().antienne_ou_verset(code, genre, n)

    def _oraison(self, n: int = 2) -> tuple:
        if n == 3 and self.c.nature == R.FERIE and self.livret.nom.startswith(('Tempora/093-', 'Tempora/Adv', 'Tempora/Pasc5-1')):
            # RB XXX, 2 : aux Quatre-Temps et aux Rogations, l'oraison du jour cesse après none
            dimanche = self._dimanche()
            return dimanche.propre('Oratio')[0], 'du dimanche'
        commun = self.livret.commun or ''
        if commun.startswith('Commune/') and not self.des_defunts and not any(
                self.livret.propre(s)[0] for s in ('Oratio', 'Oratio 2', 'Oratio 3')):
            # Le commun en a d'autres au choix ; la première suffit
            if valeur := self.livret.parties(commun).get('Oratio'):
                return self._nommer(valeur), O.etiquette(commun, '', '1955')
        return super()._oraison(n)

    # --- Prime ---

    def _psaumes_de_prime(self, psaumes: list[str]) -> list[str]:
        """Le psaume qui a cédé sa place à laudes, au second schéma, se dit à prime ; le 117e n'est que des dimanches."""
        if psaumes[0] != '117':
            return [p.strip('[]') for p in psaumes if self.second_schema or p[0] != '[']
        if self.dominical and self.second_schema:
            return ['92', '99'] + psaumes[1:]
        festif = self.semaine in ('Pasc0', 'Pasc7') or not self.dominical and (self.feria or self.petites_heures_festives)
        return ['53'] + psaumes[1:] if festif else psaumes

    @property
    def _capitule_du_psautier(self) -> str:
        """RB XV, 2 : « Pacem » aux féries, hors du temps pascal."""
        ferial = self.ferial and self.feria and self.c.ident != '12-24'
        return 'Feria' if ferial and not self.semaine.startswith('Pasc') else 'Dominica'

    def _lecon_breve(self) -> Partie:
        """RB XV, 3 ; AV I, 5 : aux fêtes, le capitule de none, si le propre ou le commun n'en a pas une."""
        if self.c.nature in (R.FETE, R.SAMEDI) or self.c.ident in DIMANCHES_DES_OCTAVES:
            for section in ('Lectio Prima', 'Capitulum Nona'):
                valeur, origine = self.livret.chercher(section)
                if valeur:
                    return self._en_partie('lecon_breve', valeur, origine)
        return super()._lecon_breve()


def _soir(journee: R.Journee, lendemain: R.Journee) -> O.Soir:
    jour, demain, vepres = journee.jour, lendemain.jour, R.vepres(journee, lendemain)
    de_demain = vepres.de == 'tomorrow'
    office = Office(vepres.office, demain if de_demain else jour, veille=de_demain)
    memoires = []
    for c in vepres.commemoraisons:
        premieres = c.celebration in (lendemain.office, lendemain.dimanche) and c.celebration != journee.office
        memoires.append(Office(c.celebration, demain if premieres else jour, veille=premieres).memoire(c.titre, 1 if premieres else 3))
    # CN IV, 12 : fêtes de 1re et de 2e classe, doubles du Seigneur et de la Vierge ; AV I, 2 : octaves du Seigneur
    c = office.c
    du_dimanche = c.nature == R.OCTAVE or office.triduum or c.ident in ('Pasc0-0', 'Pasc7-0') or c.nature == R.FETE and (
        c.rite <= R.SECONDE or c.rite <= R.DOUBLE and (c.du_seigneur or c.de_la_vierge))
    return O.Soir(office, tuple(memoires), du_dimanche,
                  Office(journee.office, jour) if vepres.du_chapitre else None)


def preparer(journee: R.Journee, lendemain: R.Journee) -> tuple[Office, O.Soir, dict[str, list[Partie]]]:
    office = Office(journee.office, journee.jour, commemores=tuple(c.celebration for c in journee.commemoraisons))
    soir = _soir(journee, lendemain)
    laudes = [Office(c.celebration, journee.jour).memoire(c.titre, 2) for c in journee.commemoraisons]
    return office, soir, O.dire(office, laudes, soir)


def heures(journee: R.Journee, lendemain: R.Journee) -> dict[str, list[Partie]]:
    return preparer(journee, lendemain)[2]
