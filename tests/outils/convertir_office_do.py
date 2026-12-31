# -*- encoding:utf-8 -*-
"""
    Réduit les offices complets de Divinum Officium (officium.pl, une page HTML par jour) à un tableau TSV :
    une ligne par heure, premiers mots de chaque partie. Outil de maintenance : l'application ne l'utilise pas.

    usage : python -I tests/outils/convertir_office_do.py <dossier des pages AAAA-MM-JJ.txt> <année> <sortie.tsv>

    La colonne « suffrage » n'est que dans les tableaux de 1954 : les rubriques suivantes n'en ont plus.
    Dans une case, « / » sépare les antiennes, versets, leçons, répons ou mémoires ; « | » les éléments de l'un d'eux.
"""
import html
import re
import sys
from pathlib import Path

HEURES = {'Matutinum': 'matines', 'Laudes': 'laudes', 'Prima': 'prime', 'Tertia': 'tierce', 'Sexta': 'sexte',
          'Nona': 'none', 'Vespera': 'vepres', 'Completorium': 'complies'}
PARTIES = ('invitatoire', 'hymne', 'psaumes', 'versets', 'lecons', 'repons', 'capitule', 'repons_bref', 'verset',
           'cantique', 'oraison', 'memoires', 'preces', 'lecon_breve', 'finale', 'suffrage')
LONGUEUR = 32


def cellules(page: str):
    """Colonne latine : heure, lignes de texte ; « ## » marque un titre, une grande initiale est recollée à son mot."""
    for m in re.finditer(r"<TD VALIGN='TOP' WIDTH='\d+%' ID='([A-Za-z]+?)\d+'>(.*?)</TD>", page, re.S):
        x = re.sub(r"<DIV ALIGN='right'>.*?</DIV>", '', m[2], flags=re.S)
        x = re.sub(r'<br/?>', '\n', x.replace('\n', ' '))
        x = re.sub(r"<FONT SIZE='\+\d' COLOR=\"red\"><B><I>(.*?)</I></B></FONT>", r'\n## \1 ', x)
        x = html.unescape(re.sub(r'<[^>]*>', '', x)).replace('\xa0', ' ')
        lignes = [re.sub(r'\s+', ' ', l).strip() for l in x.split('\n')]
        yield HEURES[m[1]], [re.sub(r'^## (\S) ', r'\1', l) for l in lignes if l]


def court(texte: str) -> str:
    return re.sub(r'\s+', ' ', re.sub(r'[*✠+†‡/|]', ' ', texte)).strip()[:LONGUEUR].strip()


def psaume(ligne: str) -> str | None:
    m = re.fullmatch(r'(?:Psalmus (\S+)|(Canticum .*?)) \[\d+\]', ligne)
    return m and (m[1] or m[2])


def heures(page: str) -> dict:
    resultat: dict = {}
    section = ''
    for heure, lignes in cellules(page):
        h = resultat.setdefault(heure, {})

        def ajouter(partie: str, valeur: str) -> None:
            h.setdefault(partie, []).append(valeur)

        titre = next((l for l in lignes if l.startswith('## ')), None)
        if titre:
            section = titre[3:]
        lignes = [l for l in lignes if not re.match(r'\d+:\d+', l)]
        corps = [l for l in lignes if not l.startswith('## ')]
        antiennes = [l[5:] for l in corps if l.startswith('Ant. ')]
        versets = [l[3:] for l in corps if l.startswith('℣. ')]

        n = next((i for i, l in enumerate(corps) if psaume(l)), None)
        if n is not None:
            avant = [l[5:] for l in corps[:n] if l.startswith('Ant. ')]
            ajouter('psaumes', f"{court(avant[0]) if avant else ''}|{psaume(corps[n])}")
        elif section.startswith('Invitatorium') and titre:
            h['invitatoire'] = court(antiennes[0])
        elif section.startswith('Hymnus') and titre:
            h['hymne'] = court(next(l for l in corps if not l.startswith('Prima stropha')))
        elif section.startswith('Lectio brevis'):
            if titre:
                debut = next((i for i, l in enumerate(corps) if re.match(r'(?:\d )?[A-Z][a-zë]+\.? \d+:\d', l)), None)
                h['lecon_breve'] = corps[debut] if debut is not None else court(corps[0])
        elif section.startswith('Lectio') and titre:
            debut = lignes.index(titre) + 1
            fin = next((i for i, l in enumerate(lignes) if i >= debut and l.startswith(('℣. Tu autem', '℟. ', 'Te Deum'))),
                       len(lignes))
            texte, versets_lus = [], 0
            for l in lignes[debut:fin]:
                verset = re.match(r'\d+\w? ', l) and not re.match(r'\d [A-Z]\w+\.? \d+[:,]', l)  # « 1 Cor 2:1-5 » est une référence
                versets_lus += bool(verset)
                if versets_lus <= 1 or not verset:
                    texte.append(court(re.sub(r'^\d+\w? ', '', l) if verset else l))
            ajouter('lecons', '|'.join(texte[:7]))
            repons = [l for l in lignes[fin:] if l.startswith('℟. ') and not l.startswith('℟. Deo grátias')]
            if any(l.startswith('Te Deum') for l in lignes[fin:]):
                ajouter('repons', 'Te Deum')
            elif repons:
                ajouter('repons', court(repons[0][3:]))
        elif section.startswith('Psalmi cum lectionibus') and versets and not any('Absolutio' in l for l in corps) \
                and not corps[0].startswith(('℣. Iube', '℣. Et ne nos')) or \
                (section.startswith('Lectio') and heure == 'matines' and versets and len(corps) <= 3
                 and not corps[0].startswith('℣. Et ne nos')):
            ajouter('versets', court(versets[0]))
        elif section.startswith('Versus'):
            h['verset'] = court(antiennes[0] if antiennes else versets[0])
        elif section.startswith('Capitulum') and titre:
            h['capitule'] = f'{corps[0]}|{court(corps[1])}'
            debut = next((i for i, l in enumerate(corps) if re.match(r'Hymnus(?: \{|$)', l)), None)  # « Hymnus {Doxology: … } »
            if debut is not None:
                h['hymne'] = court(next(l for l in corps[debut + 1:] if not l.startswith('Prima stropha')))
            if bref := next((l for l in corps if l.startswith('℟.br. ')), None):
                h['repons_bref'] = court(bref[5:]) if heure != 'prime' else court(versets[0])  # « Qui natus es »
            h['verset'] = court(versets[-1]) if versets else ''
        elif section.startswith('Canticum') and titre:
            h['cantique'] = court(antiennes[0]) if antiennes else ''
        elif section.startswith('Oratio') and titre:
            debuts = [i for i, l in enumerate(corps) if l.startswith('Commemoratio')] + [len(corps)]
            oremus = corps.index('Orémus.') + 1 if 'Orémus.' in corps else 0
            textes = [l for l in corps[oremus:debuts[0]] if not re.match(
                r'℣\.|℟\.|Christus factus est|Secreto|Aliquantulum|In Anniversario|secunda Domine|Pater noster|v\. $', l)]
            if textes:
                h['oraison'] = court(re.sub(r'^v\. ', '', textes[0]))
            for d, f in zip(debuts, debuts[1:]):
                bloc = corps[d:f]
                une = {p: next((l[len(p):].strip() for l in bloc if l.startswith(p)), '') for p in ('Ant. ', '℣. ')}
                oraison = bloc[bloc.index('Orémus.') + 1] if 'Orémus.' in bloc else bloc[1] if len(bloc) > 1 else ''
                ajouter('memoires', '|'.join([bloc[0][13:].strip(), court(une['Ant. ']), court(une['℣. ']), court(oraison)]))
        elif heure == 'complies' and (visita := next((l for l in lignes if l.startswith('Vísita, quǽsumus')), None)):
            h['oraison'] = court(visita)  # au Triduum, sans titre
        elif section.startswith('Preces') and 'omittuntur' not in section:
            # « oui » : fériales, avec ou sans celles du dimanche ; un premier titre annonce parfois les deux
            h['preces'] = 'oui' if not section.startswith('Preces Dominicales') else h.get('preces', 'dominicales')
        elif section.startswith('Suffragium') and titre:
            h['suffrage'] = '|'.join(court(t) for t in (antiennes[0], versets[0], corps[corps.index('Orémus.') + 1]))
        elif section.startswith('Antiphona finalis') and titre:
            h['finale'] = court(corps[0])
    return resultat


def main() -> None:
    dossier, annee, sortie = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    lignes = ['\t'.join(('date', 'heure', *PARTIES))]
    for page in sorted(dossier.glob(f'{annee}-??-??.txt')):
        offices = heures(page.read_text(encoding='utf-8', errors='replace'))
        for heure in HEURES.values():
            h = offices[heure]
            cases = [' / '.join(v) if isinstance(v := h.get(p, ''), list) else v for p in PARTIES]
            lignes.append('\t'.join((page.stem, heure, *cases)))
    sortie.write_text('\n'.join(lignes) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
