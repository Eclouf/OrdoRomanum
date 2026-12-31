# -*- encoding:utf-8 -*-
"""
    Réduit les messes de Divinum Officium (missa.pl, propres seuls, une page HTML par jour) à un tableau TSV :
    une ligne par messe, premiers mots de chaque partie. Outil de maintenance : l'application ne l'utilise pas.

    usage : python -I tests/outils/convertir_messe_do.py <année> <sortie.tsv> <dossier 1re messe> [<2e> <3e>]
    Les pages se nomment AAAA-MM-JJ.txt ; une 2e ou 3e messe semblable à la 1re est ignorée.

    Dans une case, « / » sépare les textes d'une partie ; « | » les éléments d'une mémoire : titre, collecte,
    secrète, postcommunion ; « A: » précède un verset de l'Allelúja.
"""
import html
import re
import sys
from pathlib import Path

PARTIES = ('introit', 'gloria', 'oraison', 'lecons', 'epitre', 'graduel', 'sequence', 'evangile', 'credo', 'offertoire', 'secrete',
           'memoires', 'preface', 'communicantes', 'communion', 'postcommunion', 'peuple')
TITRES = {'Introitus': 'introit', 'Gloria': 'gloria', 'Oratio': 'oraison', 'Lectio': 'epitre', 'Graduale': 'graduel',
          'Allelúia.': 'graduel', 'Allelúja.': 'graduel', 'Evangelium': 'evangile', 'Credo': 'credo', 'Offertorium': 'offertoire',
          'Secreta': 'secrete', 'Prefatio': 'preface', 'Communio': 'communion', 'Postcommunio': 'postcommunion'}
LONGUEUR = 32
REFERENCE = re.compile(r'(?:[1-4]\.? )?[A-Z][a-zæœë]+\.?,? \d+[:;,.]')


def cellules(page: str):
    """Lignes de chaque case ; « ## » marque un titre, « !! » une ligne rouge ; une initiale est recollée à son mot."""
    for m in re.finditer(r"<TD VALIGN='TOP' WIDTH='100%' ID='\d+'>(.*?)</TD>", page, re.S):
        x = re.sub(r"<DIV ALIGN='right'>.*?</DIV>", '', m[1], flags=re.S)
        x = re.sub(r'<br/?>', '\n', x.replace('\n', ' '))
        x = re.sub(r"<FONT SIZE='\+\d' COLOR=\"red\"><B><I>(.*?)</I></B></FONT>", r'\n## \1 ', x)
        x = re.sub(r'<FONT COLOR="red"><I>(.*?)</I></FONT>', r'!!\1 ', x)
        x = html.unescape(re.sub(r'<[^>]*>', '', x)).replace('\xa0', ' ')
        lignes = [re.sub(r'\s+', ' ', l).strip() for l in x.split('\n')]
        yield [re.sub(r'^!!([℣℟S]\.)', r'\1', re.sub(r'^## (\S) ', r'\1', l)) for l in lignes if l]


def court(texte: str) -> str:
    return re.sub(r'\s+', ' ', re.sub(r'[*✠+†‡/|]', ' ', texte)).strip()[:LONGUEUR].strip()


def _oraison(lignes: list[str]) -> str:
    lignes = [re.sub(r'^℣\. ', '', l) for l in lignes]
    textes = [l for l in lignes if not re.match(r'!!|##|Or[ée]mus|℟\.|Flectámus|Leváte|Dóminus vob|Humiliáte|v\. $|$', l)]
    return court(re.sub(r'^v\. ', '', textes[0])) if textes else ''


def _chants(lignes: list[str]) -> list[str]:
    textes: list[str] = []
    pascal = verset = False  # verset : le prochain texte est celui de l'Allelúja
    for l in lignes:
        if l.startswith('##'):
            verset = False  # le trait
        elif pascal and l.startswith('!!'):
            verset = True  # second Allelúja du temps pascal
        l = re.sub(r'^℣\. |\s*Hic genuflectitur\s*', '', l)
        if l.startswith(('!!', '##')) or not re.search(r'\w', l):
            continue
        texte = re.sub(r'^(?:Allel[úu][ij]a\W+)+(?:℣\. )?', '', l + ' ', flags=re.I)
        if texte != l + ' ':
            verset, pascal = True, pascal or not textes and bool(re.match(r'Allel[úu][ij]a\W+allel', l, re.I))
        if re.search(r'\w', texte):
            pascal = pascal or verset and not textes and bool(re.search(r'Allel[úu][ij]a\W*$', texte, re.I))
            textes.append(('A:' if verset else '') + court(texte))
            verset = bool(re.search(r'Allel[úu][ij]a\W+allel[úu][ij]a\W*$' if not pascal else r'Allel[úu][ij]a\W*$', texte, re.I))
    return textes


def messe(page: str) -> dict:
    m: dict = {}
    memoires: list[list[str]] = []
    for lignes in cellules(page):
        titre = next((TITRES.get(l[3:].split('{')[0].strip()) for l in lignes if l.startswith('## ')), None)
        corps = [l for l in lignes if not l.startswith('## ')]
        if titre is None:
            if any(l.startswith('Communicántes') for l in lignes):
                texte = next(l for l in lignes if l.startswith('Communicántes'))
                m['communicantes'] = court(texte.replace('Communicántes, et', ''))
            continue
        rouges = [l[2:].strip() for l in corps if l.startswith('!!')]
        textes = [l for l in corps if not l.startswith('!!') and not l.startswith(('℟.', 'S.'))]
        if titre in ('gloria', 'credo'):
            m[titre] = 'non' if any('omit' in r for r in rouges) else 'oui'
        elif titre in ('epitre', 'evangile'):
            m[titre] = ' ; '.join(r.rstrip('. ') for r in rouges if REFERENCE.match(r))
        elif titre == 'graduel':
            suite = next((i for i, l in enumerate(lignes) if l.startswith('## Sequentia')), len(lignes))
            m[titre] = ' / '.join(_chants(lignes[1:suite]))
            m['sequence'] = court(next((l for l in lignes[suite + 1:] if not l.startswith('!!')), ''))
        elif titre == 'preface':
            m[titre] = rouges[0] if rouges else ''
        elif titre in ('oraison', 'secrete', 'postcommunion'):
            debuts = [i for i, l in enumerate(lignes) if l.startswith('!!Commemoratio') or l.startswith('!!Pro ')]
            peuple = next((i for i, l in enumerate(lignes) if 'super populum' in l), len(lignes))
            fins = debuts + [peuple]
            if peuple < len(lignes):
                m['peuple'] = _oraison(lignes[peuple + 1:])
            # Quatre-Temps : une grande initiale par leçon, « ## Lectio »
            lecons = [i for i, l in enumerate(lignes) if l.startswith('## Lectio') or l == 'Lectio']
            m[titre] = _oraison(lignes[1:min(lecons + [fins[0]])])
            if titre == 'oraison' and lecons:
                m['lecons'] = ' / '.join(l[2:].strip() for l in lignes[lecons[0]:fins[0]]
                                         if l.startswith('!!') and REFERENCE.match(l[2:]) and not l.startswith('!!Ps'))
            for n, (d, f) in enumerate(zip(debuts, fins[1:])):
                if titre == 'oraison':
                    memoires.append([re.sub(r'^!!Commemoratio\s*', '', lignes[d]).strip('! '), '', '', ''])
                if n < len(memoires):
                    memoires[n][('oraison', 'secrete', 'postcommunion').index(titre) + 1] = _oraison(lignes[d + 1:f])
        else:
            m[titre] = court(textes[0]) if textes else ''
    m['memoires'] = ' / '.join('|'.join(c) for c in memoires)
    return m


def main() -> None:
    annee, sortie, dossiers = sys.argv[1], Path(sys.argv[2]), [Path(d) for d in sys.argv[3:]]
    lignes = ['\t'.join(('date', 'messe', *PARTIES))]
    trois_messes = ('11-02', '11-03', '12-25')
    for page in sorted(dossiers[0].glob(f'{annee}-??-??.txt')):
        vues: list[dict] = []
        for dossier in dossiers if page.stem[5:] in trois_messes else dossiers[:2]:
            if (chemin := dossier / page.name).is_file():
                m = messe(chemin.read_text(encoding='utf-8', errors='replace'))
                if m not in vues:
                    vues.append(m)
                    lignes.append('\t'.join((page.stem, str(len(vues)), *(m.get(p, '') for p in PARTIES))))
    sortie.write_text('\n'.join(lignes) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
