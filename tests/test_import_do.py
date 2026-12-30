# -*- encoding:utf-8 -*-
"""Lecteur de fichiers DO, données importées dans models/do/ et rapport de comparaison. Sans copie de DO."""
import csv
import json
import re
import sys
from functools import lru_cache

import pytest

from models.utils.do_parser import DepotDO, ErreurDO, appliquer_conditions, condition_vraie
from references import ANNEES, RACINE, RUBRIQUES, classe_1960, ordo

sys.path.insert(0, str(RACINE / 'scripts'))
import appliquer_corrections_do as application  # noqa: E402
import comparer_fiches_do as rapport  # noqa: E402
import completer_couleurs  # noqa: E402

V1888, V1960 = 'Tridentine - 1888', 'Rubrics 1960 - 1960'


# --- Lecteur ----------------------------------------------------------------------------------

@pytest.mark.parametrize('condition, en_1888, en_1960', [
    ('', True, True),
    ('rubrica 1960', False, True),
    ('rubrica tridentina', True, False),
    ('rubrica 1960 aut rubrica tridentina', True, True),
    ('rubrica 196 et rubrica tridentina', False, False),
    ('nisi rubrica 1960', True, False),
])
def test_condition(condition, en_1888, en_1960):
    assert condition_vraie(condition, V1888) is en_1888
    assert condition_vraie(condition, V1960) is en_1960


def test_condition_inconnue_signalee():
    with pytest.raises(ErreurDO):
        condition_vraie('tempore paschali', V1960)
    # Sans effet si la rubrique suffit à conclure
    assert condition_vraie('tempore paschali et rubrica 1960', V1888) is False


@pytest.mark.parametrize('lignes, en_1888, en_1960', [
    (['a', '(sed rubrica 1960) b', 'c'], ['a', 'c'], ['b', 'c']),
    (['a', '(sed rubrica 1960)', 'b', 'c'], ['a', 'c'], ['b', 'c']),
    (['a', 'b', '(sed rubrica 1960 omittitur)', 'c'], ['a', 'b', 'c'], ['c']),
])
def test_lignes_conditionnelles(lignes, en_1888, en_1960):
    assert appliquer_conditions(lignes, V1888) == en_1888
    assert appliquer_conditions(lignes, V1960) == en_1960


def test_titre_reste_en_latin(monkeypatch):
    """Un « titre français » resté en latin dans DO n'est pas présenté comme français."""
    textes = {'Latin': 'In Visitatione Beatæ Mariæ Virginis', 'Francais': 'In Visitatione B. Mariæ Virginis'}
    depot = DepotDO.__new__(DepotDO)
    monkeypatch.setattr(depot, 'section', lambda nom, section, version, langue='Latin': (
        ';;Duplex II classis;;5.1;;' if section == 'Rank' else textes[langue], nom), raising=False)
    assert depot.fiche('Sancti/07-02', V1960)['titre'] is None
    textes['Francais'] = 'Visitation de la Bienheureuse Vierge Marie'
    assert depot.fiche('Sancti/07-02', V1960)['titre'] == textes['Francais']


# --- Données importées ------------------------------------------------------------------------

@lru_cache(maxsize=None)
def table(rubrique: str, nom: str) -> dict:
    return json.loads((RACINE / 'models' / 'do' / rubrique / f'{nom}.json').read_text(encoding='utf-8'))


@lru_cache(maxsize=None)
def simple(titre: str) -> str:
    return re.sub(r'\W+', ' ', titre).strip().lower()


@lru_cache(maxsize=None)
def meme_titre(affiche: str, complet: str) -> bool:
    """Le calendrier de DO abrège (Hebd, Quadr) et ajoute le dimanche du mois."""
    affiche = re.sub(r' [IV]+\. (Augusti|Septembris|Octobris|Novembris)$', '', affiche)
    a, b = simple(affiche).split(), simple(complet).split()
    return len(a) == len(b) and all(y.startswith(x) for x, y in zip(a, b))


@pytest.mark.parametrize('rubrique', RUBRIQUES)
def test_sanctoral_connu(rubrique):
    """Chaque office du sanctoral des ordos de référence existe dans l'import, sous le même titre."""
    connus = {simple(e['titre_latin']) for jour in table(rubrique, 'sanctoral').values() for e in jour}
    connus |= {simple(e['titre_latin']) for e in table(rubrique, 'mobiles').values()}
    titres = {l['titre'] for a in ANNEES for l in ordo(rubrique, a).values() if l['origine'] == 'sanctoral'}
    assert len(titres) > 150
    assert not [t for t in sorted(titres) if simple(t) not in connus]


def test_classes_du_sanctoral_1960():
    ecarts, evalues = [], 0
    for annee in ANNEES:
        for date, l in ordo('1960', annee).items():
            entrees = table('1960', 'sanctoral').get(date[5:], [])
            if l['origine'] == 'sanctoral' and entrees and simple(entrees[0]['titre_latin']) == simple(l['titre']):
                evalues += 1
                if entrees[0]['classe'] != classe_1960(l['rang']):
                    ecarts.append((date, l['titre']))
    assert evalues > 800 and not ecarts


def test_classes_du_temporal_1960():
    offices = [*table('1960', 'temporal').values(), *table('1960', 'mobiles').values(),
               *(e for jour in table('1960', 'sanctoral').values() for e in jour)]
    attendus = {(l['titre'], classe_1960(l['rang']), '12-17' <= d[5:] <= '12-23' and 'Adventus' in l['titre'])
                for a in ANNEES for d, l in ordo('1960', a).items() if l['origine'] == 'temporal'}
    ecarts = []
    for titre, classe, fin_avent in attendus:
        classes = {e['classe'] for e in offices if meme_titre(titre, e['titre_latin'])}
        # Du 17 au 23 décembre, la férie passe en 2e classe : règle de date, que l'import ne porte pas
        if classe not in classes and not (fin_avent and classe == 2 and classes == {3}):
            ecarts.append((titre, classe, classes))
    assert len(attendus) > 200 and not ecarts


def test_martyrologe_complet():
    martyrologe = table('1960', 'martyrologe')
    assert len(martyrologe) == 366
    for jour, m in martyrologe.items():
        assert m['titre'] and (m['texte'] or jour == '02-29'), jour  # 02-29 : jour intercalaire, sans éloge
        assert not [t for t in m['texte'] if len(t) < 10 or t.startswith(('@', '(', '['))], jour
    assert {j: m['manquants'] for j, m in martyrologe.items() if m['manquants']} == {'09-25': ['Vincentii-Strambi']}


def test_origine_tracee():
    source = json.loads((RACINE / 'models' / 'do' / 'source.json').read_text(encoding='utf-8'))
    assert re.fullmatch(r'[0-9a-f]{40}', source['commit'])
    assert set(source['rubriques']) == set(RUBRIQUES)
    assert (RACINE / 'models' / 'do' / 'LICENSE').is_file()


# --- Rapport ----------------------------------------------------------------------------------

FICHE = '#title: {titre}\n#degree: {classe}\n#martirologe:\nÀ compléter\n#office:\n    ##laudes: {laudes}\n#notes:\n'


@pytest.fixture
def projet(tmp_path, monkeypatch):
    """Un petit projet à part : la comparaison se teste sans dépendre de l'état des vraies fiches."""
    def ecrire(nom, titre, classe, laudes=''):
        chemin = tmp_path / 'fr' / nom
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(FICHE.format(titre=titre, classe=classe, laudes=laudes), encoding='utf-8')

    ecrire('Sanctoral/03/03-07.txt', 'Vendredi après les Cendres', 3,
           "Commémoration: Saint Thomas d'Aquin, Confesseur et Docteur de l'Église")
    ecrire('Sanctoral/03/03-17.txt', 'Saint Patrice, Évêque et Confesseur', 3)
    ecrire('Sanctoral/03/03-19.txt', 'Saint Joseph, Époux de la Bienheureuse Vierge Marie, Confesseur', 1,
           'Commémoration: Mercredi de la deuxième semaine de Carême')
    ecrire('Sanctoral/06/06-27.txt', 'Fête du Très Saint C\x9cur de Jésus', 1)
    ecrire('Sanctoral/07/07-02.txt', 'Visitation de la Bienheureuse Vierge Marie', 2)
    ecrire('Sanctoral/08/08-22.txt', 'Le C\x9cur Immaculé de la Bienheureuse Vierge Marie', 2)
    ecrire('Temporal/ash_friday.txt', 'Vendredi après les Cendres', 3)
    ecrire('Temporal/mon_lent_6.txt', 'Lundi de la 6e semaine de Carême', 3)
    ecrire('Temporal/septuagesima.txt', '', '')
    monkeypatch.setattr(rapport, 'FICHES', tmp_path / 'fr')
    monkeypatch.setattr(rapport, 'SORTIE', tmp_path / 'sortie')
    return tmp_path


def lire(projet) -> dict[str, dict]:
    with open(projet / 'sortie' / 'corrections.csv', encoding='utf-8-sig', newline='') as f:
        return {l['fichier'].split('/')[-1][:-4]: l for l in csv.DictReader(f, delimiter=';')}


def decider(projet, decisions: dict[str, str]) -> None:
    lignes = lire(projet)
    for cle, decision in decisions.items():
        lignes[cle]['decision'] = decision
    with open(projet / 'sortie' / 'corrections.csv', 'w', encoding='utf-8-sig', newline='') as f:
        sortie = csv.DictWriter(f, rapport.COLONNES, delimiter=';')
        sortie.writeheader()
        sortie.writerows(lignes.values())


def test_constats(projet):
    avant = {p: p.read_bytes() for p in (projet / 'fr').rglob('*.txt')}
    rapport.main()
    obtenu = {c: (l['constat'], l['titre_propose'], l['classe_proposee'], l['commemoration_proposee'])
              for c, l in lire(projet).items()}
    assert obtenu == {
        '03-07': ('figé sur 2025', "Saint Thomas d'Aquin, Confesseur et Docteur de l'Église", '3', ''),
        '03-19': ('commémoraison de 2025', 'Saint Joseph, Époux de la Bienheureuse Vierge Marie, Confesseur', '1', ''),
        '06-27': ('figé sur 2025', 'Férie', '4', ''),
        '08-22': ('coquille', 'Le Cœur Immaculé de la Bienheureuse Vierge Marie', '2', ''),
        'mon_lent_6': ('classe', 'Lundi de la 6e semaine de Carême', '1', ''),
        'septuagesima': ('fiche vide', 'Dimanche de la Septuagésime', '2', ''),
    }
    assert avant == {p: p.read_bytes() for p in (projet / 'fr').rglob('*.txt')}, 'une fiche a été modifiée'


def test_decisions_conservees(projet):
    rapport.main()
    decider(projet, {'03-07': 'non', 'septuagesima': 'Septuagésime'})
    rapport.main()
    lignes = lire(projet)
    assert (lignes['03-07']['decision'], lignes['septuagesima']['decision']) == ('non', 'Septuagésime')
    assert lignes['03-19']['decision'] == ''


def test_decision_orpheline_bloque_l_ecriture(projet):
    """Une décision dont la correction a disparu n'est pas effacée en silence."""
    rapport.main()
    decider(projet, {'03-07': 'non'})
    contenu = (projet / 'sortie' / 'corrections.csv').read_bytes()
    (projet / 'fr' / 'Sanctoral' / '03' / '03-07.txt').unlink()
    with pytest.raises(SystemExit):
        rapport.main()
    assert (projet / 'sortie' / 'corrections.csv').read_bytes() == contenu


def test_codes_du_temporal():
    """Chaque fiche du temporal correspond à un office de DO, sauf les dimanches 25 à 28 après la Pentecôte."""
    fiches = [p.stem for p in (RACINE / 'models' / 'fr' / 'Temporal').glob('*.txt')]
    sans_code = {f for f in fiches if rapport.code_do(f) is None}
    assert sans_code == {f'sun_pentecost_{n}' for n in range(25, 29)}
    codes = {*table('1960', 'temporal'), *table('1960', 'mobiles')}  # Christ-Roi : fête mobile du sanctoral dans DO
    assert not [f for f in fiches if f not in sans_code and rapport.code_do(f) not in codes]


# --- Application des corrections --------------------------------------------------------------

@pytest.fixture
def a_corriger(projet, monkeypatch):
    monkeypatch.setattr(application, 'FICHES', projet / 'fr')
    monkeypatch.setattr(application, 'SORTIE', projet / 'sortie')
    for chemin in (projet / 'fr' / 'Sanctoral').rglob('*.txt'):
        texte = chemin.read_text(encoding='utf-8').replace('À compléter', application.A_COMPLETER)
        texte = texte.replace('#martirologe', '#rank:\n#type: Temporal\n#color:\n#martirologe')
        texte = texte.replace('#notes', '#messe:\n    ##commemoration:\n    ##gloria: oui\n#notes')
        chemin.write_bytes(texte.replace('\n', '\r\n').encode('utf-8'))
    septuagesime = projet / 'fr' / 'Temporal' / 'septuagesima.txt'
    septuagesime.write_bytes(b'#title: \r\n#degree: \r\n#rank: \r\n#type: Temporal\r\n#color: \r\n#notes:\r\n')
    rapport.main()
    return projet


def contenu(projet) -> dict:
    return {p.name: p.read_bytes() for p in (projet / 'fr').rglob('*.txt')}


def test_corrections_appliquees(a_corriger):
    decider(a_corriger, {'03-19': 'non', '08-22': 'Cœur Immaculé de Marie'})
    avant = contenu(a_corriger)
    application.main()
    apres = contenu(a_corriger)

    fiche = rapport.Fiche(a_corriger / 'fr' / 'Sanctoral' / '03' / '03-07.txt')
    assert (fiche.titre, fiche.classe, fiche.memoires) == ("Saint Thomas d'Aquin, Confesseur et Docteur de l'Église", '3', [])
    assert table('1960', 'martyrologe')['03-07']['texte'][0] in apres['03-07.txt'].decode('utf-8')
    assert 'Mercredi de la deuxième semaine' in apres['03-19.txt'].decode('utf-8')  # refusée
    assert apres['08-22.txt'].decode('utf-8').startswith('#title: Cœur Immaculé de Marie\r\n')
    assert '#degree: 2\r\n#occ: D2\r\n#con: D2\r\n#rank:' in apres['septuagesima.txt'].decode('utf-8')
    assert apres['ash_friday.txt'] == avant['ash_friday.txt']
    assert {'sacred_heart.txt', 'christ_king.txt', 'mon_advent_1.txt'} <= set(apres) - set(avant)

    with pytest.raises(SystemExit):  # le tableau décrit un état dépassé : il faut refaire le rapport
        application.main()
    assert contenu(a_corriger) == apres


def test_fiche_changee_depuis_le_rapport(a_corriger):
    fiche = a_corriger / 'fr' / 'Sanctoral' / '03' / '03-07.txt'
    fiche.write_bytes(fiche.read_bytes().replace(b'#degree: 3', b'#degree: 2'))
    avant = contenu(a_corriger)
    with pytest.raises(SystemExit):
        application.main()
    assert contenu(a_corriger) == avant and not (a_corriger / 'sortie' / 'journal.csv').exists()


def test_aucune_correction_en_attente():
    """Les vraies fiches concordent avec DO, titre et classe."""
    sanctoral, temporal = table('1960', 'sanctoral'), table('1960', 'temporal') | table('1960', 'mobiles')
    ecarts = [p.stem for p in (rapport.FICHES / 'Sanctoral').glob('*/*.txt') if p.parent.name == p.stem[:2]
              and rapport.corriger_sanctoral(rapport.Fiche(p), sanctoral.get(p.stem, []))]
    ecarts += [p.stem for p in (rapport.FICHES / 'Temporal').glob('*.txt')
               if rapport.examiner_temporal(rapport.Fiche(p), temporal, {})]
    assert not ecarts


def test_couleurs_des_fiches():
    """Chaque fête et chaque jour du temporal porte la couleur que demandent les Rubriques générales, n. 119-132."""
    assert completer_couleurs.changements() == []
