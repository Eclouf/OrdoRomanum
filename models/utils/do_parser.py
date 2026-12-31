# -*- encoding:utf-8 -*-
"""
    Lecture des fichiers de données de Divinum Officium (DO), sans Perl.

    Un fichier DO est une suite de sections « [Nom] (condition) ». Dans une section, une ligne
    « (sed rubrica 1960) » remplace ou retire des lignes voisines selon la rubrique choisie.
    Les règles suivies sont celles de web/cgi-bin/DivinumOfficium/SetupString.pl.

    Toute condition ou inclusion non reconnue lève ErreurDO : rien n'est ignoré en silence.
"""
import re
from functools import lru_cache, partial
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


# Ce que l'appelant sait du jour : {'anno': 'bissextili', 'tempore': 'Octava Paschæ', 'feria': '7'…}
Contexte = dict[str, str]
_SUJETS = {'rubrica', 'rubricis', 'tempore', 'communi', 'die', 'feria', 'commune', 'votiva', 'officio', 'ad', 'mense',
           'anno', 'dioecesis', 'missa', 'tonus', 'toni'}
_PREDICATS = {'tridentina': 'Trident', 'monastica': 'Monastic', 'innovata': '2020 USA|NewCal',
              'innovatis': '2020 USA|NewCal', 'paschali': 'Paschæ|Ascensionis|Octava Pentecostes',
              'post septuagesimam': 'Septua|Quadra|Passio', 'summorum pontificum': '194[2-9]|195[45]|196',
              'feriali': 'feria|vigilia'}


def condition_vraie(condition: str, version: str, contexte: Optional[Contexte] = None) -> bool:
    """« aut » sépare les choix ; dans un choix, tout doit être vrai, et faux après « nisi »."""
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
            valeur = _terme(terme, version, contexte or {})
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


def _terme(terme: str, version: str, contexte: Contexte) -> Optional[bool]:
    """Vrai ou faux si la version ou le contexte permet de le dire, None sinon."""
    sujet, _, predicat = terme.partition(' ')
    if sujet.lower() not in _SUJETS or not predicat:
        sujet, predicat = 'tempore', terme
    sujet, predicat = sujet.lower(), predicat.lower()
    if (sujet, predicat) == ('ad', 'missam'):
        return contexte.get('ad') == 'missam'
    valeur = version if sujet in ('rubrica', 'rubricis', 'communi') else contexte.get(sujet)
    if valeur is None:
        return None
    return bool(re.search(_PREDICATS.get(predicat, predicat), valeur, re.I))


def appliquer_conditions(lignes: list[str], version: str, contexte: Optional[Contexte] = None) -> list[str]:
    """Traduction de process_conditional_lines (SetupString.pl)."""
    sortie: list[str] = []
    pile = [(_OUI, _NID)]
    reperes = [-1]
    for ligne in lignes:
        if m := _LIGNE_CONDITION.match(ligne):
            mot, texte, portee = (m[1] or '').lower(), m[2], (m[3] or '').lower()
            ligne = m[4]
            force = _POIDS.get(mot, 0)
            vrai = condition_vraie(texte, version, contexte)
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


# --- Inclusions -------------------------------------------------------------------------------

_INCLUSION = re.compile(r'\s*@([^\n:]+?)?(?::([^\n:]+?))?\s*(?::(.*))?')
_COUPE = re.compile(r's/([^/]*)/([^/]*)/([gism]*)|(!?)(\d+)(?:-(\d+))?')


def commun_pascal(nom: str) -> str:
    """Commune/C2-1 -> Commune/C2p-1 : communs des Apôtres et des Martyrs au temps pascal."""
    return re.sub(r'(C[123][abcd]*)(?![abcdp\d])', r'\1p', nom)


def _remplacer(par: str, m: re.Match) -> str:
    """Remplacement à la manière de Perl : $1, $&, \\l et \\u devant un groupe pour changer sa première lettre."""
    def groupe(g: re.Match) -> str:
        texte = m[int(g[2])] or '' if g[2] else m[0]
        return texte.lower() if g[1] == 'L' else {'l': texte[:1].lower(), 'u': texte[:1].upper()}.get(g[1], texte[:1]) + texte[1:]
    return re.sub(r'(?:\\([luL]))?(?:\$|\\(?=\d))(?:(\d)|&)', groupe, par)


def couper(lignes: list[str], coupes: str) -> list[str]:
    """Remplacements « s/a/b/ » et choix de lignes « 2-4 », « !3 », à la manière de Perl."""
    texte = '\n'.join(lignes) + '\n'
    for m in _COUPE.finditer(coupes):
        if m[5]:
            debut, fin = int(m[5]) - 1, int(m[6] or m[5])
            toutes = texte.rstrip('\n').split('\n')
            texte = '\n'.join(toutes[:debut] + toutes[fin:] if m[4] else toutes[debut:fin]) + '\n'
        else:
            options = sum(getattr(re, o.upper()) for o in set(m[3]) - {'g'})
            texte = re.sub(m[1], partial(_remplacer, m[2]), texte, count=0 if 'g' in m[3] else 1, flags=options)
    return texte.rstrip('\n').split('\n')


# --- Fichiers ---------------------------------------------------------------------------------

def _mots(titre: str) -> set[str]:
    return {m for m in re.findall(r'\w+', titre.lower()) if len(m) > 2}


class DepotDO:
    """Copie locale du dépôt DO : fichiers de l'office."""
    commun_pascal_inclus = True  # au temps pascal, une inclusion d'un commun prend celui de ce temps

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
                       contexte: Optional[Contexte] = None) -> Optional[list[str]]:
        """Section écrite dans ce fichier même ; la dernière dont la condition est vraie l'emporte."""
        trouvee = None
        for titre, condition, lignes in self._sections(langue, nom):
            if titre == section and (condition is None or condition_vraie(condition, version, contexte)):
                trouvee = lignes
        return None if trouvee is None else appliquer_conditions(trouvee, version, contexte)

    def fichiers_inclus(self, langue: str, nom: str, version: str, contexte: Optional[Contexte] = None) -> list[str]:
        """Fichiers dont celui-ci hérite en entier : lignes « @Dossier/Nom » du préambule."""
        inclus = []
        for ligne in self.section_propre(langue, nom, '', version, contexte) or []:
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

    def texte(self, nom: str, section: str, version: str, contexte: Contexte, niveau: int = 0) -> Optional[list[str]]:
        """Toutes les lignes d'une section latine, inclusions « @Fichier:Section:coupes » remplacées par leur texte."""
        if niveau > 8:
            raise ErreurDO(f'Latin/{nom} [{section}] : inclusions trop profondes')
        lignes = self.section_propre('Latin', nom, section, version, contexte)
        if lignes is None:
            for inclus in self.fichiers_inclus('Latin', nom, version, contexte):
                if (texte := self.texte(inclus, section, version, contexte, niveau + 1)) is not None:
                    return texte
            return None
        resultat = []
        for ligne in lignes:
            if not (m := _INCLUSION.fullmatch(ligne)):
                resultat.append(ligne)
                continue
            fichier, titre, coupes = m[1] or nom, m[2] or section, m[3]
            if m[1] and self.commun_pascal_inclus and re.search(_PREDICATS['paschali'], contexte.get('tempore', '')) \
                    and not re.search('C[123]', nom) and not re.search('Hymnus|Oratio|Lectio|Versum', section):
                fichier = commun_pascal(fichier)
            texte = self.texte(fichier, titre, version, contexte, niveau + 1)
            if texte is None:
                raise ErreurDO(f'Latin/{nom} [{section}] : {fichier} [{titre}] introuvable')
            resultat += couper(texte, coupes) if coupes else texte
        while resultat and not resultat[-1].strip():
            resultat.pop()
        return resultat

    def noms_des_sections(self, nom: str, version: str, contexte: Contexte) -> list[str]:
        noms = [s for s, _, _ in self._sections('Latin', nom) if s]
        for inclus in self.fichiers_inclus('Latin', nom, version, contexte):
            noms += self.noms_des_sections(inclus, version, contexte)
        return list(dict.fromkeys(noms))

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
        nom, contexte = f'Martyrologium/{jour}', {'anno': annee}
        titre = self.section_propre('Francais', nom, 'Titulus', version, contexte)
        eloges, manquants = [], []
        for ligne in self.section_propre('Latin', nom, 'Martyrologium', version, contexte) or []:
            if not ligne.strip():
                continue
            m = re.fullmatch(r'@(?:(Martyrologium/\d\d-\d\d))?:(\S+)\s*', ligne)
            if not m:
                raise ErreurDO(f'Latin/{nom} : éloge non reconnu : {ligne}')
            source, cle = m[1] or nom, m[2]
            for _ in range(2):
                lignes = [l.strip() for l in self.section_propre('Francais', source, cle, version, contexte) or []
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


class DepotDesMesses(DepotDO):
    """Fichiers de la messe ; les communs, et ce que la messe n'a pas en propre, sont avec l'office."""
    commun_pascal_inclus = False

    def _chemin(self, langue: str, nom: str) -> Path:
        propre = self.www / 'missa' / langue / f'{nom}.txt'
        return propre if not re.search(r'C\d', nom) and propre.is_file() else super()._chemin(langue, nom)
