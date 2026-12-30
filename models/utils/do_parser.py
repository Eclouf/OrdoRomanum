# -*- encoding:utf-8 -*-
"""
    Lecture des fichiers de données de Divinum Officium (DO), sans Perl.

    Un fichier DO est une suite de sections « [Nom] (condition) ». Dans une section, une ligne
    « (sed rubrica 1960) » remplace ou retire des lignes voisines selon la rubrique choisie.
    Les règles suivies sont celles de web/cgi-bin/DivinumOfficium/SetupString.pl.

    Toute condition ou inclusion non reconnue lève ErreurDO : rien n'est ignoré en silence.
"""
import re
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, Optional


class ErreurDO(ValueError):
    pass


class Version(NamedTuple):
    nom: str                # nom complet dans DO, sur lequel portent les conditions
    calendrier: str         # Tabulae/Kalendaria/<calendrier>.txt
    transferts: str         # marque de la version dans Tabulae/Transfer et Tabulae/Tempora
    base: str               # version dont le calendrier hérite
    base_transferts: str


# --- Conditions -------------------------------------------------------------------------------

_POIDS = {'sed': 1, 'vero': 1, 'atque': 2, 'attamen': 3, 'si': 0, 'deinde': 1}
_PORTEE_ARRIERE = {'sed', 'vero', 'atque', 'attamen'}
_PORTEE = (r'(?:\bloco\s+(?:hu[ij]us\s+versus|horum\s+versuum)\b)?\s*'
           r'(?:\b(?:(?:dicitur|dicuntur)(?:\s+semper)?'
           r'|(?:h[io]c?\s+versus\s+)?omittitur|(?:(?:hæc|haec|hi)\s+versus\s+)?omittuntur)\b)?')
_CONDITION = r'\(\s*((?:' + '|'.join(_POIDS) + r')\b)*(.*?)(' + _PORTEE + r')?\s*\)'
_LIGNE_CONDITION = re.compile(r'^\s*' + _CONDITION + r'\s*(.*)$', re.I)
_ENTETE = re.compile(r'^\[([\w #,:-]+)\](?:\s*' + _CONDITION + ')?', re.I)
_LIGNE_VIDE = re.compile(r'^\s*_?\s*$')

_NULLE, _LIGNE, _BLOC, _NID = range(4)
_NON, _OUI, _FACTICE = range(3)


def condition_vraie(condition: str, version: str, annee: Optional[str] = None) -> bool:
    """
    « aut » sépare les choix ; dans un choix, tout doit être vrai, et faux après « nisi ».
    annee : 'communi' ou 'bissextili' si l'appelant la connaît.
    """
    condition = condition.strip()
    if not condition:
        return True
    inconnus = []
    for choix in re.split(r'\baut\b', condition):
        negation, valeurs = False, []
        for terme in re.split(r'\b(et|nisi)\b', choix):
            terme = ' '.join(terme.split())
            if terme == 'nisi':
                negation = True
            if terme in ('', 'et', 'nisi'):  # vide quand la condition commence par « nisi »
                continue
            valeur = _terme(terme, version, annee)
            valeurs.append(None if valeur is None else valeur != negation)
        if False in valeurs:
            continue
        if None not in valeurs:
            return True
        inconnus.append(choix.strip())
    if inconnus:
        # Le résultat dépend d'autre chose que de la rubrique (jour, saison, année…)
        raise ErreurDO(f'condition non reconnue : « {condition} »')
    return False


def _terme(terme: str, version: str, annee: Optional[str]) -> Optional[bool]:
    """Vrai ou faux pour une condition de rubrique (ou d'année, si elle est connue), None pour toute autre."""
    sujet, _, predicat = terme.partition(' ')
    if sujet.lower() == 'anno' and annee:
        return predicat.lower() == annee
    if terme.lower() == 'ad missam':
        return False  # seules les données de l'office sont lues
    if sujet.lower() == 'communi' and predicat.lower() == 'summorum pontificum':
        return bool(re.search(r'194[2-9]|195[45]|196', version))
    if sujet.lower() not in ('rubrica', 'rubricis') or not predicat:
        return None
    motif = {'tridentina': 'Trident', 'monastica': 'Monastic', 'innovata': '2020 USA|NewCal'}.get(
        predicat.lower(), predicat)
    return bool(re.search(motif, version, re.I))


def appliquer_conditions(lignes: list[str], version: str, annee: Optional[str] = None) -> list[str]:
    """Traduction de process_conditional_lines (SetupString.pl)."""
    sortie: list[str] = []
    pile = [(_OUI, _NID)]
    reperes = [-1]
    for ligne in lignes:
        if m := _LIGNE_CONDITION.match(ligne):
            mot, texte, portee = (m[1] or '').lower(), m[2], (m[3] or '').lower()
            ligne = m[4]
            force = _POIDS.get(mot, 0)
            vrai = condition_vraie(texte, version, annee)
            if re.search('versuum|omittuntur', portee):
                arriere = _NID
            elif re.search('versus|omittitur', portee):
                arriere = _BLOC
            else:
                arriere = _LIGNE if mot in _PORTEE_ARRIERE and 'semper' not in portee else _NULLE
            if 'omitt' in portee:
                avant = _NULLE
            elif 'dicuntur' in portee:
                avant = _BLOC if arriere == _BLOC else _NID
            else:
                avant = _BLOC if arriere in (_BLOC, _NID) else _LIGNE

            if pile[-1][0] == _OUI or force >= len(reperes) - 1:
                if force >= len(reperes) - 1:
                    pile = []
                elif force >= len(reperes) - len(pile):
                    del pile[len(reperes) - 1 - force:]
                if vrai:
                    borne = reperes[force] if len(reperes) - 1 >= force else -1
                    if arriere == _LIGNE:
                        if len(sortie) - 1 > borne:
                            sortie.pop()
                    elif arriere == _BLOC:
                        while len(sortie) - 1 > borne and not _LIGNE_VIDE.match(sortie[-1]):
                            sortie.pop()
                        while len(sortie) - 1 > borne and _LIGNE_VIDE.match(sortie[-1]):
                            sortie.pop()
                    elif arriere == _NID:
                        del sortie[borne + 1:]
                if avant == _NULLE:
                    avant, vrai = _NID, True
                if vrai:
                    reperes += [-1] * (force + 1 - len(reperes))
                    reperes[:force + 1] = [len(sortie) - 1] * (force + 1)
                while force < len(reperes) - len(pile) - 1:
                    pile.append((_FACTICE, avant))
                pile.append((_OUI if vrai else _NON, avant))
            if not ligne:
                continue

        ligne = ligne.removeprefix('~')
        if pile[-1][0] == _OUI:
            sortie.append(ligne)
        while pile[-1][1] == _LIGNE or (pile[-1][1] == _BLOC and _LIGNE_VIDE.match(ligne)):
            pile.pop()
            while pile and pile[-1][0] == _FACTICE:
                pile.pop()
            if not pile:
                pile.append((_OUI, _NID))
    return sortie


# --- Fichiers ---------------------------------------------------------------------------------

def _mots(titre: str) -> set[str]:
    return {m for m in re.findall(r'\w+', titre.lower()) if len(m) > 2}


class DepotDO:
    """Copie locale du dépôt DO."""

    def __init__(self, racine: str | Path) -> None:
        self.www = Path(racine) / 'web' / 'www'
        self.tables = self.www / 'Tabulae'
        if not self.tables.is_dir():
            raise ErreurDO(f'{racine} : ce dossier ne contient pas web/www/Tabulae')
        self.versions = {}
        for ligne in self.lire(self.tables / 'data.txt')[1:]:
            if ligne and not ligne.startswith('#'):
                nom, calendrier, transferts, _, *bases = [c.strip() for c in ligne.split(',')]
                base, base_transferts, *_ = bases + ['', '']
                self.versions[nom] = Version(nom, calendrier, transferts, base, base_transferts)

    @staticmethod
    @lru_cache(maxsize=None)
    def lire(chemin: Path) -> list[str]:
        return chemin.read_text(encoding='utf-8-sig').splitlines()

    def _chemin(self, langue: str, nom: str) -> Path:
        return self.www / 'horas' / langue / f'{nom}.txt'

    def existe(self, nom: str, langue: str = 'Latin') -> bool:
        return self._chemin(langue, nom).is_file()

    @lru_cache(maxsize=None)
    def _sections(self, langue: str, nom: str) -> list[tuple[str, Optional[str], list[str]]]:
        """Sections dans l'ordre du fichier : (nom, condition, lignes). La première est le préambule."""
        sections = [('', None, [])]
        if self.existe(nom, langue):
            for ligne in self.lire(self._chemin(langue, nom)):
                if ligne.startswith('[') and (m := _ENTETE.match(ligne)):
                    sections.append((m[1], m[3], []))
                else:
                    sections[-1][2].append(ligne)
        return sections

    def section_propre(self, langue: str, nom: str, section: str, version: str,
                       annee: Optional[str] = None) -> Optional[list[str]]:
        """Section écrite dans ce fichier même ; la dernière dont la condition est vraie l'emporte."""
        trouvee = None
        for titre, condition, lignes in self._sections(langue, nom):
            if titre == section and (condition is None or condition_vraie(condition, version, annee)):
                trouvee = lignes
        return None if trouvee is None else appliquer_conditions(trouvee, version, annee)

    def fichiers_inclus(self, langue: str, nom: str, version: str) -> list[str]:
        """Fichiers dont celui-ci hérite en entier : lignes « @Dossier/Nom » du préambule."""
        inclus = []
        for ligne in self.section_propre(langue, nom, '', version) or []:
            if ligne.strip():
                m = re.fullmatch(r'\s*@([^\s:]+)\s*', ligne)
                if not m:
                    raise ErreurDO(f'{langue}/{nom} : préambule non reconnu : {ligne}')
                inclus.append(m[1])
        return inclus

    def section(self, nom: str, section: str, version: str, langue: str = 'Latin') -> tuple[Optional[str], str]:
        """
        Première ligne utile d'une section, en suivant les inclusions, et le fichier où elle est écrite.
        """
        for _ in range(8):
            lignes = self.section_propre(langue, nom, section, version)
            texte = next((l.strip() for l in lignes or [] if l.strip()), None)
            if texte is None:
                for inclus in self.fichiers_inclus(langue, nom, version):
                    texte, source = self.section(inclus, section, version, langue)
                    if texte is not None:
                        return texte, source
                return None, nom
            if not texte.startswith('@'):
                return texte, nom
            m = re.fullmatch(r'@([^\s:]*)(?::([^:]+))?', texte)
            if not m:
                raise ErreurDO(f'{langue}/{nom} [{section}] : inclusion non reconnue : {texte}')
            nom, section = m[1] or nom, m[2] or section
        raise ErreurDO(f'{langue}/{nom} [{section}] : inclusions trop profondes')

    # --- Tables -------------------------------------------------------------------------------

    def _table(self, chemin: Path, marque: Optional[str] = None) -> list[tuple[str, str]]:
        """Lignes « clé=valeur;;versions » ; sans versions, la ligne vaut pour toutes."""
        lignes = []
        for ligne in self.lire(chemin):
            if '=' in ligne and not ligne.startswith('#'):
                contenu, _, versions = ligne.partition(';;')
                if marque is None or not versions.strip() or marque in versions.split():
                    cle, _, valeur = contenu.partition('=')
                    lignes.append((cle.strip(), valeur.strip()))
        return lignes

    def _heritage(self, nom: str, champ: str) -> list[Version]:
        """La version et celles dont elle hérite, de la plus ancienne à la plus récente."""
        chaine = []
        while nom:
            chaine.insert(0, self.versions[nom])
            nom = getattr(self.versions[nom], champ)
        return chaine

    def calendrier(self, nom: str) -> dict[str, list[str]]:
        """MM-JJ -> fichiers du sanctoral : l'office du jour, puis les commémoraisons."""
        jours: dict[str, list[str]] = {}
        for version in self._heritage(nom, 'base'):
            for jour, valeur in self._table(self.tables / 'Kalendaria' / f'{version.calendrier}.txt'):
                jours[jour] = [f for f in valeur.split('=')[0].strip().split('~') if f]
        return {j: [f'Sancti/{f}' for f in fichiers] for j, fichiers in sorted(jours.items())
                if fichiers and fichiers[0] != 'XXXXX'}

    def temporal_permanent(self, nom: str) -> dict[str, str]:
        """Fiches du temporal remplacées par une autre dans cette version (XXXXX : supprimée)."""
        remplacements: dict[str, str] = {}
        for version in self._heritage(nom, 'base_transferts'):
            remplacements.update(self._table(self.tables / 'Tempora' / 'Generale.txt', version.transferts))
        return remplacements

    def fichiers_transferes(self, nom: str) -> set[str]:
        """Fichiers du sanctoral placés par les tables de transfert annuelles."""
        fichiers = set()
        for version in self._heritage(nom, 'base_transferts'):
            for table in sorted((self.tables / 'Transfer').glob('*.txt')):
                for cle, valeur in self._table(table, version.transferts):
                    if re.fullmatch(r'\d\d-\d\d', cle):
                        # Écarter les renvois au temporal et les places vides (X-X, XX-XX, X/X)
                        fichiers |= {f'Sancti/{f}' for f in valeur.split('~')
                                     if f and not re.match('Tempora/|X', f)}
        return {f.replace('Sancti/../', '') for f in fichiers}

    # --- Fiches -------------------------------------------------------------------------------

    def fiche(self, nom: str, version: str) -> dict:
        """Titre, rang et origine d'un office. Le rang se lit toujours dans le fichier latin."""
        rang, source_rang = self.section(nom, 'Rank', version)
        if rang is None:
            raise ErreurDO(f'Latin/{nom} : pas de rang')
        titre_rang, texte_rang, valeur, commun = ([c.strip() for c in rang.split(';;')] + ['', '', ''])[:4]
        titre, source_titre = self.section(nom, 'Officium', version)
        if titre is None:  # ancienne forme : le titre est en tête du rang
            titre, source_titre = titre_rang, source_rang
        # Le titre français n'est pris que dans le fichier qui porte le titre latin
        francais, source_fr = self.section(source_titre, 'Officium', version, 'Francais')
        if francais is None:
            francais, source_fr = self.section(source_titre, 'Rank', version, 'Francais')
            francais = francais.split(';;')[0].strip() or None if francais else None
        if francais and _mots(francais) <= _mots(titre):  # resté en latin dans le fichier français
            francais = None
        return {
            'source': nom,
            'titre': francais,
            'titre_latin': titre,
            'rang': texte_rang,
            'valeur': float(valeur),
            'commun': commun or None,
            'fichiers': sorted({f'Latin/{source_rang}', f'Latin/{source_titre}'}
                               | ({f'Francais/{source_fr}'} if francais else set())),
        }

    def martyrologe(self, jour: str, version: str, annee: str = 'communi') -> dict:
        """Martyrologe français du jour MM-JJ. L'ordre et le choix des éloges viennent du latin."""
        nom = f'Martyrologium/{jour}'
        titre = self.section_propre('Francais', nom, 'Titulus', version, annee)
        eloges, manquants = [], []
        for ligne in self.section_propre('Latin', nom, 'Martyrologium', version, annee) or []:
            if not ligne.strip():
                continue
            m = re.fullmatch(r'@(?:(Martyrologium/\d\d-\d\d))?:(\S+)\s*', ligne)
            if not m:
                raise ErreurDO(f'Latin/{nom} : éloge non reconnu : {ligne}')
            source, cle = m[1] or nom, m[2]
            for _ in range(2):
                lignes = [l.strip() for l in self.section_propre('Francais', source, cle, version, annee) or []
                          if l.strip()]
                renvoi = re.fullmatch(r'@(Martyrologium/\d\d-\d\d):(\S+)', lignes[0]) if len(lignes) == 1 else None
                if not renvoi or renvoi[1] == nom:
                    break
                source, cle = renvoi[1], renvoi[2]
            if not lignes:
                manquants.append(cle)
            elif len(lignes) == 1 and lignes[0].startswith('@'):
                continue  # éloge déjà contenu dans un autre
            else:
                eloges += [l for l in lignes if l != '_']  # « _ » : filet de séparation
        return {'titre': [l.strip() for l in titre or [] if l.strip()], 'texte': eloges, 'manquants': manquants}
