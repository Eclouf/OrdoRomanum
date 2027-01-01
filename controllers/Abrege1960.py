# -*- encoding:utf-8 -*-
"""
    Le jour en quelques lignes, rubriques de 1960 : d'où vient chaque heure, ce qui y change, et la messe.

        Matines : de Noël, 1 nocturne, 9 psaumes, 3 leçons propres (Rom 2), Te Deum
        Laudes et vêpres : de Noël

    Rien n'est décidé ici : ce module résume ce que disent Office1960 et Messe1960.
"""
import re
from collections import Counter
from itertools import groupby
from typing import Optional

from controllers import Messe1960, Office1960
from controllers import Rubriques1960 as R
from controllers.Office1960 import HEURES, JOURS, ORDINAIRE, PSAUTIER, Office, Partie, Soir, donnees

ANTIENNES, PSAUMES = 'antiennes', 'psaumes'
ELEMENTS = {'invitatoire': 'invitatoire', 'hymne': 'hymne', 'capitule': 'capitule', 'repons_bref': 'répons', 'verset': 'verset',
            'cantique': 'antienne du cantique', 'oraison': 'oraison'}
A_L_HEURE = {'laudes': 'à laudes', 'prime': 'à prime', 'tierce': 'à tierce', 'sexte': 'à sexte', 'none': 'à none', 'vepres': 'à vêpres'}


def _enumerer(noms: list[str]) -> str:
    return ' et '.join(filter(None, (', '.join(noms[:-1]), noms[-1])))


def _de(noms: list[str], origine: str) -> str:
    """« oraison propre », « antiennes et psaumes du mercredi »"""
    if origine == 'propre' and (len(noms) > 1 or noms[0].endswith('s') and noms[0] != 'répons'):
        origine = 'propres'
    return f'{_enumerer(noms)} {origine}'


def _provenance(elements: list[tuple[str, str]]) -> str:
    """Éléments d'une heure avec leur origine -> « de Noël », « antiennes et psaumes du mercredi, le reste de Noël »"""
    groupes: dict[str, list[str]] = {}
    for nom, origine in elements:
        if origine and nom not in groupes.setdefault(origine, []):
            groupes[origine].append(nom)
    if not groupes:
        return ''
    compte = Counter(origine for _, origine in elements if origine)
    principale = max(groupes, key=lambda o: compte[o])
    if len(groupes) > 1 and compte[principale] == 1:
        return ', '.join(_de(noms, o) for o, noms in groupes.items())
    en_tete = 'du propre' if principale == 'propre' else principale
    if groupes.get(principale) and next(iter(groupes)) == principale:
        return ', '.join([en_tete] + [_de(noms, o) for o, noms in groupes.items() if o != principale])
    return ', '.join([_de(noms, o) for o, noms in groupes.items() if o != principale] + [f'le reste {en_tete}'])


# --- Les psaumes ------------------------------------------------------------------------------

def _numeros(psaumes: list[str]) -> str:
    """« psaumes 87, 27, 31 » ; les divisions d'un même psaume se réunissent, un cantique garde son nom."""
    noms = [nom for nom, _ in groupby(re.sub(r'[(,\[].*', '', p) for p in psaumes)]
    return 'psaume' + 's' * (len(noms) > 1) + ' ' + ', '.join(noms)


def _schemas(heure: str, office: Office) -> list[tuple[str, list[str]]]:
    """Psaumes que donne le psautier : ceux du jour, puis ceux du dimanche."""
    livre, feria = donnees('psautier', office.rubriques), office.feria

    def lire(jour: int, suffixe: str) -> list[str]:
        return [livre['Cantiques'].get(p.split('(')[0], p) for _, p in livre['Psalmi major'][f'Day{jour} {suffixe}']]

    if heure == 'vepres':
        return [(f'du {JOURS[j]}', lire(j, 'Vespera')) for j in dict.fromkeys((feria, 0))]
    schemas = []
    for j in dict.fromkeys((feria, 0)):
        schemas += [(f'du {JOURS[j]}', lire(j, 'Laudes1')), (f'du {JOURS[j]}, second schéma' if j != feria else 'du second schéma', lire(j, 'Laudes2'))]
    return schemas


def _psaumes_d_une_grande_heure(partie: Partie, heure: str, office: Office) -> str:
    """« psaumes du dimanche, le dernier 116 », ou leurs numéros ; vide s'ils vont de soi."""
    psaumes = [l.psaume for l in partie.lignes]
    for nom, schema in _schemas(heure, office):
        if psaumes == schema:
            return '' if partie.origine.startswith(nom) else f'psaumes {nom}'
        if len(psaumes) == len(schema) == 5 and psaumes[:4] == schema[:4]:
            return f'psaumes {nom}, le dernier {psaumes[4]}'
    return _numeros(psaumes)


def _elements(parties: list[Partie]) -> list[tuple[str, str]]:
    """Ce qui change d'un jour à l'autre, avec son origine ; l'ordinaire et le psautier commun vont de soi."""
    elements = []
    for p in parties:
        origine = '' if p.origine in (ORDINAIRE, PSAUTIER) else p.origine
        if p.code == 'psaumes':
            if m := re.fullmatch(r'(?:psaumes )?(du \w+), (?:antienne (.*)|sans antienne)', origine):
                elements += [(PSAUMES, m[1]), ('antienne', m[2] or '')]
            elif origine.startswith('du ') and origine[3:] in JOURS:
                elements.append((f'{ANTIENNES} et {PSAUMES}', origine))
            elif origine == 'propre, sans antienne':
                elements.append((PSAUMES, 'propre'))
            else:
                elements.append((ANTIENNES, origine))
        elif p.code in ELEMENTS:
            elements.append((ELEMENTS[p.code], origine))
    return elements


# --- Les heures -------------------------------------------------------------------------------

def _trouver(parties: list[Partie], code: str) -> Optional[Partie]:
    return next((p for p in parties if p.code == code), None)


def _livres(notes: list[str]) -> str:
    """« Rom 2:1-4 », « Rom 2:5-8 » -> « Rom 2 »"""
    trouves = [m[1] for note in notes if (m := re.match(r'((?:\d )?[A-Z]\w+\.? \d+):', note))]
    return ', '.join(dict.fromkeys(trouves))


def _lecons(partie: Partie) -> str:
    """« 3 leçons propres (Rom 2) », « 9 leçons : 1 à 3 de l'Écriture occurrente (Is 1), 4 à 9 propres »"""
    groupes, debut = [], 1
    for origine, lignes in groupby(partie.lignes, key=lambda l: l.origine):
        lignes = list(lignes)
        fin = debut + len(lignes) - 1
        livres = _livres([l.note for l in lignes])
        groupes.append((debut, fin, origine, f' ({livres})' if livres else ''))
        debut = fin + 1
    total = len(partie.lignes)
    if len(groupes) == 1:
        origine, livres = groupes[0][2:]
        return f"{total} leçons {'propres' if origine == 'propre' else origine}{livres}"

    def morceau(debut: int, fin: int, origine: str, livres: str) -> str:
        rang = f'{debut}' if debut == fin else f'{debut} et {fin}' if fin == debut + 1 else f'{debut} à {fin}'
        return f"{rang} {'propres' if origine == 'propre' and debut != fin else origine}{livres}"
    return f'{total} leçons : ' + ', '.join(morceau(*g) for g in groupes)


def _matines(parties: list[Partie]) -> str:
    psaumes, lecons, repons = (_trouver(parties, code) for code in ('psaumes', 'lecons', 'repons'))
    nombre = len(psaumes.lignes)
    numeros = '' if re.match(rf"du (?:{'|'.join(JOURS)})\b", psaumes.origine) else f" ({_numeros([l.psaume for l in psaumes.lignes]).partition(' ')[2]})"
    elements = [e for e in _elements(parties) if e[0] != 'oraison']
    te_deum = 'Te Deum' if repons and repons.lignes[-1].texte == 'Te Deum' else 'sans Te Deum'
    nocturnes = '3 nocturnes' if len(lecons.lignes) == 9 else '1 nocturne'
    return ', '.join(filter(None, (_provenance(elements), nocturnes, f'{nombre} psaumes{numeros}', _lecons(lecons), te_deum)))


def _prieres(parties: list[Partie]) -> str:
    preces = _trouver(parties, 'preces')
    genres = [nom for mot, nom in (('dominic', 'du dimanche'), ('feri', 'fériales')) if preces and mot in preces.texte]
    return f'prières {_enumerer(genres)}' if genres else ''


def _remarques(parties: list[Partie], heure: str, office: Office) -> list[str]:
    """Ce qu'il ne faut pas oublier à cette heure : psaumes qui changent, prières, litanies."""
    psaumes = _trouver(parties, 'psaumes')
    remarques = []
    if heure in ('laudes', 'vepres'):
        remarques.append(_psaumes_d_une_grande_heure(psaumes, heure, office))
    elif psaumes.origine.startswith('propre'):
        remarques.append(_numeros([l.psaume for l in psaumes.lignes]))
    elif heure == 'prime':
        numeros = [l.psaume for l in psaumes.lignes]
        if numeros[0] == '53' and '118(1-16)' in numeros:  # psaumes du dimanche
            remarques.append('psaume 53 au lieu du 117')
        if any('Quicumque' in n for n in numeros):
            remarques.append('symbole de saint Athanase (Quicúmque) après les psaumes')
    if preces := _prieres(parties):
        remarques.append(preces)
    if suffrage := _trouver(parties, 'suffrage'):
        note = suffrage.lignes[0].note
        remarques.append(f'suffrage {note[:1].lower()}{note[1:]}')
    if litanies := _trouver(parties, 'litanies'):
        remarques.append(f'litanies des saints, {litanies.origine}')
    return [r for r in remarques if r]


def _reunir(heures: dict[str, tuple[str, list[str]]]) -> tuple[str, str]:
    """Heures de même provenance : un nom et un texte pour toutes."""
    noms = list(heures)
    nom = 'Petites heures' if len(noms) == 4 else _enumerer([HEURES[noms[0]]] + [HEURES[n].lower() for n in noms[1:]])
    provenance = next(iter(heures.values()))[0]
    if len(noms) == 1:
        return nom, ', '.join(filter(None, [provenance] + heures[noms[0]][1]))
    communes = [r for r in heures[noms[0]][1] if all(r in remarques for _, remarques in heures.values())]
    propres = [f'{A_L_HEURE[h]}, {", ".join(reste)}' for h, (_, remarques) in heures.items()
               if (reste := [r for r in remarques if r not in communes])]
    return nom, ' ; '.join([', '.join(filter(None, [provenance] + communes))] + propres)


def _memoires(du_jour: dict[str, list[Partie]]) -> str:
    titres = {h: [l.note for l in p.lignes] if (p := _trouver(du_jour[h], 'memoires')) else [] for h in ('laudes', 'vepres')}
    if titres['laudes'] == titres['vepres']:
        return ' ; '.join(titres['laudes'])
    return ' ; '.join(f"{A_L_HEURE[h]}, {' et '.join(noms)}" for h, noms in titres.items() if noms)


def resumer_l_office(office: Office, le_soir: Soir, du_jour: dict[str, list[Partie]]) -> list[tuple[str, str]]:

    def heure(h: str) -> tuple[str, list[str]]:
        parties = du_jour[h]
        # À prime, seuls les psaumes changent : le reste ne se compare pas à celui de tierce
        elements = _elements(parties if h != 'prime' else [p for p in parties if p.code == 'psaumes'])
        remarques = _remarques(parties, h, (le_soir.psaumes or le_soir.office) if h == 'vepres' else office)
        if office.triduum and (reserve := office.SOIRS_DU_TRIDUUM.get((office.feria, h))):
            remarques.append(reserve)
        return _provenance(elements), remarques

    calculees = {h: heure(h) for h in A_L_HEURE}
    if _psalmodie(du_jour['prime']) == _psalmodie(du_jour['tierce']):
        calculees['prime'] = calculees['tierce'][0], calculees['prime'][1]
    lignes = [('Matines', _matines(du_jour['matines']))]
    if not le_soir.premieres and calculees['laudes'][0] == calculees['vepres'][0]:
        lignes.append(_reunir({h: calculees[h] for h in ('laudes', 'vepres')}))
        soir = []
    else:
        lignes.append(_reunir({'laudes': calculees['laudes']}))
        nom, texte = _reunir({'vepres': calculees['vepres']})
        soir = [(nom, f'premières vêpres de « {le_soir.office.c.titre} », {texte}' if le_soir.premieres else texte)]
    for _, groupe in groupby(('prime', 'tierce', 'sexte', 'none'), key=lambda h: calculees[h][0]):
        lignes.append(_reunir({h: calculees[h] for h in groupe}))
    complies = _provenance([e for e in _elements(du_jour['complies']) if e[0] not in ELEMENTS.values()])
    reserve = office.SOIRS_DU_TRIDUUM.get((office.feria, 'complies'), '') if office.triduum else ''
    lignes += soir + [('Complies', ', '.join(filter(None, (complies, _prieres(du_jour['complies']), reserve))))]
    if memoires := _memoires(du_jour):
        lignes.append(('Mémoires', memoires))
    return lignes


def _psalmodie(parties: list[Partie]) -> str:
    return _trouver(parties, 'psaumes').origine


# --- La messe ---------------------------------------------------------------------------------

def _messe(messe: Messe1960.Messe) -> tuple[str, str]:
    par_code = {p.code: p for p in messe.parties}
    morceaux = []
    if avant := par_code.get('avant'):
        morceaux.append(', '.join(l.note[:1].lower() + l.note[1:] for l in avant.lignes))
    if introit := par_code.get('introit'):
        morceaux.append(f"{introit.texte} ({'du propre' if introit.origine == 'propre' else introit.origine})")
    if 'lecons' in par_code and introit:
        n = len(par_code['lecons'].lignes)
        morceaux.append(f'{n} leçons avant l’épître' if n > 1 else 'une leçon avant l’épître')
    chants = {code: par_code[code].texte for code in ('gloria', 'credo') if code in par_code}
    if chants and not any(chants.values()):
        morceaux.append('sans Gloria ni Credo')
    elif chants:
        morceaux += [nom if chants.get(code) else f'sans {nom}' for code, nom in (('gloria', 'Gloria'), ('credo', 'Credo'))]
    if sequence := par_code.get('sequence'):
        morceaux.append(f'séquence {sequence.texte}')
    if preface := par_code.get('preface'):
        morceaux.append(f'préface {preface.lignes[0].note}')
    if canon := par_code.get('canon'):
        morceaux.append(canon.lignes[0].note)
    if 'peuple' in par_code:
        morceaux.append('oraison sur le peuple')
    if memoires := par_code.get('memoires'):
        morceaux.append('mémoire : ' + ' ; '.join(l.note for l in memoires.lignes))
    if oraisons := par_code.get('oraisons'):
        morceaux.append('oraisons du temps : ' + ' ; '.join(l.note[0].lower() + l.note[1:] for l in oraisons.lignes))
    return messe.nom, ', '.join([messe.forme] * bool(messe.forme) + morceaux)


def abreger(journee: R.Journee, lendemain: R.Journee) -> list[dict]:
    """Le jour en quelques lignes : [{'label', 'text'}], la messe puis l'office."""
    return resumer(Messe1960.messes(journee), Office1960.preparer(journee, lendemain))


def resumer(messes: list[Messe1960.Messe], office: tuple) -> list[dict]:
    """`office` : ce que donne Office1960.preparer."""
    return [{'label': nom, 'text': texte[:1].upper() + texte[1:] + '.'}
            for nom, texte in [_messe(m) for m in messes] + resumer_l_office(*office)]
