# -*- encoding:utf-8 -*-
"""
    Importe les données de Divinum Officium (DO) dans models/do/. Ne touche à aucune fiche du projet.

    usage : python scripts/import_divinum_officium.py <copie locale du dépôt DO>

    models/do/source.json              commit DO, versions, entrées écartées
    models/do/<rubrique>/sanctoral.json   MM-JJ -> office du jour, puis commémoraisons
    models/do/<rubrique>/temporal.json    code DO (Adv1-0, Quad3-2…) -> office
    models/do/<rubrique>/mobiles.json     fêtes du sanctoral sans date fixe
    Et pour les rubriques dont les heures et la messe se calculent (AVEC_TEXTES) :
    models/do/<rubrique>/offices.json     fichier DO -> parties de l'office : antiennes, psaumes, leçons, hymnes…
                                          « careme » et « pascal » : parties qui changent en ces temps ;
                                          « jour » : le jour même de la fête
    models/do/<rubrique>/messes.json      fichier DO -> parties de la messe : introït, oraisons, références des lectures…
                                          « careme » et « pascal » comme ci-dessus
    models/do/<rubrique>/psautier.json    psautier et ordinaire : jour de la semaine et temps liturgique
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

from models.utils import do_messes, missel_1939  # noqa: E402
from models.utils.do_offices import dimanche_commemore, lien, parties, psautier, suffrages  # noqa: E402
from models.utils.do_parser import DepotDesMesses, DepotDO, ErreurDO, commun_pascal  # noqa: E402

SORTIE = RACINE / 'models' / 'do'
RUBRIQUES = {
    '1888': 'Tridentine - 1888',
    '1906': 'Tridentine - 1906',
    '1939': 'Divino Afflatu - 1939',
    '1954': 'Divino Afflatu - 1954',
    '1955': 'Reduced - 1955',
    '1960': 'Rubrics 1960 - 1960',
}
AVEC_TEXTES = ('1939', '1954', '1955', '1960')      # rubriques dont les heures et la messe se calculent
AVANT_1955 = ('1939', '1954')
# Fichiers que Divinum Officium n'emploie pas en 1955 : ce que le missel de 1957 garde (voir Ordo1955), et les dimanches
# après la Fête-Dieu et après le Sacré-Cœur tels qu'ils se disaient dans l'octave (voir Office1955)
AJOUTES = {'1955': {'Sancti/06-28r', 'Tempora/Pent02-0', 'Tempora/Pent03-0'}}
# Secrètes où Divinum Officium renvoie au mauvais commun (celui d'un martyr, d'une vierge martyre). Le missel de 1957 donne
# une autre prière, que Divinum Officium a ailleurs
SECRETES = {'Sancti/05-06': 'Commune/C2a', 'Sancti/08-18r': 'Sancti/12-27'}
# Répons que DO renvoie au cinquième au lieu du sixième (RB XXVII, 6 : les répons du mois reviennent chaque dimanche)
REPONS = {('Tempora/084-0', 'Responsory6'): 'Tempora/081-0'}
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


def temps_du_fichier(nom: str) -> str:
    """Temps liturgique d'un fichier du temporal, tel que les conditions de DO le nomment."""
    code = nom.partition('/')[2]
    for debut, temps in {'Adv': 'Adventus', 'Nat': 'Nativitatis', 'Quadp': 'Septuagesimæ', 'Quad5': 'Passionis',
                         'Quad6': 'Passionis', 'Quad': 'Quadragesimæ', 'Pasc0': 'Octava Paschæ',
                         'Pasc7': 'Octava Pentecostes', 'Pasc6': 'Octava Ascensionis',
                         'Pasc': 'post Octavam Paschæ', 'Pent': 'post Pentecosten'}.items():
        if code.startswith(debut):
            return temps
    return ''


def importer_offices(depot: DepotDO, rubrique: str, tables: dict) -> tuple[dict, dict]:
    """Parties de tous les offices du calendrier, des communs et des lectures d'août à novembre ; psautier."""
    version = RUBRIQUES[rubrique]
    a_lire = {e['source'] for l in tables['sanctoral'].values() for e in l} | AJOUTES.get(rubrique, set())
    a_lire |= {e['source'] for t in ('temporal', 'mobiles') for e in tables[t].values()}
    latin = depot.www / 'horas' / 'Latin'
    a_lire |= {f'Tempora/{p.stem}' for p in (latin / 'Tempora').glob('*.txt')
               if re.fullmatch(r'(?:0[89]|1[01])\d-\d|Nat\d\d|Epi1-0a|Quad5-5', p.stem)}
    if rubrique in AVANT_1955:
        a_lire.add('Tempora/Quad5-5Feria')      # la férie dont les Sept Douleurs font mémoire
    a_lire |= {f'Commune/{p.stem}' for p in (latin / 'Commune').glob('C*.txt') if re.match(r'C\d', p.stem)}

    def contexte(temps: str, jour: str = '') -> dict:
        return {'tempore': temps, 'feria': '0', 'die': jour, 'ad': '', 'commune': ''}

    offices = {}
    while a_lire:
        nom = min(a_lire)
        a_lire.discard(nom)
        if nom in offices:
            continue
        office = {'titre': depot.fiche(nom, version)['titre'] if depot.section(nom, 'Rank', version)[0] else None,
                  'lien': lien(depot, nom, version),
                  'parties': parties(depot, nom, version, contexte(temps_du_fichier(nom)))}
        if not nom.startswith('Tempora'):
            for cle, temps, premier, dernier in (('careme', 'Quadragesimæ', '01-18', '04-24'),
                                                 ('pascal', 'post Octavam Paschæ', '03-22', '06-19')):
                # Une fête à date fixe ne tombe en ces temps qu'entre ces dates
                if (jour := re.match(r'Sancti/(\d\d-\d\d)', nom)) and not premier <= jour[1] <= dernier:
                    continue
                autres = parties(depot, nom, version, contexte(temps))
                if change := {s: p for s, p in autres.items() if p != office['parties'].get(s)}:
                    office[cle] = change
        if nom == 'Sancti/01-06':  # le jour de la fête et non dans les offices qui en dépendent
            autres = parties(depot, nom, version, contexte('', 'Epiphaniæ'))
            office['jour'] = {s: p for s, p in autres.items() if p != office['parties'].get(s)}
        if nom == 'Tempora/Pent23-0' and rubrique in AVANT_1955:  # ses leçons du deuxième nocturne, s'il est avancé au samedi
            autres = parties(depot, nom, version, contexte(temps_du_fichier(nom)) | {'feria': '7'})
            office['jour'] = {s: p for s, p in autres.items() if p != office['parties'].get(s)}
        offices[nom] = office
        if office['lien']:
            a_lire |= {f for f in (office['lien'][1], commun_pascal(office['lien'][1])) if depot.existe(f)}

    for (nom, section), source in REPONS.items():
        offices[nom]['parties'][section] = offices[source]['parties'][section]
    if rubrique == '1939':
        missel_1939.corriger_offices(offices)
    if rubrique in (*AVANT_1955, '1955'):
        nom = 'Tempora/Pent01-0'
        offices[f'{nom}a'] = {'titre': None, 'lien': None, 'parties': dimanche_commemore(
            depot, nom, version, contexte(temps_du_fichier(nom)))}

    livre = {}
    for nom in ('Psalmi/Psalmi major', 'Psalmi/Psalmi matutinum', 'Psalmi/Psalmi minor', 'Special/Major Special',
                'Special/Matutinum Special', 'Special/Minor Special', 'Special/Prima Special'):
        livre[nom.split('/')[1]] = psautier(depot, f'Psalterium/{nom}', version, contexte(''))
        samedi = psautier(depot, f'Psalterium/{nom}', version, contexte('') | {'feria': '7'})
        livre[nom.split('/')[1]] |= {f'{s} samedi': p for s, p in samedi.items() if p != livre[nom.split('/')[1]].get(s)}
    if rubrique in AVANT_1955:
        livre['Suffrages'] = suffrages(depot, version, contexte(''))
    # Cantiques : « (Canticum David * 1 Par. 29:10-13) »
    livre['Cantiques'] = {}
    for n in range(210, 234):
        if chemin := next((latin / 'Psalterium' / 'Psalmorum').glob(f'Psalm{n}.txt'), None):
            if m := re.match(r'\((.*?) \* (.*)\)', depot.lire(chemin)[0]):
                livre['Cantiques'][str(n)] = f'{m[1]}, {m[2]}'
    return dict(sorted(offices.items())), livre


def contexte_de_messe(temps: str) -> dict:
    return {'tempore': temps, 'feria': '0', 'die': '', 'ad': 'missam', 'commune': '', 'missa': '1'}


def importer_messes(depot: DepotDesMesses, rubrique: str, offices: dict) -> dict:
    """Parties des messes de tous les offices importés, des messes qu'ils ne nomment pas et des communs."""
    version = RUBRIQUES[rubrique]
    a_lire = {nom for nom in offices if not re.match(r'Tempora/\d(?!93)', nom)}  # 081-0… : lectures de matines
    latin = depot.www / 'missa' / 'Latin'
    a_lire |= {f'{p.parent.name}/{p.stem}' for p in latin.glob('*/*.txt')
               if re.fullmatch(r'PentEpi\d-\d|Pent01-0a|(?:12-25|11-02|Quad6-4r)m\d', p.stem)}
    # Messe des Rogations ; collectes pour la Propagation de la foi et pour le pape
    a_lire |= {'Tempora/Pasc5-1', 'Commune/Propaganda', 'Commune/Coronatio'}

    messes = {}
    while a_lire:
        nom = min(a_lire)
        a_lire.discard(nom)
        if nom in messes:
            continue

        def lire(temps: str) -> dict:
            parties = do_messes.parties(depot, nom, version, contexte_de_messe(temps))
            if source := SECRETES.get(nom):
                parties['Secreta'] = do_messes.parties(depot, source, version, contexte_de_messe(''))['Secreta']
            return parties

        messe = {'lien': lien(depot, nom, version), 'parties': lire(temps_du_fichier(nom))}
        if not nom.startswith('Tempora'):
            for cle, temps in (('careme', 'Quadragesimæ'), ('pascal', 'post Octavam Paschæ')):
                if change := {s: p for s, p in lire(temps).items() if p != messe['parties'].get(s)}:
                    messe[cle] = change
        messes[nom] = messe
        if messe['lien']:
            if (pape := re.search(r'\bvide (C\db)\b', messe['parties'].get('Rule', ''))) and re.fullmatch(r'Commune/C\da?', messe['lien'][1]):
                messe['lien'][1] = f'Commune/{pape[1]}'     # saint Grégoire le Grand, saint Marc : messe des Papes
                if noms := offices.get(nom, {}).get('parties', {}).get('Name'):
                    messe['parties'].setdefault('Name', noms)
            a_lire |= {f for f in (messe['lien'][1], commun_pascal(messe['lien'][1])) if depot.existe(f)}
    if rubrique in AVANT_1955:
        messes['Ordo/Suffragium'] = {'lien': None, 'parties': do_messes.oraisons_du_temps(depot, version, contexte_de_messe(''))}
    if rubrique == '1939':
        missel_1939.corriger_messes(messes)
    return dict(sorted(messes.items()))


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

    for rubrique in AVEC_TEXTES:
        tables = resultats[rubrique]
        tables['offices'], tables['psautier'] = importer_offices(depot, rubrique, tables)
        tables['messes'] = importer_messes(DepotDesMesses(sys.argv[1]), rubrique, tables['offices'])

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
