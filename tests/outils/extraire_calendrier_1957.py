# -*- encoding:utf-8 -*-
"""
    Tire du texte du missel de 1957 (pdftotext) son calendrier, jour par jour.

    python -I tests/outils/extraire_calendrier_1957.py <missel.txt> <sortie.tsv>

    Rien n'est corrigé, sauf les capitales que la mise en page sépare (« S EPTEM D OLORUM ») et quelques lignes brouillées,
    inscrites dans RETOUCHES.
"""
import calendar
import re
import sys
from pathlib import Path

MOIS = 'JANUARIUS FEBRUARIUS MARTIUS APRILIS MAJUS JUNIUS JULIUS AUGUSTUS SEPTEMBER OCTOBER NOVEMBER DECEMBER'.split()
RETOUCHES = {'N2a4tidvivtaj t2is7. S.': '24 d vj 27 S.', 'Ange1orum': 'Angelorum', 'SsmiNominis': 'Ssmi Nominis', 'Marae Virg.': 'Mariae Virg.'}
HORS_CALENDRIER = re.compile(r'\s*(Missale Romanum 1957|C\. E\.|Dominica |Feria VI |Dominicae et Octavae|In anno bissextili|Festum S\. Gab|25 ;|'
                             r'Januario littera|25\.\s*$|$)')


def nettoyer(texte: str) -> str:
    texte = re.sub(r'\b([A-Z]) (?=[A-Z]{2,}\b)', r'\1', texte)
    return ' '.join(texte.split())


def extraire(texte: str):
    bornes = [re.search(rf'^\s*{nom}\s*$', texte, re.M).end() for nom in MOIS] + [texte.index('Haec Epacta 19 nigra')]
    for mois in range(1, 13):
        jours, dernier = {}, calendar.monthrange(2001, mois)[1]
        for ligne in texte[bornes[mois - 1]:bornes[mois]].splitlines():
            ligne, attendu = ligne.strip(), len(jours) + 1
            if HORS_CALENDRIER.match(ligne) or ligne in MOIS:
                continue
            m = re.match(rf'.{{0,30}}?(?:Kal\.|Prid\.|Non\.|Idib\.|[ivxj]+\.?) {attendu}(?: +(.*))?$', ligne)
            if m and attendu <= dernier:
                jours[attendu] = m[1] or ''
            else:
                jours[attendu - 1] += ' ' + ligne       # la suite d'une ligne trop longue
        assert len(jours) == dernier, (mois, jours)
        yield from ((f'{mois:02}-{j:02}', nettoyer(t)) for j, t in jours.items())


if __name__ == '__main__':
    texte = Path(sys.argv[1]).read_text(encoding='latin-1')
    texte = texte[texte.index('KALENDARIUM\n\nJANUARIUS'):]
    for brouille, clair in RETOUCHES.items():
        texte = texte.replace(brouille, clair)
    sortie = ''.join(f'{jour}\t{t}\n' for jour, t in extraire(texte))
    Path(sys.argv[2]).write_text('jour\ttexte\n' + sortie, encoding='utf-8', newline='\n')
