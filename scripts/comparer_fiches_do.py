# -*- encoding:utf-8 -*-
"""
    Compare les fiches françaises du projet aux données importées de Divinum Officium (rubriques 1960).
    Ne modifie aucune fiche : écrit un rapport et un tableau à valider.

    usage : python scripts/comparer_fiches_do.py

    doc/import/rapport.md        synthèse
    doc/import/corrections.csv   une ligne par correction proposée ; la colonne « decision » est à vous.
                                 Vos décisions sont conservées quand le script est relancé.
"""
import csv
import json
import re
import sys
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from controllers.CalendarCtrl import CalendarRom  # noqa: E402
from models.utils.file_parsers import parse_kv_document  # noqa: E402

FICHES = RACINE / 'models' / 'fr'
DONNEES = RACINE / 'models' / 'do' / '1960'
SORTIE = RACINE / 'doc' / 'import'
ANNEE_FIGEE = 2025  # année de l'ordo dont viennent les fiches du sanctoral
COLONNES = ['fichier', 'constat', 'titre_actuel', 'classe_actuelle', 'titre_propose', 'classe_proposee',
            'origine_du_titre', 'commemoration_actuelle', 'commemoration_proposee', 'titre_do', 'classe_do', 'source_do', 'decision']

# --- Lecture ----------------------------------------------------------------------------------


def donnees(nom: str) -> dict:
    return json.loads((DONNEES / f'{nom}.json').read_text(encoding='utf-8'))


def valeur(brut) -> str:
    return str(brut.get('_value', '') if isinstance(brut, dict) else brut or '').strip()


class Fiche:
    def __init__(self, chemin: Path) -> None:
        self.chemin = chemin
        self.nom = chemin.relative_to(FICHES).as_posix()
        self.champs = parse_kv_document(chemin.read_text(encoding='utf-8'))
        self.titre = valeur(self.champs.get('title'))
        self.classe = valeur(self.champs.get('degree'))
        self.occ = valeur(self.champs.get('occ'))
        office = self.champs.get('office')
        self.laudes = office.get('laudes', '') if isinstance(office, dict) else ''

    @property
    def memoires(self) -> list[str]:
        """Titres cités après « Commémoration : » ou « Mémoire : »."""
        m = re.search(r'(?:Commémoration|Mémoire)\s*:\s*(.+)', self.laudes, re.S)
        return [t.strip(' .\n') for t in m[1].split(';')] if m else []


# --- Rapprochement des titres -----------------------------------------------------------------

TEMPORAL = re.compile(
    r"\bDimanche\b|\bsemaine\b|Quatre-Temps|\bCendres\b|\bSaint$|de Pâques$|in Albis|Ascension|Pentecôte"
    r"|Sainte Trinité|Corps du Christ|Saint C.{0,2}ur de Jésus|Christ Roi|Nom de Jésus|Sainte Famille"
    r"|Fidèles Défunts", re.I)
COQUILLES = {'\x9c': 'œ', 'Très Sante ': 'Très Sainte '}
OCTAVE_DE_NOEL = {'12-29', '12-30', '12-31'}  # jours du temporal à date fixe : bien placés dans le sanctoral
MOTS_COMMUNS = set("""
    saint saints sainte saintes st ste ss stes bienheureuse bse vierge marie martyr martyre martyrs martyres eveque
    eveques confesseur confesseurs docteur eglise pape papes pontifes souverains abbe pretre veuve reine roi apotre
    apotres evangeliste compagnons ses fete notre seigneur jesus christ mere pere tres trois sept premier dans avec
    dame dedicace vigile commemoraison commemoration deuxieme
""".split())


def mots(titre: str) -> set[str]:
    simple = unicodedata.normalize('NFD', titre.lower().replace('œ', 'oe').replace('æ', 'ae'))
    simple = ''.join(c for c in simple if not unicodedata.combining(c))
    return {m for m in re.findall(r'[a-z]{3,}', simple) if m not in {'les', 'des', 'aux', 'une'}}


def meme_office(a: str, b: str) -> bool:
    """Vrai si les deux titres partagent un nom propre, ou à défaut l'essentiel de leurs mots."""
    ma, mb = mots(a), mots(b)
    propres_a, propres_b = ma - MOTS_COMMUNS, mb - MOTS_COMMUNS
    if propres_a and propres_b:
        # À défaut du même mot, la même orthographe à peu près : Mathias et Matthias, Patrice et Patrick
        return bool(propres_a & propres_b) or any(
            SequenceMatcher(None, x, y).ratio() > 0.82 for x in propres_a for y in propres_b)
    return len(ma & mb) >= 0.6 * min(len(ma), len(mb)) > 0


def en_toutes_lettres(titre: str) -> str:
    for abrege, complet in {r'\bSs[.,]': 'Saints', r'\bStes\b': 'Saintes', r'\bSte\b': 'Sainte', r'\bS\.': 'Saint',
                            r'\bBse\b': 'Bienheureuse'}.items():
        titre = re.sub(abrege, complet, titre)
    return titre.replace('’', "'")


# --- Constats ---------------------------------------------------------------------------------

def ligne(fiche: Fiche, constat: str, titre: str, classe: int, origine: str, do: dict | None) -> dict:
    return dict(zip(COLONNES, [
        fiche.nom, constat, fiche.titre.replace('\x9c', '□'), fiche.classe, titre, str(classe), origine, '', '',
        (do['titre'] or do['titre_latin']) if do else '', str(do['classe']) if do else '',
        do['source'] if do else '', '']))


def corriger_sanctoral(fiche: Fiche, entrees: list[dict]) -> dict | None:
    """Correction proposée pour une fiche du sanctoral, commémoraisons comprises, ou None si elle concorde."""
    correction = examiner_sanctoral(fiche, entrees)
    if correction is None:
        titre = fiche.titre
        for faute, juste in COQUILLES.items():
            titre = titre.replace(faute, juste)
        constat = 'coquille' if titre != fiche.titre else 'commémoraison de 2025'
        correction = ligne(fiche, constat, titre, int(fiche.classe), 'fiche', entrees[0] if entrees else None)
    # Les Sept Douleurs hors du 15 septembre : vendredi de la Passion
    gardees = [m for m in fiche.memoires if not TEMPORAL.search(m) and m != correction['titre_propose']
               and not ('Sept Douleurs' in m and fiche.chemin.stem != '09-15')]
    if correction['constat'] == 'simple mémoire' and not any(meme_office(fiche.titre, m) for m in gardees):
        gardees.insert(0, fiche.titre)
    correction['commemoration_actuelle'] = '; '.join(fiche.memoires)
    correction['commemoration_proposee'] = '; '.join(gardees)
    if correction['constat'] == 'commémoraison de 2025' and gardees == fiche.memoires:
        return None
    return correction


def commemoraisons_absentes(fiche: Fiche, entrees: list[dict]) -> str | None:
    """Saints que DO commémore ce jour-là et que la fiche ne nomme pas."""
    nommes = [n for n in (fiche.titre, *fiche.memoires) if n != 'Férie']
    saints = [e['titre'] or e['titre_latin'] for e in entrees if 'Feria' not in e['rang']]
    absents = [s for s in saints if not any(meme_office(s, n) for n in nommes)]
    # Autant de saints des deux côtés : c'est le nom qui diffère, pas un oubli
    return f"{fiche.chemin.stem} {', '.join(absents)}" if absents and len(saints) > len(nommes) else None


def examiner_sanctoral(fiche: Fiche, entrees: list[dict]) -> dict | None:
    """Titre et classe d'une fiche du sanctoral."""
    jour = fiche.chemin.stem
    # En 1960, un simple n'est plus qu'une commémoraison : le jour est une férie
    office = next((e for e in entrees[:1] if e['valeur'] >= 2 and 'omme' not in e['rang']), None)
    if jour in OCTAVE_DE_NOEL:
        return None if fiche.classe == '2' else ligne(fiche, 'classe', fiche.titre, 2, 'fiche', None)

    if office:
        titre_do, classe = office['titre'] or office['titre_latin'], office['classe']
        if meme_office(fiche.titre, titre_do) and not (
                TEMPORAL.search(fiche.titre) and not TEMPORAL.search(titre_do)):
            if fiche.classe == str(classe):
                return None
            return ligne(fiche, 'classe', fiche.titre, classe, 'fiche', office)
        sien = next((m for m in fiche.memoires if meme_office(m, titre_do)), None)
        constat = 'figé sur 2025' if TEMPORAL.search(fiche.titre) else 'titre différent'
        return ligne(fiche, constat, sien or en_toutes_lettres(titre_do), classe,
                     'votre commémoration' if sien else 'DO', office)

    memoire = entrees[0] if entrees else None
    if fiche.titre == 'Férie':
        return None if fiche.classe == '4' else ligne(fiche, 'classe', 'Férie', 4, 'fiche', memoire)
    if TEMPORAL.search(fiche.titre):
        return ligne(fiche, 'figé sur 2025', 'Férie', 4, 'règle', memoire)
    if any(meme_office(fiche.titre, e['titre'] or e['titre_latin']) for e in entrees if 'Feria' not in e['rang']):
        return ligne(fiche, 'simple mémoire', 'Férie', 4, 'règle', memoire)
    return ligne(fiche, 'titre différent', 'Férie', 4, 'règle', memoire)


def code_do(identifiant: str) -> str | None:
    """Code DO d'une fiche du temporal : « sun_lent_1 » -> « Quad1-0 »."""
    jours = {'sun': 0, 'mon': 1, 'tue': 2, 'wed': 3, 'wen': 3, 'thu': 4, 'thur': 4, 'fri': 5, 'sat': 6}
    fixes = {'1': 'Epi1-0', 'septuagesima': 'Quadp1-0', 'sexagesima': 'Quadp2-0', 'quinquagesima': 'Quadp3-0',
             'ash_wednesday': 'Quadp3-3', 'ash_thursday': 'Quadp3-4', 'ash_friday': 'Quadp3-5',
             'ash_saturday': 'Quadp3-6', 'easter_sunday': 'Pasc0-0', 'sun_easter': 'Pasc1-0',
             'mon_rogations': 'Pasc5-1', 'tue_rogations': 'Pasc5-2', 'wed_rogations': 'Pasc5-3',
             'thur_ascension': 'Pasc5-4', 'pentecost': 'Pasc7-0', 'thur_corpus_christi': 'Pent01-4',
             'vigil_pentecost': 'Pasc6-6', 'sacred_heart': 'Pent02-5', 'sun_christmas': 'Nat1-0',
             'holy_name': 'Nat2-0', 'christ_king': 'Sancti/10-DUr',
             'sat_bmv': 'Sancti/07-16sab'}
    if identifiant in fixes:
        return fixes[identifiant]
    jour, _, reste = identifiant.partition('_')
    if m := re.fullmatch(r'(advent|epi|lent|easter|pentecost)_(\d+)', reste):
        n = int(m[2])
        if m[1] == 'pentecost':
            return f'Pent{n:02d}-0' if n <= 24 else None
        return {'advent': 'Adv', 'epi': 'Epi', 'lent': 'Quad', 'easter': 'Pasc'}[m[1]] + f'{n}-{jours[jour]}'
    prefixe = {'easter': 'Pasc0', 'pentecost': 'Pasc7', '4tps_advent': 'Adv3', '4tps_pentecost': '093'}[reste]
    return f'{prefixe}-{jours[jour]}'


def examiner_temporal(fiche: Fiche, temporal: dict, titres_2025: dict[str, Fiche]) -> dict | None:
    code = code_do(fiche.chemin.stem)
    if code is None:
        return None
    do = temporal[code]
    if re.fullmatch(r'Adv4-[1-5]', code):  # du 19 au 23 décembre : 2e classe, DO l'applique selon la date
        do = do | {'classe': 2}
    if fiche.titre and fiche.classe == str(do['classe']):
        return None
    constat = 'classe' if fiche.titre else 'fiche vide'
    sanctoral = titres_2025.get(fiche.chemin.stem)
    if sanctoral and TEMPORAL.search(sanctoral.titre):
        return ligne(fiche, constat, sanctoral.titre, do['classe'], sanctoral.nom, do)
    if fiche.titre:
        return ligne(fiche, constat, fiche.titre, do['classe'], 'fiche', do)
    return ligne(fiche, 'fiche vide', en_toutes_lettres(do['titre'] or do['titre_latin']), do['classe'], 'DO', do)


# --- Rapport ----------------------------------------------------------------------------------

def tableau(lignes: list[dict]) -> list[str]:
    sortie = ['| Fiche | Aujourd\'hui | Proposé | Classe | Origine du titre | Commémoraison proposée |',
              '|---|---|---|---|---|---|']
    for l in lignes:
        classe = l['classe_proposee'] if l['classe_actuelle'] == l['classe_proposee'] else \
            f"{l['classe_actuelle'] or '–'} → {l['classe_proposee']}"
        sortie.append(f"| {l['fichier']} | {l['titre_actuel'] or '*(vide)*'} | {l['titre_propose']} | {classe} "
                      f"| {l['origine_du_titre']} | {l['commemoration_proposee']} |")
    return sortie


def main() -> None:
    # Le Christ-Roi est au sanctoral dans DO, sans date fixe
    sanctoral_do, temporal_do = donnees('sanctoral'), donnees('temporal') | donnees('mobiles')
    martyrologe_do = donnees('martyrologe')
    toutes = [Fiche(p) for p in sorted((FICHES / 'Sanctoral').glob('*/*.txt'))]
    sanctoral = [f for f in toutes if f.chemin.parent.name == f.chemin.stem[:2]]
    mal_rangees = [f for f in toutes if f not in sanctoral]
    temporal = [Fiche(p) for p in sorted((FICHES / 'Temporal').glob('*.txt'))]

    par_jour = {f.chemin.stem: f for f in sanctoral}
    titres_2025 = {str(i): par_jour[d[5:]] for d, i in CalendarRom().date_to_id_map(ANNEE_FIGEE).items()
                   if d[5:] in par_jour}

    corrections = [c for f in sanctoral if (c := corriger_sanctoral(f, sanctoral_do.get(f.chemin.stem, [])))]
    oubliees = [o for f in sanctoral if (o := commemoraisons_absentes(f, sanctoral_do.get(f.chemin.stem, [])))]
    corrections += [c for f in temporal if (c := examiner_temporal(f, temporal_do, titres_2025))]

    SORTIE.mkdir(parents=True, exist_ok=True)
    fichier_csv = SORTIE / 'corrections.csv'
    if fichier_csv.exists():
        with open(fichier_csv, encoding='utf-8-sig', newline='') as f:
            decisions = {l['fichier']: l['decision'] for l in csv.DictReader(f, delimiter=';') if l['decision'].strip()}
        for c in corrections:
            c['decision'] = decisions.pop(c['fichier'], '')
        if decisions:
            sys.exit(f'Décisions sans correction correspondante, rien n\'est écrit : {decisions}')
    # utf-8-sig et « ; » : le fichier s'ouvre directement dans un tableur en français
    with open(fichier_csv, 'w', encoding='utf-8-sig', newline='') as f:
        sortie = csv.DictWriter(f, COLONNES, delimiter=';')
        sortie.writeheader()
        sortie.writerows(corrections)

    a_remplir = [f.chemin.stem for f in sanctoral if 'compléter' in valeur(f.champs.get('martirologe')).lower()]
    sans_texte = [j for j in a_remplir if not martyrologe_do[j]['texte']]
    incomplets = {j: m['manquants'] for j, m in martyrologe_do.items() if m['manquants']}
    sans_fiche = {c: d for c, d in temporal_do.items() if d['classe'] <= 3 and not re.match(r'Nat\d\d|Adv4-6|Sancti/(?!10-DU)', c)
                  and c not in {code_do(f.chemin.stem) for f in temporal}}
    codes = Counter(f.occ or '(vide)' for f in temporal)
    compte = Counter((c['fichier'].split('/')[0], c['constat']) for c in corrections)
    commit = json.loads((DONNEES.parent / 'source.json').read_text(encoding='utf-8'))['commit']

    r = ['# Fiches du projet comparées à Divinum Officium', '',
         f'Rubriques 1960. Divinum Officium au commit `{commit[:8]}`. '
         'Rapport généré par `scripts/comparer_fiches_do.py` ; aucune fiche n\'est modifiée.', '',
         '## Synthèse', '', '| Dossier | Constat | Fiches |', '|---|---|---|']
    for dossier, fiches in (('Sanctoral', sanctoral), ('Temporal', temporal)):
        total = sum(n for (d, _), n in compte.items() if d == dossier)
        r.append(f'| {dossier} | concordent | {len(fiches) - total} |')
        r += [f'| {dossier} | {constat} | {n} |' for (d, constat), n in compte.most_common() if d == dossier]
    r += ['', '## Comment valider', '',
          'Ouvrir `corrections.csv` dans un tableur et remplir la colonne `decision` :', '',
          '- vide : la proposition est acceptée ;', '- `non` : la fiche reste comme elle est ;',
          '- tout autre texte : il devient le titre.', '',
          '« votre commémoration » signifie que le titre proposé vient de votre propre fiche, ligne `##laudes`.']
    legendes = {
        'figé sur 2025': 'La fiche porte le nom du jour tombé à cette date en 2025. Faux les autres années.',
        'titre différent': 'Le titre ne ressemble pas à celui de Divinum Officium. À regarder un par un.',
        'classe': 'Le titre concorde, la classe non. Le titre proposé est celui de votre ordo de 2025 quand il existe.',
        'commémoraison de 2025': 'Titre et classe justes, mais la fiche commémore un jour mobile de 2025.',
        'coquille': 'Faute de frappe ou caractère invisible (noté □).',
        'simple mémoire': 'En 1960 ce jour est une férie avec commémoraison. La plupart de vos fiches écrivent déjà '
                          '« Férie », classe 4, et la commémoration dans `##laudes`.',
        'fiche vide': 'Titre repris de votre fiche du sanctoral pour 2025 quand elle existe.',
    }
    for constat, legende in legendes.items():
        lignes = [c for c in corrections if c['constat'] == constat]
        if lignes:
            r += ['', f'## {constat[0].upper()}{constat[1:]} ({len(lignes)})', '', legende, ''] + tableau(lignes)

    r += ['', '## Autres constats', '',
          f'- Martyrologes à remplir : {len(a_remplir)}, dont {len(sans_texte)} sans texte français dans Divinum Officium.',
          f'- Éloges non traduits en français : {incomplets or "aucun"}.',
          f'- Codes `#occ` du temporal : {dict(codes.most_common())}. La matrice ne connaît pas `f3` '
          '(elle attend `f3C` pour le Carême, `f3A` pour l\'Avent).',
          f'- Commémoraisons de Divinum Officium absentes de vos fiches : {" ; ".join(oubliees) or "aucune"}.',
          '- Fiches du temporal sans emploi : ' +
          ', '.join(f.nom for f in temporal if code_do(f.chemin.stem) is None) + '.',
          '- Fiches diocésaines et nationales : non comparées, Divinum Officium ne les contient pas.',
          '- Du 17 au 23 décembre, les féries de l\'Avent sont de 2e classe : cela dépend de la date, pas de la fiche.']
    if sans_fiche:
        r += ['', f'### Jours du temporal sans fiche ({len(sans_fiche)})', '',
              'Offices de 1re, 2e ou 3e classe dont le projet n\'a pas de fiche. Votre titre de 2025 figure parfois dans '
              'le sanctoral : il faut créer ces fiches avant de le remplacer par « Férie ».', '',
              '| Code DO | Titre DO | Classe |', '|---|---|---|',
              *(f"| {c} | {d['titre'] or d['titre_latin']} | {d['classe']} |" for c, d in sans_fiche.items())]
    r += ['', f'### Fiches mal rangées ({len(mal_rangees)})', '',
          'Elles portent une date de janvier dans le dossier d\'un autre mois et ne sont jamais lues.', '',
          '| Fiche | Titre | Face à la fiche de janvier |', '|---|---|---|']
    for f in mal_rangees:
        vraie = par_jour[f.chemin.stem].champs
        differents = [k for k in sorted(set(f.champs) | set(vraie)) if f.champs.get(k) != vraie.get(k)]
        r.append(f'| {f.nom} | {f.titre} | {"identique" if not differents else "diffère : " + ", ".join(differents)} |')
    (SORTIE / 'rapport.md').write_text('\n'.join(r) + '\n', encoding='utf-8', newline='\n')

    for (dossier, constat), n in sorted(compte.items()):
        print(f'{dossier} : {constat} : {n}')


if __name__ == '__main__':
    main()
