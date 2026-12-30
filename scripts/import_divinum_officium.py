# -*- encoding:utf-8 -*-
"""
    Importe les données de Divinum Officium (DO) dans models/do/. Ne touche à aucune fiche du projet.

    usage : python scripts/import_divinum_officium.py <copie locale du dépôt DO>

    models/do/source.json              commit DO, versions, entrées écartées
    models/do/<rubrique>/sanctoral.json   MM-JJ -> office du jour, puis commémoraisons
    models/do/<rubrique>/temporal.json    code DO (Adv1-0, Quad3-2…) -> office
    models/do/<rubrique>/mobiles.json     fêtes du sanctoral sans date fixe
    models/do/1960/martyrologe.json       MM-JJ -> martyrologe français
                                          02-29 est le jour intercalaire : DO le lit le 24 février des années
                                          bissextiles et décale d'un jour les 24 à 28 ; sans éloge en 1960

    Ces fichiers sont générés : ne pas les corriger à la main.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from models.utils.do_parser import DepotDO, ErreurDO  # noqa: E402

SORTIE = RACINE / 'models' / 'do'
RUBRIQUES = {
    '1888': 'Tridentine - 1888',
    '1906': 'Tridentine - 1906',
    '1939': 'Divino Afflatu - 1939',
    '1954': 'Divino Afflatu - 1954',
    '1955': 'Reduced - 1955',
    '1960': 'Rubrics 1960 - 1960',
}
# 093-3/5/6 : Quatre-Temps de septembre ; Nat1-0, Nat2-0 : dimanches du temps de Noël
CODES_TEMPORAL = re.compile(r'(?:Adv|Epi|Quadp?|Pasc|Pent)\d+-\d|Nat\d-0|Nat\d\d|093-[356]')


def classe_1960(valeur: float) -> int:
    """Classe (1 à 4) d'après la valeur du rang : rankname() et [Festa] (rubrica 196) dans DO."""
    if valeur in (4.9, 4.95):  # féries de 2e classe, vigile de l'Ascension
        return 2
    return 1 if valeur >= 6 else 2 if valeur >= 5 else 3 if valeur >= 2 else 4


def importer(depot: DepotDO, rubrique: str) -> tuple[dict, list[str]]:
    version, ecartes = RUBRIQUES[rubrique], []

    def fiche(nom: str) -> dict:
        resultat = depot.fiche(nom, version)
        if rubrique == '1960':
            resultat['classe'] = classe_1960(resultat['valeur'])
        return resultat

    calendrier = depot.calendrier(version)
    sanctoral = {jour: [fiche(f) for f in fichiers] for jour, fichiers in calendrier.items()}

    remplacements = depot.temporal_permanent(version)
    temporal = {}
    for chemin in sorted((depot.www / 'horas' / 'Latin' / 'Tempora').glob('*.txt')):
        if CODES_TEMPORAL.fullmatch(chemin.stem):
            nom = remplacements.get(f'Tempora/{chemin.stem}', f'Tempora/{chemin.stem}').split('~')[0]
            if nom != 'XXXXX':
                temporal[chemin.stem] = fiche(nom)

    mobiles = {}
    for nom in sorted(depot.fichiers_transferes(version) - {f for l in calendrier.values() for f in l}):
        try:
            mobiles[nom] = fiche(nom)
        except ErreurDO as erreur:
            ecartes.append(f'{rubrique} : {erreur}')
    return {'sanctoral': sanctoral, 'temporal': temporal, 'mobiles': mobiles}, ecartes


def ecrire(chemin: Path, donnees: dict) -> None:
    """Une entrée par ligne : les différences entre deux imports restent lisibles."""
    lignes = [f'{json.dumps(cle)}: {json.dumps(valeur, ensure_ascii=False)}' for cle, valeur in donnees.items()]
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text('{\n' + ',\n'.join(lignes) + '\n}\n', encoding='utf-8', newline='\n')


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    depot = DepotDO(sys.argv[1])
    commit = subprocess.run(['git', '-C', sys.argv[1], 'rev-parse', 'HEAD'],
                            capture_output=True, text=True, check=True).stdout.strip()

    # Tout est lu avant la première écriture : une erreur ne laisse pas un import à moitié fait
    resultats, ecartes = {}, []
    for rubrique in RUBRIQUES:
        resultats[rubrique], rejets = importer(depot, rubrique)
        ecartes += rejets
    jours = sorted(p.stem for p in (depot.www / 'horas' / 'Latin' / 'Martyrologium').glob('[0-1]?-??.txt'))
    resultats['1960']['martyrologe'] = {j: depot.martyrologe(j, RUBRIQUES['1960']) for j in jours}

    for rubrique, tables in resultats.items():
        for nom, donnees in tables.items():
            ecrire(SORTIE / rubrique / f'{nom}.json', donnees)
            print(f'{rubrique}/{nom} : {len(donnees)} entrées')
    ecrire(SORTIE / 'source.json', {
        'depot': 'https://github.com/DivinumOfficium/divinum-officium', 'commit': commit, 'licence': 'MIT',
        'rubriques': RUBRIQUES, 'ecartes': ecartes,
    })


if __name__ == '__main__':
    main()
