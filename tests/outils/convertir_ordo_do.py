# -*- encoding:utf-8 -*-
"""
    Convertit une page annuelle de kalendar.pl (Divinum Officium) en fichier TSV.
    Outil de maintenance : ni l'application ni les tests ne l'utilisent.

    usage : python -I tests/outils/convertir_ordo_do.py page.html sortie.tsv
"""
import html
import re
import sys
from pathlib import Path

COLONNES = ('date', 'origine', 'titre', 'rang', 'complement', 'autre', 'indications')


def texte(fragment: str) -> str:
    fragment = re.sub(r'<br\s*/?>', ' ', fragment, flags=re.I)
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', '', fragment)).split())


def lignes(page: str):
    for ligne in re.findall(r'<TR><TD.*?</TR>', page, re.S):
        jour = re.search(r"callbrevi\('(\d\d)-(\d\d)-(\d{4})'\)", ligne)
        cellules = re.findall(r'<TD[^>]*>(.*?)</TD>', ligne, re.S)
        if not jour or len(cellules) != 5:
            raise ValueError(f'Ligne non reconnue : {ligne[:200]}')
        # L'office du jour est la cellule en gras : temporal (1) ou sanctoral (2)
        gagnantes = [i for i in (1, 2) if re.match(r'\s*<B>', cellules[i])]
        if len(gagnantes) != 1:
            raise ValueError(f'Office du jour introuvable : {ligne[:200]}')
        i = gagnantes[0]
        titre, rang, complement = re.match(
            r'\s*<B>(.*?)</B>\s*<FONT[^>]*>(.*?)</FONT>(.*)', cellules[i], re.S).groups()
        mois, quantieme, annee = jour.groups()
        yield (f'{annee}-{mois}-{quantieme}', 'temporal' if i == 1 else 'sanctoral',
               texte(titre), texte(rang), texte(complement),
               texte(cellules[3 - i]), texte(cellules[3]))


def main() -> None:
    source, sortie = map(Path, sys.argv[1:3])
    resultat = ['\t'.join(COLONNES)]
    resultat += ['\t'.join(valeurs) for valeurs in lignes(source.read_text(encoding='utf-8'))]
    sortie.write_text('\n'.join(resultat) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
