# -*- encoding:utf-8 -*-
"""
    Messe du jour, rubriques de 1960 : ce qu'il faut dire, de l'introït à la postcommunion.
    Les numéros « RG » renvoient aux Rubriques générales du Bréviaire et du Missel (1960), 1re et 3e parties.

    Rubriques1960 décide de l'office et des mémoires ; ce module choisit chaque partie dans le propre, le commun ou
    la messe du dimanche. Les données viennent de models/do/1960/messes.json (scripts/import_divinum_officium.py).
"""
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from controllers import Rubriques1960 as R
from controllers.Office1960 import Ligne, Office, Partie, donnees, etiquette, feria, fichier, litanies_majeures, paques, semaine

PREFACES = {
    'Nat': 'de Noël', 'Epi': "de l'Épiphanie", 'Quad': 'du Carême', 'Quad5': 'de la Sainte Croix',
    'Chrismatis': 'de la messe chrismale', 'Pasch': 'de Pâques', 'Asc': "de l'Ascension", 'Cord': 'du Sacré-Cœur',
    'Regis': 'du Christ Roi', 'Spiritu': 'du Saint-Esprit', 'Trinitate': 'de la Sainte Trinité',
    'Maria': 'de la Sainte Vierge', 'Joseph': 'de saint Joseph', 'Apostolis': 'des Apôtres',
    'Communis': 'commune', 'Defunctorum': 'des défunts',
}
# Autres noms des fichiers. Les préfaces de saint Jean-Baptiste et de la Dédicace n'ont pas de numéro en 1960 (RG 484-499)
_AUTRES_NOMS = {'Pent': 'Spiritu', 'Cruce': 'Quad5', 'Sacramento': None, 'Baptista': None, 'Dedicatio': None, 'Sanctis': None}
_MYSTERES = {'Epi', 'Quad5', 'Cord', 'Regis', 'Spiritu', 'Trinitate'}  # RG 484 b : gardées dans l'octave de Noël

ROGATIONS = 'Tempora/Pasc5-1'
PROPAGATION = 'Commune/Propaganda'
COURONNEMENT = date(2025, 5, 18)  # du pape régnant, à changer avec lui : Commune/Coronatio, comme Divinum Officium
APOTRES = {'02-22', '06-11'}  # RG 475 e : Chaire de saint Pierre, saint Barnabé


# --- Le propre et le commun -------------------------------------------------------------------

class Formulaire:
    """Parties propres d'une messe, puis celles de la messe ou du commun dont elle dépend, puis du dimanche."""
    rubriques = '1960'

    def __init__(self, nom: Optional[str], jour: date, commun: Optional[str] = None) -> None:
        self.jour, self.semaine = jour, semaine(jour)
        self.pascal = self.semaine.startswith('Pasc')
        self.careme = self.semaine.startswith('Quad')  # dès la Septuagésime
        nom = nom or ''
        if jour.month > 6 and nom.startswith('Tempora/Epi'):
            nom = nom.replace('/Epi', '/PentEpi')  # RG 298 : dimanches après l'Épiphanie repris en novembre
        self.nom = nom
        lien = self._messes.get(nom, {}).get('lien')
        self.commun = commun or lien and self._pascal(lien[1])
        if self.semaine == 'Epi1' and re.fullmatch(r'Sancti/01-(0[7-9]|1[012])', nom):
            self.commun = 'Tempora/Epi1-0a'  # après le premier dimanche, sa messe et non plus celle de la fête

    @property
    def _messes(self) -> dict:
        return donnees('messes', self.rubriques)

    def _pascal(self, nom: str) -> str:
        return f'{nom}p' if self.pascal and f'{nom}p' in self._messes else nom

    def parties(self, nom: Optional[str]) -> dict:
        messe = self._messes.get(nom)
        if not messe:
            return {}
        return messe['parties'] | (messe.get('pascal' if self.pascal else 'careme' if self.careme else '') or {})

    @property
    def regles(self) -> str:
        return self.parties(self.nom).get('Rule', '')

    @property
    def dimanche(self) -> Optional[str]:
        """RG 299 : la messe du dimanche précédent, aux féries qui n'en ont pas."""
        if not self.nom.startswith(('Tempora/', 'Sancti/01-')):
            return None
        code = f'{self.semaine}-0'
        if self.semaine.startswith('Nat') and self.jour.month == 12:
            return 'Sancti/12-25m3'  # la messe du jour de Noël, dans son octave
        if self.semaine.startswith(('Epi1', 'Nat')):
            code = 'Epi1-0a'
        elif self.semaine == 'Pent01':
            code = 'Pent01-0a'
        elif self.jour.month > 6 and self.semaine.startswith('Epi'):
            code = f'Pent{code}'
        entree = donnees('temporal', self.rubriques).get(code)
        return entree['source'] if entree else f'Tempora/{code}'

    def _suite(self) -> list[str]:
        """Fichiers où chercher, dans l'ordre."""
        noms, nom = [self.nom], self.commun
        while nom and nom not in noms and len(noms) < 6:
            noms.append(nom)
            lien = self._messes.get(nom, {}).get('lien')
            nom = lien and self._pascal(lien[1])
        return noms + ([self.dimanche] if self.dimanche and self.dimanche not in noms else [])

    def _etiquette(self, nom: str) -> str:
        return 'du dimanche' if nom == self.dimanche != self.nom else etiquette(nom, self.nom, self.rubriques)

    def chercher(self, section: str) -> tuple:
        for nom in self._suite():
            if valeur := self.parties(nom).get(section):
                if section.startswith(('Oratio', 'Secreta', 'Postcommunio')):
                    valeur = self._nommer(valeur, section)
                return valeur, self._etiquette(nom)
        return None, ''

    def chants(self) -> tuple:
        """Graduel, Allelúja ou trait, selon le temps (RG 469)."""
        for nom in self._suite():
            parties = self.parties(nom)
            chants = parties.get('Graduale')
            if nom == self.dimanche and nom != self.nom and feria(self.jour):
                chants = parties.get('GradualeF') or chants
            if self.pascal:
                chants = parties.get('GradualeP') or chants
            elif self.careme and (trait := parties.get('Tractus')):
                # Le trait remplace l'Allelúja ; certains fichiers ne redisent pas le graduel
                chants = [c for c in chants or [] if c[0] == 'graduel' and trait[0][0] != 'graduel'] + trait
            if chants:
                return [c for c in chants if not (self.careme and c[0] == 'alleluia')], self._etiquette(nom)
        return [], ''

    def _nommer(self, texte: str, section: str) -> str:
        lignes = (self.parties(self.nom).get('Name') or '').split('\n')
        propre = next((l for l in lignes if l.startswith(f'{section}=')), lignes[0])
        nom = propre.rpartition('=')[2].strip()
        return re.sub(r'N\.(?: et N\.)?', nom, texte) if nom else texte


# --- La messe ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Messe:
    ident: str
    nom: str
    parties: tuple[Partie, ...]
    forme: str = ''


def _partie(code: str, trouvee: tuple, note: bool = False) -> Optional[Partie]:
    valeur, origine = trouvee
    return Partie(code, (Ligne(note=valeur) if note else Ligne(valeur),), origine) if valeur else None


def anniversaire_du_pape(annee: int) -> Optional[date]:
    """RG 449 et 450 : remis au lendemain quand tombe une des grandes fêtes de RG 91, 1 à 3."""
    jour = COURONNEMENT.replace(year=annee)
    if annee < COURONNEMENT.year:
        return None
    return jour + timedelta(1) if (jour - paques(annee)).days in (39, 49, 56, 60, 68) else jour


def _lecons(formulaire: Formulaire) -> Optional[Partie]:
    """RG 467 et 468 : leçons qui précèdent l'épître aux Quatre-Temps, et deux mercredis de Carême."""
    lignes = []
    for n in range(1, 6):
        ref, _ = formulaire.chercher(f'LectioL{n}')
        if ref:
            chants = formulaire.chercher(f'GradualeL{n}')[0] or []
            lignes.append(Ligne(' ; '.join(texte for _, texte in chants), ref))
    return Partie('lecons', tuple(lignes), 'propre') if lignes else None


CHANTS = {'graduel': 'Graduel', 'alleluia': 'Allelúja', 'trait': 'Trait'}


# --- Les messes d'un jour ---------------------------------------------------------------------

def _vendredi_saint() -> Messe:
    """Tempora/Quad6-5r : il n'y a pas de messe."""
    return Messe('messe', 'Action liturgique', (
        Partie('lecons', (Ligne('Dómine, audívi audítum tuum', psaume='Osee 6:1-6'),
                          Ligne('Eripe me, Dómine, ab hómine', psaume='Exod 12:1-11')), 'propre'),
        Partie('oraison', (Ligne('Deus, a quo et Judas reátus sui pœnam'),), 'propre'),
        Partie('passion', (Ligne(note='Joann 18:1-40; 19:1-42'),), 'propre'),
        Partie('deroulement', (Ligne(note='Oraisons solennelles'), Ligne(note='Adoration de la Croix'),
                               Ligne(note='Communion'))),
    ), 'Pas de messe ; vers trois heures de l’après-midi')


def _vigile_pascale() -> Messe:
    """Tempora/Quad6-6r"""
    def seule(code: str, texte: str = '', note: str = '') -> Partie:
        return Partie(code, (Ligne(texte, note=note),), 'propre' if texte or ':' in note else '')
    return Messe('messe', 'Vigile pascale', (
        Partie('avant', tuple(Ligne(note=n) for n in ('Bénédiction du feu et du cierge', 'Procession, puis Exsúltet'))),
        Partie('lecons', (Ligne(psaume='Gen 1:1-31; 2:1-2'), Ligne('Cantémus Dómino', psaume='Exod 14:24-31; 15:1'),
                          Ligne('Vínea facta est dilécto', psaume='Isa 4:2-6'),
                          Ligne('Atténde, cælum, et loquar', psaume='Deut 31:22-30')), 'propre'),
        Partie('deroulement', tuple(Ligne(note=n) for n in (
            'Litanies des saints, première partie', 'Bénédiction de l’eau baptismale',
            'Rénovation des promesses du baptême', 'Litanies des saints, seconde partie'))),
        seule('gloria', 'Glória in excélsis'),
        seule('oraison', 'Deus, qui hanc sacratíssimam noctem glória domínicæ Resurrectiónis illústras'),
        seule('epitre', note='Col 3:1-4'),
        Partie('chants', (Ligne('Confitémini Dómino, quóniam bonus', 'Allelúja'),
                          Ligne('Laudáte Dóminum, omnes gentes', 'Trait')), 'propre'),
        seule('evangile', note='Matt 28:1-7'),
        seule('credo', note='Ne se dit pas'),
        seule('preface', note=PREFACES['Pasch']),
        seule('canon', note='Communicántes et Hanc ígitur de Pâques'),
        Partie('laudes', (Ligne('Et valde mane una sabbatórum', note='psaume 150, puis Benedictus'),), 'propre'),
        seule('postcommunion', 'Spíritum nobis, Dómine, tuæ caritátis infúnde: ut, quos sacraméntis Paschálibus'),
        Partie('notes', tuple(Ligne(note=n) for n in (
            'Ni introït, ni antiennes d’offertoire et de communion', 'Ite, missa est, avec deux Allelúja',
            'Pas de dernier évangile (RG 510)'))),
    ), 'La nuit de Pâques')


AVANT = {'02-02': 'Bénédiction des cierges et procession', 'ash_wednesday': 'Bénédiction et imposition des cendres',
         'sun_lent_6': 'Bénédiction des rameaux et procession'}


def _avant(journee: R.Journee, s: str, f: int) -> str:
    if journee.jour.month == 2 and journee.jour.day == 2:
        return AVANT['02-02']
    return AVANT['ash_wednesday'] if (s, f) == ('Quadp3', 3) else AVANT['sun_lent_6'] if (s, f) == ('Quad6', 0) else ''


def _commemoraison_inscrite(formulaire: Formulaire, journee: R.Journee) -> Ligne:
    textes = [(a, formulaire.chercher(f'Commemoratio {section}')[0]) for a, section in
              (('Coll.', 'Oratio'), ('Secr.', 'Secreta'), ('Postc.', 'Postcommunio'))]
    titre = ((journee.office.fiche or {}).get('mass') or {}).get('commemoration') or (
        'Sainte Anastasie, Martyre' if formulaire.nom == 'Sancti/12-25m2' else 'Commémoraison')
    return Ligne(' — '.join(f'{a} {t}' for a, t in textes if t), note=titre)


class Missel:
    """Ce que les rubriques de 1960 décident pour la messe d'un jour."""
    Formulaire, Office, fichier = Formulaire, Office, staticmethod(fichier)
    SAUF = 'sauf aux messes chantées non conventuelles'
    mutuelles = None    # fichier des mémoires mutuelles de saint Pierre et de saint Paul ; à défaut, la messe du jour

    def nom(self, c: R.Celebration, jour: date) -> str:
        """Fichier de la messe de cet office."""
        return self.fichier(c, jour)

    def gloria(self, office: Office) -> bool:
        """RG 431 et 432 : comme le Te Deum à matines ; toujours à la messe du Jeudi saint et à la vigile pascale."""
        return office.te_deum or office.semaine == 'Quad6' and office.feria in (4, 6)

    def credo(self, office: Office, commun: Optional[str]) -> bool:
        """RG 475 et 476"""
        c, s = office.c, office.semaine
        if office.des_defunts or s == 'Quad6' and office.feria >= 4:
            return False
        if office.feria == 0 or s in ('Pasc0', 'Pasc7') or s.startswith('Nat') and (office.jour.month == 12 or office.jour.day == 1):
            return True
        if c.nature != R.FETE:
            return False
        if c.classe == 1 or c.ident in APOTRES:
            return True
        return c.classe == 2 and (c.du_seigneur or c.de_la_vierge or bool(re.match(r'Commune/C1a?p?$', commun or '')))

    @staticmethod
    def credo_aux_rogations(office: Office) -> bool:
        return office.feria == 0

    def preface(self, office: Office, formulaire: Formulaire) -> str:
        """Nom de la préface, clé de PREFACES (RG 482-499)."""
        if office.des_defunts:
            return 'Defunctorum'
        jour = office.jour
        octave = jour.month == 12 and jour.day >= 25 or (jour.month, jour.day) == (1, 1)
        propre, par_defaut = self._preface_inscrite(formulaire), 'Communis'
        if propre == 'Trinitate' and office.c.nature == R.FERIE:
            propre = None  # RG 494 b : la messe du dimanche, reprise en semaine, n'en garde pas la préface
        if propre == 'Apostolis' and re.match(r'Commune/C[234]b(?:-\d)?p?$', formulaire.commun or ''):
            # Souverains pontifes : RG 497 ne nomme que les Apôtres et évangélistes, le temps passe donc avant
            propre, par_defaut = None, propre
        if propre and not (octave and propre not in _MYSTERES):
            return propre
        return self._preface_du_temps(office, octave) or par_defaut

    @staticmethod
    def _preface_inscrite(formulaire: Formulaire) -> Optional[str]:
        for regles in (formulaire.regles, formulaire.parties(formulaire.commun).get('Rule', '')):
            if m := re.search(r'Prefatio1960=(\w+)', regles) or re.search(r'Prefatio=(\w+)', regles):
                return _AUTRES_NOMS.get(m[1], m[1] if m[1] != 'Communis' else None)
        return None

    @staticmethod
    def _preface_du_temps(office: Office, octave: bool) -> Optional[str]:
        """Saison, puis la Vierge et le dimanche."""
        jour, s = office.jour, office.semaine
        if octave or jour.month == 1 and 2 <= jour.day <= 5:
            return 'Nat'
        if jour.month == 1 and 6 <= jour.day <= 13:
            return 'Epi'
        if s.startswith('Quad') and office.ecriture.jour >= paques(jour.year) - timedelta(46):
            return 'Quad5' if s in ('Quad5', 'Quad6') else 'Quad'
        if s.startswith('Pasc'):
            if s == 'Pasc7' or s == 'Pasc6' and office.feria == 6:
                return 'Spiritu'
            return 'Asc' if s == 'Pasc6' or s == 'Pasc5' and office.feria >= 4 else 'Pasch'
        if office.c.de_la_vierge and office.c.nature in (R.FETE, R.SAMEDI):
            return 'Maria'
        return 'Trinitate' if office.feria == 0 else None

    def canon(self, office: Office) -> str:
        """Communicantes et Hanc igitur propres (RG 501 ; jours donnés par le missel)."""
        jour, s = office.jour, office.semaine
        vigile_de_pentecote = s == 'Pasc6' and office.feria == 6
        if s in ('Pasc0', 'Pasc7') or vigile_de_pentecote:
            fete = 'de Pâques' if s == 'Pasc0' else 'de la Pentecôte'
            return f'Communicántes et Hanc ígitur {fete}'
        if jour.month == 12 and jour.day >= 25 or (jour.month, jour.day) == (1, 1):
            return 'Communicántes de Noël'
        if (jour.month, jour.day) == (1, 6):
            return "Communicántes de l'Épiphanie"
        return "Communicántes de l'Ascension" if s == 'Pasc5' and office.feria == 4 else ''

    @staticmethod
    def a_une_sequence(office: Office, formulaire: Formulaire) -> bool:
        return 'Sequentia' in formulaire.regles

    def _memoire(self, nom: Optional[str], jour: date, titre: str, commun: Optional[str] = None, reserve: str = '',
                 inscrites: Optional[dict] = None) -> Ligne:
        """Collecte, secrète et postcommunion d'une commémoraison. `inscrites` : celles que donne la messe du jour."""
        formulaire = self.Formulaire(nom, jour, commun)
        textes = [(abrege, (inscrites or {}).get(section) or formulaire.chercher(section)[0]) for abrege, section in
                  (('Coll.', 'Oratio'), ('Secr.', 'Secreta'), ('Postc.', 'Postcommunio'))] if nom or commun else []
        return Ligne(' — '.join(f'{a} {t}' for a, t in textes if t), note=titre, origine=reserve)

    @staticmethod
    def _inseparable(c: R.Celebration) -> bool:
        """Saint Pierre avec saint Paul, saint Paul avec saint Pierre."""
        return c.inseparable

    def _memoire_inscrite(self, journee: R.Journee, c: R.Commemoraison) -> Ligne:
        jour, inseparable = journee.jour, self._inseparable(c.celebration)
        # RG 108 ; CN III, 4 a : une commémoraison ordinaire ne se fait pas aux messes chantées
        reserve = '' if c.privilegiee or inseparable else self.SAUF
        autre = self.Office(c.celebration, jour)
        commun = autre.livret.commun if autre.sans_propre else None
        inscrites = None
        if inseparable:  # le missel donne l'autre apôtre à la suite
            autre_apotre = ' Pauli' if 'Paul' in c.titre else ' Petri'
            du_jour = self.Formulaire(self.mutuelles or self.fichier(journee.office, jour), jour)
            inscrites = {section.removesuffix(autre_apotre): texte for section, texte in du_jour.parties(du_jour.nom).items()
                         if section.endswith(autre_apotre)}
        return self._memoire(self.nom(c.celebration, jour), jour, c.titre, commun, reserve, inscrites)

    def memoires(self, journee: R.Journee, office: Office) -> list[Ligne]:
        """RG 106-114, 433-446 et 453"""
        jour = journee.jour
        lignes = [self._memoire_inscrite(journee, c) for c in journee.commemoraisons]
        if jour == litanies_majeures(jour.year) and office.classe > 1:  # RG 109 f
            lignes = [self._memoire(ROGATIONS, jour, 'Rogations', reserve='si la messe des Rogations n’est pas dite')] \
                + lignes[:1 if office.classe > 2 else 0]
        if jour.month == 10 and jour.weekday() == 6 and 18 <= jour.day <= 24 and not (office.c.classe == 1 and office.c.du_seigneur):
            lignes.insert(0, self._memoire(PROPAGATION, jour, 'Pour la propagation de la foi', reserve='sous une seule conclusion'))
        if jour == anniversaire_du_pape(jour.year):
            lignes.insert(0, self._memoire('Commune/Coronatio', jour, 'Pour le pape, anniversaire de son couronnement', reserve='sous une seule conclusion'))
        return lignes

    def composer(self, office: Office, formulaire: Formulaire, du_jour: list[Ligne] = (), rogations: bool = False) -> tuple[Partie, ...]:
        """Toutes les parties d'une messe. `rogations` : messe votive, violette, qui n'a rien de l'office du jour."""
        chants, origine = formulaire.chants()
        avec_gloria = self.gloria(office) and not rogations and 'no Gloria' not in formulaire.regles.split('; ')
        du_temps = formulaire.nom.startswith('Tempora/') and office.semaine in ('Quad5', 'Quad6')
        nom_preface = self.preface(office, formulaire) if not rogations else 'Pasch'
        lecons = _lecons(formulaire)
        parties = [
            _partie('introit', formulaire.chercher('Introitus')),
            Partie('gloria', (Ligne('Glória in excélsis' if avec_gloria else '', note='' if avec_gloria else 'Ne se dit pas'),)),
            _partie('oraison', formulaire.chercher('Oratio')),
            lecons,
            Partie('memoires', tuple(du_jour)) if du_jour else None,
            _partie('epitre', formulaire.chercher('Lectio'), note=True),
            Partie('chants', tuple(Ligne(texte, CHANTS[genre]) for genre, texte in chants), origine) if chants else None,
            _partie('sequence', formulaire.chercher('Sequentia')) if self.a_une_sequence(office, formulaire) else None,
            _partie('evangile', formulaire.chercher('Evangelium'), note=True),
        ]
        avec_credo = self.credo(office, formulaire.commun) if not rogations else self.credo_aux_rogations(office)
        parties += [
            Partie('credo', (Ligne('Credo in unum Deum' if avec_credo else '', note='' if avec_credo else 'Ne se dit pas'),)),
            _partie('offertoire', formulaire.chercher('Offertorium')),
            _partie('secrete', formulaire.chercher('Secreta')),
            Partie('preface', (Ligne(note=PREFACES[nom_preface]),)),
        ]
        if propre := self.canon(office):
            parties.append(Partie('canon', (Ligne(note=propre),)))
        parties += [_partie('communion', formulaire.chercher('Communio')),
                    _partie('postcommunion', formulaire.chercher('Postcommunio'))]
        if office.semaine.startswith('Quad') and formulaire.nom.startswith('Tempora/'):  # RG 506
            parties.append(_partie('peuple', formulaire.chercher('Super populum')))
        notes = self._particularites(office, du_temps, bool(lecons and len(lecons.lignes) == 5), avec_gloria)
        if notes:
            parties.append(Partie('notes', tuple(Ligne(note=n) for n in notes)))
        return tuple(p for p in parties if p)

    def _particularites(self, office: Office, passion: bool, cinq_lecons: bool, avec_gloria: bool) -> list[str]:
        notes = []
        if office.des_defunts:
            notes += ['On omet le psaume Júdica me et le Glória Patri de l’introït (RG 425 et 428)',
                      'À la fin : Requiéscant in pace, sans bénédiction (RG 507 et 508)']
        elif passion:
            notes.append('On omet le psaume Júdica me et le Glória Patri de l’introït (RG 425 et 428)')
        if cinq_lecons:
            notes.append('Hors messe conventuelle et ordinations, on peut ne dire que la première leçon (RG 468)')
        if office.semaine == 'Pasc0':
            notes.append('Ite, missa est, avec deux Allelúja (RG 507)')
        return notes

    def messes(self, journee: R.Journee) -> list[Messe]:
        """Les messes du jour : une d'ordinaire, trois à Noël et le jour des défunts, deux le Jeudi saint."""
        jour, office = journee.jour, self.Office(journee.office, journee.jour)
        s, f = office.semaine, office.feria
        if office.triduum and f in (5, 6):
            return [_vendredi_saint() if f == 5 else _vigile_pascale()]
        nom = self.nom(journee.office, jour)
        commun = office.livret.commun if office.sans_propre else None
        multiples = [m for n in (1, 2, 3) if (m := f'{nom}m{n}') in donnees('messes', self.Formulaire.rubriques)]
        titres = {'Sancti/12-25': ('À minuit', 'À l’aurore', 'Du jour'),
                  'Tempora/Quad6-4r': ('Messe chrismale', 'Messe du soir, In Cena Domini')}.get(
                      nom, ('Première messe', 'Deuxième messe', 'Troisième messe'))
        du_jour = self.memoires(journee, office)
        if multiples:
            resultat = []
            for n, (m, titre) in enumerate(zip(multiples, titres), 1):
                formulaire = self.Formulaire(m, jour)
                lignes = []
                if formulaire.parties(m).get('Commemoratio Oratio'):  # sainte Anastasie, à l'aurore
                    lignes = [_commemoraison_inscrite(formulaire, journee)]
                parties = list(self.composer(office, formulaire, lignes))
                parties += self._fin_particuliere(m)
                resultat.append(Messe(f'messe-{n}', titre, tuple(parties)))
            return resultat

        parties = list(self.composer(office, self.Formulaire(nom, jour, commun), du_jour))
        if avant := _avant(journee, s, f):
            parties.insert(0, Partie('avant', (Ligne(note=avant),)))
            fin = ' ; pas de dernier évangile (RG 510)' if (s, f) == ('Quad6', 0) else ''
            parties.append(Partie('notes', (Ligne(note=f'Après la cérémonie, on omet les prières au bas de l’autel (RG 424){fin}'),)))
        resultat = [Messe('messe', 'Messe', tuple(parties))]
        majeures = litanies_majeures(jour.year, avant_1960=self.Formulaire.rubriques != '1960')
        if (jour == majeures or s == 'Pasc5' and f in (1, 2, 3)) and self.procession_permise(office):
            resultat.append(Messe('messe-rogations', 'Messe des Rogations', self.composer(office, self.Formulaire(ROGATIONS, jour), rogations=True),
                                  'Là où se fait la procession ou une supplication (RG 346) ; en violet'))
        return resultat + self.au_choix(journee)

    @staticmethod
    def procession_permise(office: Office) -> bool:
        """RG 341 et 346 : votive de 2e classe, permise si le jour n'est pas de 1re classe."""
        return office.classe > 1

    def au_choix(self, journee: R.Journee) -> list[Messe]:
        """Messes que le célébrant peut dire à la place de celle du jour : aucune en 1960."""
        return []

    def _fin_particuliere(self, nom: str) -> list[Partie]:
        notes = {'Sancti/12-25m3': ['Pas de dernier évangile (RG 510)'],
                 'Tempora/Quad6-4rm2': ['Lavement des pieds après l’évangile, là où il se fait',
                                        'Benedicámus Dómino, sans bénédiction ni dernier évangile (RG 507, 508 et 510)',
                                        'Puis translation du Saint-Sacrement et dépouillement des autels']}.get(nom)
        return [Partie('notes', tuple(Ligne(note=n) for n in notes))] if notes else []


# --- Mise en forme ----------------------------------------------------------------------------

NOMS = {'avant': 'Avant la messe', 'introit': 'Introït', 'gloria': 'Gloria', 'oraison': 'Collecte', 'lecons': 'Leçons',
        'memoires': 'Mémoires', 'epitre': 'Épître', 'chants': 'Chants', 'sequence': 'Séquence', 'evangile': 'Évangile',
        'passion': 'Passion', 'credo': 'Credo', 'offertoire': 'Offertoire', 'secrete': 'Secrète', 'preface': 'Préface',
        'canon': 'Au canon', 'communion': 'Communion', 'postcommunion': 'Postcommunion', 'peuple': 'Sur le peuple',
        'laudes': 'Laudes', 'vepres': 'Vêpres', 'oraisons': 'Oraisons du temps', 'deroulement': 'Ensuite', 'notes': 'À noter',
        'rameaux': 'Bénédiction des rameaux', 'propheties': 'Prophéties'}


def messes(journee: R.Journee) -> list[Messe]:
    return Missel().messes(journee)


def presenter(messes_du_jour: list[Messe]) -> list[dict]:
    """Messes prêtes à afficher, de même forme que les heures : voir Office1960.presenter."""
    resultat = []
    for messe in messes_du_jour:
        blocs: list[dict] = []
        for p in messe.parties:
            lignes = []
            for l in p.lignes:
                champs = {'heading': l.note if p.code in ('memoires', 'oraisons') else '', 'psalm': l.psaume,
                          'note': '' if p.code in ('memoires', 'oraisons') else l.note, 'source': l.origine}
                lignes.append({'text': l.texte} | {k: v for k, v in champs.items() if v})
                if p.code == 'memoires' and not l.texte:
                    lignes[-1]['note'] = 'Au propre du diocèse'
            if blocs and blocs[-1]['name'] == NOMS[p.code]:
                blocs[-1]['lines'] += lignes
            else:
                blocs.append({'name': NOMS[p.code], 'source': p.origine, 'lines': lignes})
        resultat.append({'id': messe.ident, 'name': messe.nom, 'form': messe.forme, 'parts': blocs})
    return resultat
