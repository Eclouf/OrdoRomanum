# -*- encoding:utf-8 -*-
"""
    Parties d'une messe de Divinum Officium, réduites à ce que dit un ordo : premiers mots et références.

    Une partie est, selon sa section :
        Introitus, Offertorium, Communio, Sequentia, oraisons    premiers mots
        Lectio, Evangelium, LectioL1…                            référence
        Graduale, GradualeP, GradualeF, Tractus, GradualeL1…     liste de [genre, premiers mots], graduel, alleluia ou trait
        Rule                                                     texte entier
"""
import re

from models.utils.do_offices import premiers_mots
from models.utils.do_parser import Contexte, DepotDO

_ORAISON = r'(?:Oratio|Secreta|Postcommunio)'
_GARDEES = re.compile(
    rf'Rule|Name|Introitus|Offertorium|Communio|Sequentia|Graduale[PF]?|Tractus|Lectio|Evangelium|Super populum'
    rf'|(?:Commemoratio )?{_ORAISON}(?: Pauli| Petri)?|(?:Lectio|Graduale|Oratio)L\d')
_ORAISONS = re.compile(rf'(?:Commemoratio )?{_ORAISON}(?: Pauli| Petri|L\d)?|Super populum')


def _chants(lignes: list[str]) -> list[list[str]]:
    """
    Graduel, versets de l'Allelúja et trait, chacun par ses premiers mots. Sans graduel, il y a deux Allelúja.
    [Tractus] donne le trait, précédé ou non du graduel : le mot « Tractus » les sépare, ou bien la référence du trait.
    """
    resultat: list[list[str]] = []
    titres = any(re.match(r'\s*!+\s*Tractus', l) for l in lignes)
    genre = 'graduel'  # genre du prochain texte, None dans la suite d'un chant
    for ligne in lignes:
        ligne = re.sub(r'\((?!Allel).*?\)', '', ligne).strip()
        dernier = resultat[-1][0] if resultat else ''
        if re.match(r'!+\s*Tractus', ligne):
            genre = 'trait'
        elif ligne.startswith('!') and genre != 'alleluia' and dernier in ('graduel', 'suite') and not titres:
            genre = 'suite'  # le trait, ou le verset du graduel : voir parties()
        elif ligne.startswith('!') and dernier == 'alleluia' and resultat[0][0] == 'alleluia':
            genre = 'alleluia'
        if not ligne or ligne[0] in '!$&_#':
            continue
        texte = re.sub(r'^(?:[VvRr]\.|Ant\.)\s*', '', ligne)
        if re.match(r'\(?Allel[úu][ji]a\b', texte, re.I):
            # « Allelúja, allelúja. » seul, ou devant son verset sur la même ligne
            texte = re.sub(r'^\(?(?:Allel[úu][ji]a[\s.,:]*\)?\s*)+(?:[VvRr]\.\s*)?', '', texte, flags=re.I)
            genre = 'alleluia'
        if genre and texte:
            resultat.append([genre, premiers_mots(texte)])
            genre = None
        if re.search(r'Allel[úu][ji]a[.,]? (?:allel[úu][ji]a[.,]? ?)+\W*$', ligne, re.I) \
                or resultat and resultat[0][0] == 'alleluia' and re.search(r'Allel[úu][ji]a\W*$', ligne, re.I):
            genre = 'alleluia'
    return resultat


def reduire(section: str, lignes: list[str]):
    lignes = [l for l in lignes if l.strip()]
    if not lignes:
        return None
    if section == 'Rule':
        return '; '.join(l.strip().rstrip(';') for l in lignes)
    if section == 'Name':
        return '\n'.join(l.strip() for l in lignes)
    if section.startswith(('Lectio', 'Evangelium')):
        return '; '.join(l.strip().lstrip('! ').rstrip('. ') for l in lignes if re.match(r'\s*![^!]*\d', l))
    if section.startswith(('Graduale', 'Tractus')):
        return _chants(lignes)
    textes = [l for l in lignes if l.strip()[0] not in '!$&_#' and not re.fullmatch(r'\s*/:.*:/\s*', l)
              and not re.match(r'\s*(?:[Vv]\.\s*)?(?:Or[ée]mus|Humili[áa]te c[áa]pita)', l)]
    if not textes:
        return None
    if _ORAISONS.fullmatch(section):
        texte = re.sub(r'^[Vv]\.\s*', '', textes[0]).replace('*', '').replace('N.p', 'N.')     # « N.p » : le nom du Pape
        return ' '.join(texte.split()[:12])  # « N. » reste à remplacer
    return premiers_mots(re.sub(r'^[Vv]\.\s*', '', textes[0]))


def oraisons_du_temps(depot: DepotDO, version: str, contexte: Contexte) -> dict:
    """Oraisons assignées à la diversité des temps : « Oratio Maria1 », « Secreta Sanctorum »… ; le nom du pape n'y est pas."""
    nom, resultat = 'Ordo/Suffragium', {}
    for section in depot.noms_des_sections(nom, version, contexte):
        if re.match(rf'{_ORAISON} ', section):
            texte = reduire(section.split()[0], depot.texte(nom, section, version, contexte))
            resultat[section] = texte.split(' et fámulum tuum')[0].split(' fámulum tuum')[0].rstrip(',:')
    return resultat


def parties(depot: DepotDO, nom: str, version: str, contexte: Contexte) -> dict:
    brut = {}
    for section in depot.noms_des_sections(nom, version, contexte):
        if _GARDEES.fullmatch(section):
            lignes = depot.texte(nom, section, version, contexte)
            if lignes and (partie := reduire(section, lignes)):
                brut[section] = partie
    resultat = dict(brut)
    if (chants := brut.get('Graduale')) and [genre for genre, _ in chants] == ['alleluia', 'alleluia'] \
            and depot.texte(nom, 'Graduale', version, contexte)[0].strip() == 'Allelúja':
        chants[1][0] = 'trait'  # vigile de la Pentecôte : un seul Allelúja, puis le trait, comme à celle de Pâques
    if 'GradualeL4' in brut and [genre for genre, _ in brut.get('Graduale', [])] == ['graduel']:
        brut['Graduale'][0][0] = 'trait'  # samedis des Quatre-Temps : le dernier chant, que Divinum Officium ne nomme pas
    for section, chants in resultat.items():
        if section.startswith(('Graduale', 'Tractus')):
            resultat[section] = [c for c in chants if c[0] != 'suite']
    if (careme := resultat.get('Tractus')) and not any(genre == 'trait' for genre, _ in careme):
        # Deux textes, chacun avec sa référence : le graduel et le trait ; sinon le trait seul
        graduel = [texte.lower() for _, texte in brut.get('Graduale', [])]
        suite = next((texte for genre, texte in brut['Tractus'][1:] if texte.lower() not in graduel), None)
        resultat['Tractus'] = [careme[0], ['trait', suite]] if suite and careme[0][1].lower() in graduel[:1] \
            else [['trait', careme[0][1]]]
    return resultat
