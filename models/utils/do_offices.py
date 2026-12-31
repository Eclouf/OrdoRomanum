# -*- encoding:utf-8 -*-
"""
    Parties d'un office de Divinum Officium, réduites à ce que dit un ordo : premiers mots, psaumes, références.

    Une partie est, selon sa section :
        antiennes et psautier   liste de [premiers mots, psaumes], « 118(1-16) » pour une division ; versets : [« V. … », '']
        leçon, capitule         {'ref': 'Rom 2:1-4', 'titre': …, 'homelie': …, 'debut': premiers mots}
        [Rule]                  texte entier
        toute autre             premiers mots
"""
import re
from typing import Optional

from models.utils.do_parser import Contexte, DepotDO

_GARDEES = re.compile(
    r"Rule|Name|Invit|Hymnus1? (?:Matutinum|Laudes|Vespera|Vespera 3)|Ant (?:Matutinum|Laudes|Vespera|Vespera 3|Prima|Tertia"
    r"|Sexta|Nona|Completorium|Matutinum \d+|[123])|Psalmi Matutinum|Nocturn [123] Versum"
    r"|Lectio(?:[1-9]|94| M\d\d| Prima)(?: in \d loco)?|Responsory[1-9](?: 1960)?|Capitulum (?:Laudes|Sexta|Nona|Vespera|Vespera 1)"
    r"|Versum (?:[123]|Prima|Tertia|Sexta|Nona)|Responsory Breve (?:Tertia|Sexta|Nona)|Oratio(?:W| [123])?")
# Avant 1955 : la neuvième leçon d'un saint dont on ne fait que mémoire
_GARDEES_AVANT_1955 = re.compile(r"Lectio93|Lectio Vigilia")
_REFERENCE = re.compile(r'!\s*((?:[1-4]\.? )?[A-Z][\w.]+ \d+[:;,].*)')
_EVANGILE = re.compile(r'(?:Matt|Marc|Luc|Joann?)\w*\.? \d')


def premiers_mots(texte: str, mots: int = 5) -> str:
    """Jusqu'à l'astérisque de l'intonation, ou trois mots si elle n'en a qu'un ; sans astérisque, les premiers mots."""
    texte = re.sub(r'\{:.*?:\}|[~+†‡^]|/:.*?:/|\(.*?\)', ' ', texte)
    texte = re.sub(r'^\s*(?:v\.|r\.|R\.br\.|R\.|Ant\.)\s*', '', texte)
    tete, asterisque, _ = texte.partition('*')
    intonation = len(tete.split())
    n = mots if not asterisque or not intonation else 3 if intonation == 1 else intonation
    choisis = texte.replace('*', ' ').split()
    debut = ' '.join(choisis[:n])
    # Une phrase courte finit avant : « Lætáre. Al. »
    return re.sub(r'[\s,.;:!?«»]+$', '', debut)


def _antienne(ligne: str) -> list[str]:
    texte, _, psaumes = ligne.partition(';;')
    if re.fullmatch(r"\s*\d[\d\s,()'\[\]a-z-]*", ligne):  # psaumes d'une petite heure, seuls sur leur ligne
        return ['', re.sub(r"['\s]", '', ligne)]
    if re.match(r'\s*[VR]\.', texte):
        return ['V. ' + premiers_mots(texte.split('.', 1)[1], 7), '']
    texte = texte.rpartition('=')[2]
    return [premiers_mots(texte) if texte.strip() else '', re.sub(r"['\s_]", '', psaumes)]


def _lecon(lignes: list[str]) -> dict:
    """Titre avant la référence ; pour un évangile, l'auteur de l'homélie et le début de celle-ci."""
    partie: dict = {}
    lignes = [l.strip() for l in lignes if l.strip() and l.strip()[0] not in '$&(']
    refs = []
    homelie = False
    for ligne in lignes:
        if ligne == '_':
            homelie = bool(refs and _EVANGILE.match(refs[0])) and 'homelie' not in partie
        elif ligne.startswith(('R. ', 'V. ', '* ')) and 'debut' in partie:
            break  # répons à la suite de la leçon
        elif ligne.startswith('!'):
            m = _REFERENCE.match(ligne)
            if m and 'homelie' not in partie:  # ensuite c'est la source de l'homélie
                refs.append(m[1].strip())
        elif homelie:
            partie['homelie'], homelie = ligne.rstrip('.'), False
            partie.pop('debut', None)
        elif re.match(r'(?:De |Ex |Incipit |L[ée]ctio |Serm|Homil|Tract|Epístola|Prophet|Inc[ií]piunt|Sequitur|Commentári)', ligne) \
                and len(ligne) < 130 and 'debut' not in partie and 'titre' not in partie and not re.match(r'\d', ligne):
            partie['titre'] = ligne.rstrip('.')
        elif 'debut' not in partie:
            partie['debut'] = premiers_mots(re.sub(r'^\d+\w?\s*', '', ligne).replace('(', '').replace(')', ''))
    if refs:
        partie['ref'] = '; '.join(dict.fromkeys(refs))
    return partie


def _psaumes(lignes: list[str]) -> list[str]:
    """« &psalm(37,1,11) » -> « 37(1-11) » ; sans les cantiques évangéliques (231 à 233)"""
    trouves = re.findall(r"&psalm\((\d+)(?:, ?(\d+\w?), ?(\d+\w?))?\)", '\n'.join(lignes))
    return [f'{n}({a}-{b})' if a else n for n, a, b in trouves if not 231 <= int(n) <= 233]


def reduire(section: str, lignes: list[str]):
    lignes = [l for l in lignes if l.strip()]
    if not lignes:
        return None
    if section == 'Rule':
        return '; '.join(l.strip().rstrip(';') for l in lignes)
    if section == 'Name':
        return '\n'.join(l.strip() for l in lignes)
    if section.startswith(('Lectio', 'Capitulum')):
        return _lecon(lignes)
    if section.startswith('Special '):
        return _psaumes(lignes)
    if section == 'Psalmi Matutinum':
        return ' '.join(lignes).split()
    if section.startswith('Ant ') and not re.fullmatch(r'Ant \d', section):
        return [_antienne(l) for l in lignes if not l.startswith(('$', '&', '!', '_'))]
    if section.startswith(('Versum', 'Nocturn')):
        return premiers_mots(re.sub(r'^[VR]\.(?:br\.)?', '', lignes[0].strip()), 7)
    # Ni rubrique, ni ce qui précède l'oraison au Triduum (« Christus factus est »)
    textes = [l for l in lignes if l.strip()[0] not in '!$&_#' and not re.fullmatch(r'\s*/:.*:/\s*', l)]
    if section.startswith('Oratio'):
        textes = [t for t in textes if 'Christus factus est pro nobis' not in t] or ['']
        return ' '.join(re.sub(r'^v\.\s*', '', textes[0]).replace('*', '').split()[:12])  # « N. » reste à remplacer
    return premiers_mots(textes[0].split(';;')[0], 8 if section == 'Invit' else 5) if textes else ''


def psautier(depot: DepotDO, nom: str, version: str, contexte: Contexte) -> dict:
    """Psalterium/Psalmi/… : chaque section est une suite d'antiennes ; Psalterium/Special/… : selon le nom."""
    resultat = {}
    for section in depot.noms_des_sections(nom, version, contexte):
        lignes = [l for l in depot.texte(nom, section, version, contexte) or [] if l.strip()]
        if not lignes or re.search(r'Monastic|Cist|Trid|OP|M(?:_| |$)|_$|Daya|Daym', section):
            continue
        if '/Psalmi/' in nom:
            resultat[section] = [_antienne(l) for l in lignes]
        elif re.search(r'Hymnus|Versum|Ant|Responsory|Preces', section):
            resultat[section] = reduire(('Versum ' if 'Versum' in section else '') + section, lignes)
        elif section == 'Invit':  # une par jour
            resultat[section] = [premiers_mots(l.partition('=')[2] or l, 8) for l in lignes]
        elif section.startswith('Invit'):
            resultat[section] = premiers_mots(lignes[0].partition('=')[2] or lignes[0], 8)
        elif lignes[0].startswith('!'):
            resultat[section] = _lecon(lignes)
    return resultat


def _avant_1955(version: str) -> bool:
    return not re.search('1955|1960', version)


def parties(depot: DepotDO, nom: str, version: str, contexte: Contexte) -> dict:
    resultat = {}
    for section in depot.noms_des_sections(nom, version, contexte):
        if _GARDEES.fullmatch(section) or section.startswith('Special ') \
                or _avant_1955(version) and _GARDEES_AVANT_1955.fullmatch(section):
            lignes = depot.texte(nom, section, version, contexte)
            if lignes and (partie := reduire(section, lignes)):
                resultat[section] = partie
    return resultat


def dimanche_commemore(depot: DepotDO, nom: str, version: str, contexte: Contexte) -> dict:
    """Le dimanche qu'une fête remplace toujours n'a pas de fichier : ses parties sont dans les mémoires de la fête."""
    resultat = {'Lectio7': _lecon([l for l in depot.texte(nom, 'Lectio9', version, contexte) or []
                                   if not l.startswith('!Commemoratio')])}
    for n in (1, 2, 3):
        lignes = [l.strip() for l in depot.texte(nom, f'Commemoratio {n}', version, contexte) or []]
        for section, debut in ((f'Ant {n}', 'Ant. '), (f'Versum {n}', 'V. ')):
            resultat[section] = reduire(section, [next(l for l in lignes if l.startswith(debut)).removeprefix('Ant. ')])
        resultat['Oratio'] = reduire('Oratio', lignes[lignes.index('$Oremus') + 1:])
    return resultat


def suffrages(depot: DepotDO, version: str, contexte: Contexte) -> dict:
    """Suffrage des saints, et mémoire de la croix au temps pascal : [antienne, verset, oraison]"""
    resultat = {}
    for section in ('Suffragium Divino', 'Suffragium Divino1', 'Suffragium Paschale'):
        lignes = [l.strip() for l in depot.texte('Psalterium/Special/Major Special', section, version, contexte) or []]
        resultat[section] = [reduire(nom, [next(l for l in lignes if l.startswith(debut)).removeprefix('Ant. ')])
                             for nom, debut in (('Ant 1', 'Ant. '), ('Versum 1', 'V. '))] \
            + [reduire('Oratio', lignes[lignes.index('$Oremus') + 1:])]
    return resultat


def lien(depot: DepotDO, nom: str, version: str) -> Optional[list[str]]:
    """« ex Sancti/12-25 » -> ['ex', 'Sancti/12-25'] ; « vide C2-1 » -> ['vide', 'Commune/C2-1']"""
    rang = depot.section(nom, 'Rank', version)[0] or ''
    m = re.search(r'\b(ex|vide)\s+(\S+)', rang.split(';;')[3] if rang.count(';;') >= 3 else '')
    if not m:
        return None
    fichier = m[2].rstrip(';')
    if '/' not in fichier:
        fichier = ('Commune/' if re.match(r'C\d', fichier) else 'Tempora/') + fichier
    return [m[1], fichier]
