# -*- encoding:utf-8 -*-
"""
    Applique aux fiches les corrections validées dans doc/import/corrections.csv, remplit les martyrologes
    « À compléter » avec le texte français de Divinum Officium et crée les fiches du temporal qui manquent.

    usage : python scripts/appliquer_corrections_do.py

    Tout est calculé et vérifié avant la première écriture : si une fiche n'est plus dans l'état décrit
    par le tableau, rien n'est écrit. Chaque valeur remplacée est notée dans doc/import/journal.csv.
    Relancer ensuite comparer_fiches_do.py, qui met le tableau à jour.
"""
import csv
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / 'scripts'))

from comparer_fiches_do import FICHES, SORTIE, code_do, donnees, en_toutes_lettres  # noqa: E402

A_COMPLETER = 'À compléter avec le texte du martyrologe.'
BLANC, ROUGE, VERT, VIOLET = '0', '1', '2', '3'  # models/fr/Color

# Codes d'occurrence et de concurrence, couleur. Les couleurs viennent de liturgical_color() de DO.
# Rogations : DO donne le violet de la messe ; l'office est celui du temps pascal, la couleur reste à décider.
CODES = {
    '1': ('D2', 'D2', BLANC),
    'septuagesima': ('D2', 'D2', VIOLET), 'sexagesima': ('D2', 'D2', VIOLET), 'quinquagesima': ('D2', 'D2', VIOLET),
    'ash_wednesday': ('f1', 'f1', VIOLET), 'easter_sunday': ('D1', 'D1', BLANC), 'sun_easter': ('D1', 'D1', BLANC),
    **{f'{j}_easter': ('O1', '', BLANC) for j in ('mon', 'tue', 'wed', 'thur', 'fri', 'sat')},
    **{f'sun_easter_{n}': ('D2', 'D2', BLANC) for n in range(2, 7)},
    'mon_rogations': ('f4', 'f4', ''), 'tue_rogations': ('f4', 'f4', ''), 'wed_rogations': ('V2', '', BLANC),
    'thur_ascension': ('F1U', 'F1', BLANC), 'thur_corpus_christi': ('F1U', 'F1', BLANC),
    'pentecost': ('D1', 'D1', ROUGE), 'fri_4tps_pentecost': ('f2', 'f2', VIOLET),
}
# Fiches du temporal à créer : identifiant -> titre, classe, codes, couleur, contenu propre
NOUVELLES = {
    'sun_christmas': ("Dimanche dans l'Octave de la Nativité", 2, 'D2', 'D2', BLANC, {}),
    'holy_name': ('Très Saint Nom de Jésus', 2, 'F2U', 'F2', BLANC, {}),
    'vigil_pentecost': ('Samedi en la Vigile de la Pentecôte', 1, 'V1', '', ROUGE, {}),
    'sacred_heart': ('Fête du Très Saint Cœur de Jésus', 1, 'F1U', 'F1', BLANC, {}),
    'christ_king': ('Notre-Seigneur Jésus-Christ Roi', 1, 'F1U', 'F1', BLANC, {}),
}
# Contenu propre du Saint Nom de Jésus, saisi au 5 janvier parce qu'il y tombait en 2025
DEPLACEMENT = ('Sanctoral/01/01-05.txt', 'holy_name', ('messe', '#gloria', '#credo', '#preface'))
# Commémoraison du vendredi de la Passion, saisie au 11 avril pour la même raison
SEPT_DOULEURS = ('Sanctoral/04/04-11.txt', 'Temporal/fri_lent_5.txt', 'Notre-Dame des Sept Douleurs')

HEURES = ('common', 'matins', 'laudes', 'prime', 'terce', 'sext', 'none', 'vespers', 'compline')


class Edition:
    """Une fiche en cours de modification : seules les lignes visées changent."""

    def __init__(self, nom: str, journal: list) -> None:
        self.nom, self.journal = nom, journal
        self.texte = (FICHES / nom).read_bytes().decode('utf-8')

    def _motif(self, champ: str) -> re.Pattern:
        return re.compile(rf'^([ \t]*#{re.escape(champ)}:)[ \t]*(.*?)[ \t]*(?=\r?$)', re.M)

    def lire(self, champ: str) -> str | None:
        trouves = self._motif(champ).findall(self.texte)
        if len({valeur for _, valeur in trouves}) > 1:
            sys.exit(f'{self.nom} : #{champ} a plusieurs valeurs, rien n\'est écrit')
        return trouves[0][1] if trouves else None

    def ecrire(self, champ: str, valeur: str, origine: str) -> None:
        avant = self.lire(champ)
        if avant is None:
            sys.exit(f'{self.nom} : #{champ} absent, rien n\'est écrit')
        if avant != valeur:
            self.texte = self._motif(champ).sub(lambda m: f'{m[1]} {valeur}' if valeur else m[1], self.texte)
            self.journal.append([self.nom, champ, avant, valeur, origine])


def codes_de_classe(edition: Edition, classe: str) -> None:
    """Un jour du temporal qui change de classe change aussi de code : « f3 » -> « f1 »."""
    for champ in ('occ', 'con'):
        ancien = edition.lire(champ)
        if ancien and re.fullmatch(r'[Dfo]\d', ancien, re.I):
            edition.ecrire(champ, ancien[0] + classe, 'classe')


def corriger(edition: Edition, l: dict) -> None:
    if (edition.lire('title').replace('\x9c', '□'), edition.lire('degree')) != (l['titre_actuel'], l['classe_actuelle']):
        sys.exit(f"{l['fichier']} a changé depuis le rapport, rien n'est écrit")
    titre, classe = l['decision'].strip() or l['titre_propose'], l['classe_proposee']
    origine, identifiant = l['constat'], Path(l['fichier']).stem
    sanctoral = l['fichier'].startswith('Sanctoral')
    change_d_office = sanctoral and origine in ('figé sur 2025', 'simple mémoire')

    edition.ecrire('title', titre, origine)
    edition.ecrire('degree', classe, origine)
    if edition.lire('rank'):
        edition.ecrire('rank', classe, origine)
    if not sanctoral:
        if origine == 'fiche vide':
            occ, con, couleur = CODES[identifiant]
            for champ, valeur in (('occ', occ), ('con', con)):
                if edition.lire(champ) is None:
                    # Même ordre que dans les autres fiches : occ et con avant rank
                    edition.texte = re.sub(r'^#rank:', lambda m: f'#{champ}:\r\n#rank:', edition.texte, count=1, flags=re.M)
                edition.ecrire(champ, valeur, origine)
            edition.ecrire('color', couleur, origine)
        else:
            codes_de_classe(edition, classe)
        return

    if change_d_office:
        ferie = titre == 'Férie'
        edition.ecrire('type', 'Temporal' if ferie else 'Sanctoral', origine)
        if edition.lire('occ'):
            edition.ecrire('occ', 'f4', origine)
            edition.ecrire('con', 'f4', origine)
        if origine == 'simple mémoire':  # la messe, les notes et la catégorie du saint commémoré restent
            edition.ecrire('color', '', origine)
            edition.ecrire('#common', '', origine)
        elif ferie or 'Défunts' in titre:
            edition.ecrire('#gloria', '', origine)
    if l['commemoration_actuelle'] != l['commemoration_proposee'] or origine == 'simple mémoire':
        memoire = l['commemoration_proposee']
        laudes = edition.lire('#laudes')
        if laudes and not re.match(r'(Commémoration|Mémoire)\s*:', laudes):
            sys.exit(f"{l['fichier']} : laudes non reconnues, rien n'est écrit : {laudes}")
        edition.ecrire('#laudes', f'Commémoration: {memoire}' if memoire else '', origine)
        edition.ecrire('#commemoration', memoire, origine)


def nouvelle_fiche(titre: str, classe: int, occ: str, con: str, couleur: str, contenu: dict) -> str:
    def champ(nom: str, valeur='') -> str:
        return f'{nom}: {valeur}'.rstrip()

    lignes = [champ('#title', titre), champ('#degree', classe), '#category:', champ('#occ', occ), champ('#con', con),
              '#rank:', '#type: Temporal', champ('#color', couleur), '', '#office:',
              *(f'    ##{h}:' for h in HEURES), '', '', champ('#messe', contenu.get('messe', '')),
              *(champ(f'    ##{c}', contenu.get(f'#{c}', '')) for c in ('commemoration', 'gloria', 'credo', 'preface')),
              '', '#notes:', '']
    return '\r\n'.join(lignes)


def feries_de_l_avent() -> dict[str, tuple]:
    """Féries de l'Avent, sans les Quatre-Temps, qui ont leur fiche, ni le samedi de la 4e semaine : c'est la vigile."""
    fiches, temporal = {}, donnees('temporal')
    for semaine in range(1, 5):
        for n, jour in enumerate(('mon', 'tue', 'wed', 'thu', 'fri', 'sat'), 1):
            if (semaine == 3 and n in (3, 5, 6)) or (semaine, n) == (4, 6):
                continue
            # La 4e semaine tombe toujours du 19 au 23 décembre, où les féries sont de 2e classe
            classe = 2 if semaine == 4 else 3
            fiches[f'{jour}_advent_{semaine}'] = (
                en_toutes_lettres(temporal[f'Adv{semaine}-{n}']['titre']), classe,
                'f2' if classe == 2 else 'f3A', f'f{classe}', VIOLET, {})
    return fiches


def main() -> None:
    journal, editions = [], {}

    def editer(nom: str) -> Edition:
        return editions.setdefault(nom, Edition(nom, journal))

    a_creer = {i: f for i, f in (NOUVELLES | feries_de_l_avent()).items()
               if not (FICHES / 'Temporal' / f'{i}.txt').exists()}

    with open(SORTIE / 'corrections.csv', encoding='utf-8-sig', newline='') as f:
        corrections = [l for l in csv.DictReader(f, delimiter=';') if l['decision'].strip().lower() != 'non']
    source, cible, champs = DEPLACEMENT
    for l in corrections:
        edition = editer(l['fichier'])
        if l['fichier'] == source and cible in a_creer:
            a_creer[cible] = (*a_creer[cible][:5], {c: edition.lire(c) or '' for c in champs})
        corriger(edition, l)
        if l['fichier'] == source:
            for c in champs:
                edition.ecrire(c, '', f'déplacé dans Temporal/{cible}.txt')

        if l['fichier'] == SEPT_DOULEURS[0]:
            passion, memoire = editer(SEPT_DOULEURS[1]), SEPT_DOULEURS[2]
            passion.ecrire('#laudes', f"{passion.lire('#laudes')}. Commémoration: {memoire}", f'déplacé de {l["fichier"]}')
            passion.ecrire('#commemoration', memoire, f'déplacé de {l["fichier"]}')

    martyrologe = donnees('martyrologe')
    for chemin in sorted((FICHES / 'Sanctoral').glob('*/*.txt')):
        jour = chemin.stem
        if chemin.parent.name != jour[:2]:
            continue
        edition = editer(chemin.relative_to(FICHES).as_posix())
        if A_COMPLETER in edition.texte:
            if edition.texte.count(A_COMPLETER) != 1 or not martyrologe[jour]['texte']:
                sys.exit(f'{edition.nom} : martyrologe impossible à remplir, rien n\'est écrit')
            edition.texte = edition.texte.replace(A_COMPLETER, '\r\n'.join(martyrologe[jour]['texte']))
            journal.append([edition.nom, 'martirologe', A_COMPLETER, f'texte de DO, Martyrologium/{jour}', 'à compléter'])

    for identifiant, fiche in a_creer.items():
        if code_do(identifiant) is None:
            sys.exit(f'{identifiant} : code DO inconnu, rien n\'est écrit')
        journal.append([f'Temporal/{identifiant}.txt', '(fiche)', '', fiche[0], 'fiche créée'])

    if not journal:
        print('Rien à appliquer.')
        return
    for edition in editions.values():
        chemin = FICHES / edition.nom
        if edition.texte != chemin.read_bytes().decode('utf-8'):
            chemin.write_bytes(edition.texte.encode('utf-8'))
    for identifiant, fiche in a_creer.items():
        (FICHES / 'Temporal' / f'{identifiant}.txt').write_bytes(nouvelle_fiche(*fiche).encode('utf-8'))

    fichier_journal = SORTIE / 'journal.csv'
    nouveau = not fichier_journal.exists()
    with open(fichier_journal, 'a', encoding='utf-8-sig' if nouveau else 'utf-8', newline='') as f:
        sortie = csv.writer(f, delimiter=';')
        if nouveau:
            sortie.writerow(['fichier', 'champ', 'avant', 'apres', 'motif'])
        sortie.writerows(journal)
    print(f'{len({l[0] for l in journal})} fiches, {len(journal)} changements notés dans {fichier_journal.name}')


if __name__ == '__main__':
    main()
