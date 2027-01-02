# -*- encoding:utf-8 -*-
"""
    Recherche dans l'ordo : par date, fête, mémoire, couleur, rang, jour de la semaine, ou dans les textes du jour.

    `lire` comprend la demande, `trouver` cherche dans une année (voir views/donnees.py), `dans_les_textes` dans un jour entier.
"""
import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import date, timedelta
from difflib import get_close_matches

from views.donnees import ANNEES

MOIS = ('janvier', 'fevrier', 'mars', 'avril', 'mai', 'juin', 'juillet', 'aout', 'septembre', 'octobre', 'novembre', 'decembre')
JOURS = ('lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche')
RELATIFS = {'avant hier': -2, 'hier': -1, 'aujourd hui': 0, 'apres demain': 2, 'demain': 1}
ABREGES = {'st': 'saint', 'ste': 'sainte', 'sts': 'saints', 'stes': 'saintes', 'psaume': 'ps', 'psaumes': 'ps'}
VIDES = {'de', 'du', 'des', 'd', 'la', 'le', 'les', 'l', 'et', 'en', 'a', 'au', 'aux', 'dans'}
# Noms courants -> ce qu'écrivent les titres de l'ordo
COURANTS = {
    'noel': ('nativite du seigneur',),
    'paques': ('dimanche de la resurrection',),
    'toussaint': ('tous les saints',),
    'chandeleur': ('purification',),
    'fete dieu': ('corps du christ',),
    'sacre coeur': ('coeur de jesus',),
    'fete des rois': ('epiphanie du seigneur',),
    'jour des morts': ('fideles defunts',),
    'notre dame': ('vierge marie',),
}
MELANGES = 20       # au-delà, les résultats de même valeur restent dans l'ordre des dates


def sans_accent(texte: str) -> str:
    lettres = unicodedata.normalize('NFD', texte).lower().replace('œ', 'oe').replace('æ', 'ae').replace('’', ' ').replace("'", ' ')
    return ''.join(c for c in lettres if not unicodedata.combining(c))


def mots(texte: str) -> list[str]:
    return re.findall('[a-z0-9]+', sans_accent(texte))


@dataclass(frozen=True)
class Demande:
    """Une année, parfois un mois et un jour, et les mots à trouver."""
    annee: int
    mois: int | None = None
    jour: int | None = None
    mots: tuple[str, ...] = ()

    def dates(self, jours: list[dict]) -> list[dict]:
        return [j for j in jours if (not self.mois or int(j['date'][5:7]) == self.mois) and (not self.jour or int(j['date'][8:]) == self.jour)]


def lire(texte: str, annee: int, aujourd_hui: date) -> Demande:
    """« 25 décembre », « 25/12/2030 », « mars 2028 », « violet mars », « st Joseph 2031 »… `annee` : celle que l'on regarde."""
    reste = ' '.join(re.sub(r'[^a-z0-9/.-]|(?<=[a-z])-', ' ', sans_accent(texte)).split())
    trouve = {}

    def prendre(motif: str, lecture) -> None:
        nonlocal reste
        if not trouve.get('jour') and (m := re.search(motif, reste)) and (lu := lecture(*m.groups())) is not None:
            trouve.update(lu)
            reste = f'{reste[:m.start()]} {reste[m.end():]}'.strip()

    def siecle(a: str | None) -> dict:
        return {'annee': int(a) + (2000 if len(a) == 2 else 0)} if a else {}

    def relatif(nom: str) -> dict:
        d = aujourd_hui + timedelta(RELATIFS[nom])
        return {'annee': d.year, 'mois': d.month, 'jour': d.day}

    def mois(debut: str) -> int | None:
        possibles = [n for n, m in enumerate(MOIS, 1) if m.startswith(debut)]
        return possibles[0] if len(possibles) == 1 or debut in MOIS else None

    def en_lettres(jour: str, debut: str) -> dict | None:
        return {'jour': int(jour), 'mois': m} if (m := mois(debut)) else None

    prendre(rf"\b({'|'.join(RELATIFS)})\b", relatif)
    prendre(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b', lambda a, m, j: {'annee': int(a), 'mois': int(m), 'jour': int(j)})
    prendre(r'\b(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{4}|\d{2}))?\b', lambda j, m, a: {'mois': int(m), 'jour': int(j)} | siecle(a))
    prendre(r'\b(\d{1,2})[/.-](\d{4})\b', lambda m, a: {'mois': int(m), 'annee': int(a)})
    prendre(rf"\b(?:(?:{'|'.join(JOURS)}) )?(\d{{1,2}})(?:er)? ([a-z]{{3,}})\b", en_lettres)
    if not trouve.get('mois'):
        prendre(rf"\b({'|'.join(MOIS)})\b", lambda m: {'mois': MOIS.index(m) + 1})
    if not trouve.get('annee') and (m := re.search(r'\b(\d{4})\b', reste)) and int(m[1]) in ANNEES:
        trouve['annee'] = int(m[1])
        reste = reste[:m.start()] + reste[m.end():]
    return Demande(**({'annee': annee} | trouve), mots=_demandes(reste))


def _demandes(reste: str) -> tuple[str, ...]:
    """Les mots utiles ; un nom courant reste entier."""
    reste = ' '.join(ABREGES.get(m, m) for m in mots(reste))
    noms = []
    for nom in COURANTS:
        if ' ' in nom and re.search(rf'\b{nom}\b', reste):
            noms.append(nom)
            reste = re.sub(rf'\b{nom}\b', ' ', reste)
    return (*noms, *(m for m in reste.split() if m not in VIDES))


def _dans(mot: str, texte: list[str]) -> int | None:
    """0 : le mot entier (ou son équivalent) ; 1 : un mot qui commence ainsi."""
    suite = f" {' '.join(texte)} "
    if any(f' {nom} ' in suite for nom in (mot, *COURANTS.get(mot, ()))):
        return 0
    return 1 if len(mot) > 1 and f' {mot}' in suite else None


def _traits(jour: dict) -> list[str]:
    """Jour, mois, couleur et rang."""
    d, classe = date.fromisoformat(jour['date']), jour['degree']
    return [JOURS[d.weekday()], str(d.day), MOIS[d.month - 1], *mots(jour['color'] or ''), *mots(jour.get('rank') or ''),
            *(mots(f"{'1re' if classe == 1 else f'{classe}e'} {'i' * classe if classe < 4 else 'iv'} classe") if classe else [])]


def _valeur(mot: str, titre: list[str], memoires: list[str], traits: list[str]) -> int | None:
    """Plus c'est petit, mieux c'est : le titre, les mémoires, les mots qui commencent ainsi, puis les traits du jour."""
    valeurs = [2 * v + rang for rang, texte in enumerate((titre, memoires)) if (v := _dans(mot, texte)) is not None]
    if mot in traits or len(mot) > 2 and any(t.startswith(mot) for t in traits):
        valeurs.append(4)
    return min(valeurs, default=None)


def _solennel(jour: dict) -> bool:
    return jour['degree'] == 1 or '1re' in (jour.get('rank_short') or '')


def _noms(jour: dict) -> tuple[list[str], list[str]]:
    return mots(jour['title']), mots(' '.join([*(c['title'] for c in jour['commemorations']), jour.get('also', '')]))


def trouver(jours: list[dict], demande: Demande) -> list[dict]:
    """Les jours de l'année qui répondent à tous les mots, les meilleurs d'abord."""
    jours = demande.dates(jours)
    if not demande.mots:
        return jours

    def commence(titre: list[str]) -> bool:
        return any(' '.join(titre).startswith(nom) for mot in demande.mots for nom in (mot, *COURANTS.get(mot, ())))

    notes = []
    for jour in jours:
        textes = (*_noms(jour), _traits(jour))
        valeurs = [_valeur(mot, *textes) for mot in demande.mots]
        if None not in valeurs:
            notes.append((max(valeurs), not commence(textes[0]), not _solennel(jour), jour))
    peu = len(notes) <= MELANGES
    return [n[3] for n in sorted(notes, key=lambda n: (n[0], *(n[1:3] if peu else ()), n[3]['date']))]


def corriger(jours: list[dict], demande: Demande) -> Demande | None:
    """La même demande, chaque mot inconnu remplacé par le plus proche de l'année."""
    connus = {m for j in jours for texte in (*_noms(j), _traits(j)) for m in texte if len(m) > 2} | {c for c in COURANTS if ' ' not in c}
    proches = [[m] if any(c.startswith(m) for c in connus) or m in COURANTS else get_close_matches(m, connus, 1, .75) for m in demande.mots]
    corrigee = replace(demande, mots=tuple(p[0] for p in proches)) if all(proches) else demande
    return corrigee if corrigee != demande else None


# --- Dans les textes --------------------------------------------------------------------------

def index(jour: dict) -> list[tuple[str, str, str]]:
    """Chaque ligne d'un jour entier (voir donnees.jour) : où elle se dit, son texte, ses mots."""
    lignes = []
    for heure in (*jour['masses'], *jour['office']['hours']):
        for partie in heure['parts']:
            lignes += [(heure['name'], ' '.join(l[cle] for cle in ('heading', 'psalm', 'text', 'response', 'note', 'source') if l.get(cle)))
                       for l in partie['lines']]
    lignes += [('Messe', l['text']) for l in jour['mass_notes']]
    lignes += [('Notes', jour['notes'])] if jour['notes'] else []
    lignes += [('Martyrologe', l) for l in jour['martyrology']]
    return [(ou, unicodedata.normalize('NFC', texte), ' ' + ' '.join(mots(texte))) for ou, texte in lignes]


def dans_les_textes(lignes: list[tuple[str, str, str]], demande: Demande) -> str | None:
    """Le premier passage qui contient tous les mots, avec l'endroit où il se dit."""
    for ou, texte, suite in lignes:
        if all(f' {mot}' in suite for mot in demande.mots):
            return f'{ou} : {_extrait(texte, demande.mots)}'
    return None


def _extrait(texte: str, cherches: tuple[str, ...], avant: int = 4, apres: int = 12) -> str:
    places = list(re.finditer(r'\w+', texte))
    trouve = next((n for n, p in enumerate(places) if sans_accent(p[0]).startswith(cherches[0].split()[0])), 0)
    debut, fin = max(0, trouve - avant), min(len(places) - 1, trouve + apres)
    return (('… ' if debut else '') + texte[places[debut].start():places[fin].end() if fin < len(places) - 1 else None]
            + (' …' if fin < len(places) - 1 else '')).replace('\n', ' ')
