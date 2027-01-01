# -*- encoding:utf-8 -*-
"""
    Ordo, office et messe de 1939, comparés au calendrier d'un missel de janvier 1939, puis à Divinum Officium, version
    « Divino Afflatu - 1939 ». Les règles sont celles de 1954 : ce que les tests de 1954 justifient l'est aussi ici.

    M39, B27, B31 : le missel et les bréviaires d'avant le commun des souverains pontifes (tests/README.md).
"""
import re
from datetime import date, datetime, timedelta

import pytest

from controllers.Messe1960 import presenter
from references import ANNEES, ANNEES_1954, calendrier_1939, messe_1939, office_1939, ordo
from test_messe_1954 import CEREMONIES, comparer as comparer_les_messes, lire, titres
from test_office_1954 import _jour, comparer as comparer_l_office, heures
from test_rubriques_1954 import AU_MISSEL_SEUL, ECARTS, ECARTS_DES_MEMOIRES, decrire, ecarts, ecarts_au_missel, rapprocher


def de(annee: int, *tables: dict) -> set[str]:
    return {j for table in tables for jours in table.values() for j in jours.split() if j.startswith(str(annee))}


# Jours où le projet suit les livres contre Divinum Officium (DO), en plus de ceux de 1954
CALENDRIER = {
    # M39 : saint Denis semi-double le 9 octobre, sans saint Jean Leonardi ; d'où aussi les vêpres du 8
    'saint Denis': ' '.join(f'{a}-10-08 {a}-10-09' for a in ANNEES),
    # M39 : « S. Angelae Mericiae Virg., Duplex. Com. S. Petronillae » ; la page de DO n'en écrit qu'une, son office les fait
    'plusieurs mémoires': '2024-05-31',
}
MEMOIRES = {
    'saint Denis': ' '.join(f'{a}-10-08V {a}-10-09L' for a in ANNEES_1954),
    'office du lendemain': '2024-05-30V',           # AV VII, 1 et 2, comme en 1954
}
MESSES = {
    # M39 : à chaque pape sa messe ; DO leur donne à tous celle d'un commun
    'saints papes': '2024-01-16 2024-03-12 2024-04-11 2024-04-22 2024-06-20 2024-07-03 2024-07-13 2024-09-23 2024-10-14 '
                    '2024-11-12 2024-11-23 2024-12-11 2024-12-31 2026-01-16 2026-03-12 2026-04-11 2026-04-17 2026-05-19 '
                    '2026-05-30 2026-07-03 2026-07-13 2026-09-23 2026-10-14 2026-11-12 2026-11-23 2026-12-11 2026-12-31 '
                    '2038-01-16 2038-03-12 2038-04-11 2038-05-25 2038-05-30 2038-07-13 2038-09-23 2038-10-14 2038-11-12 '
                    '2038-11-23 2038-12-11 2038-12-31',
    # M39 : graduel « Exáltent eum », communion « Tu es Petrus »
    'saint Pierre': '2024-01-18 2024-02-22 2024-08-01 2026-08-01 2038-01-18 2038-02-22',
    # M39 : dans l'octave, « Missa ut in Festo » ; DO y dit la messe de 1950
    'octave de l’Assomption': '2024-08-22 2026-08-18 2026-08-22 2038-08-18 2038-08-22',
    # M39 : « Eccli. 24 » ; DO écrit « Eccles. », qui est un autre livre
    'épître de l’Assomption': '2024-08-15 2026-08-15 2038-08-15',
    'saint Denis': '2024-10-09 2026-10-09 2038-10-09',
    # M39, mardi des Rogations, 2 : « si Officium fuerit de Feria, pariter sequens dicitur Missa »
    'Rogations': '2038-06-01',
}
OFFICE = {
    # Le troisième nocturne explique l'évangile de la messe. B31, du 23 septembre au 23 novembre ; B27, 12 mars, 19 et 25 mai ;
    # les 13 juillet et 31 décembre se déduisent de l'évangile de M39
    'lecons': '2024-03-12 2024-07-13 2024-09-23 2024-10-14 2024-11-12 2024-11-23 2024-12-31 2026-03-12 2026-05-19 2026-07-13 '
              '2026-09-23 2026-10-14 2026-11-12 2026-11-23 2026-12-31 2038-03-12 2038-05-25 2038-07-13 2038-09-23 2038-10-14 '
              '2038-11-12 2038-11-23 2038-12-31',
    # La leçon brève de l'Assomption vaut pour son octave ; DO la dit le 15 et la perd ensuite
    'lecon_breve': '2024-08-22 2026-08-18 2026-08-22 2038-08-18',
    # Sainte Pétronille avec sainte Angèle ; RB IX, 8 : l'antienne et le verset changent quand l'office ou l'autre mémoire les a dits
    'memoires': '2024-05-31 2038-05-30 2038-05-31',
}


# --- Le missel de 1939 -------------------------------------------------------------------------

def test_calendrier_du_missel(ordo_1939):
    assert set(ecarts_au_missel(ordo_1939, calendrier_1939())) == AU_MISSEL_SEUL


@pytest.mark.parametrize('jour, introit, epitre, evangile', [
    ('2024-01-18', 'Státuit ei Dóminus', '1 Pet 1:1-7', 'Matt 16:13-19'),
    ('2026-03-12', 'Sacerdótes Dei', '2 Tim 4:1-8', 'Matt 5:13-19'),
    ('2026-07-03', 'Sacerdótes tui', None, None),
    ('2026-08-18', 'Gaudeamus omnes', 'Eccli 24:11-13; 24:15-20', 'Luc 10:38-42'),
    ('2026-10-09', 'Sapiéntiam Sanctórum', 'Act 17:22-34', 'Luc 12:1-8'),
    ('2026-10-14', 'Sacerdótes Dei', 'Hebr 5:1-4', 'Matt 10:26-32'),
    ('2026-11-12', 'Sacerdótes Dei', '1 Pet 4:13-19', 'Luc 14:26-33'),
    ('2026-12-11', 'Sacerdótes tui', 'Hebr 7:23-27', 'Matt 24:42-47'),
])
def test_messes_du_missel(ordo_1939, jour, introit, epitre, evangile):
    m = lire(ordo_1939, jour)
    assert m['introit'].startswith(introit)
    assert epitre in (None, m['epitre']) and evangile in (None, m['evangile'])


# --- Divinum Officium --------------------------------------------------------------------------

@pytest.mark.parametrize('annee', ANNEES)
def test_annee_entiere(ordo_1939, annee):
    trouves = {jour for jour, ligne in ordo('1939', annee).items() if ecarts(ordo_1939, date.fromisoformat(jour), ligne)}
    assert trouves == de(annee, ECARTS, CALENDRIER)


@pytest.mark.parametrize('annee', ANNEES_1954)
def test_memoires_de_laudes_et_de_vepres(ordo_1939, annee):
    trouves = set()
    for ligne in office_1939(annee):
        if ligne['heure'] not in ('laudes', 'vepres'):
            continue
        jour, laudes = date.fromisoformat(ligne['date']), ligne['heure'] == 'laudes'
        memoires = (ordo_1939.journee('', '', '', jour) if laudes else ordo_1939.vepres(jour)).commemoraisons
        attendues = [t.split('|')[0] for t in ligne['memoires'].split(' / ') if t]
        seules, meme_ordre = rapprocher(attendues, [m.celebration for m in memoires])
        if seules or not meme_ordre:
            trouves.add(f"{ligne['date']}{'L' if laudes else 'V'}")
    assert trouves == de(annee, ECARTS_DES_MEMOIRES, MEMOIRES)


@pytest.mark.parametrize('annee', ANNEES_1954)
def test_office_heure_par_heure(ordo_1939, annee):
    trouves = {partie: set() for partie in OFFICE}
    for (jour, heure, partie), raison in comparer_l_office(ordo_1939, office_1939(annee)).items():
        moment = f"{jour}{'V' if heure == 'vepres' else 'L'}"
        if raison or jour[5:] == '10-09' or partie == 'memoires' and moment in de(annee, MEMOIRES) \
                or jour[5:] == '10-08' and heure == 'vepres':
            continue
        trouves.setdefault(partie, set()).add(jour)
    assert trouves == {partie: de(annee, {partie: jours}) for partie, jours in OFFICE.items()}


@pytest.mark.parametrize('annee', ANNEES_1954)
def test_messe(ordo_1939, annee):
    assert {jour for jour, _ in comparer_les_messes(ordo_1939, messe_1939(annee))} == de(annee, MESSES)


# --- Cas choisis -------------------------------------------------------------------------------

@pytest.mark.parametrize('jour, office, rang, memoires', [
    ('2025-05-31', 'Sainte Angèle Mérici', 'Double', ['3e jour dans l’octave de l’Ascension', 'Sainte Pétronille, Vierge']),
    ('2026-06-01', 'Lundi de la 1re semaine après l’Octave de la Pentecôte', 'Férie', []),
    ('2022-06-13', 'Saint Antoine de Padoue Confesseur', 'Double', []),
    ('2025-08-22', 'Octave de l’Assomption', 'Double majeur', ['Saints Timothée, Hippolyte et Symphorien, Martyrs']),
    ('2026-10-09', 'Saints Denis', 'Semi-double', []),
])
def test_occurrence(ordo_1939, jour, office, rang, memoires):
    titre, commemorees = decrire(ordo_1939, jour)
    assert titre.startswith(office) and commemorees == memoires
    assert ordo_1939.office('', '', '', datetime.fromisoformat(jour))['rank'] == rang


def test_pas_encore_docteur(ordo_1939, ordo_1954):
    """Saint Antoine de Padoue, Docteur en 1946 : sans Credo avant."""
    assert lire(ordo_1939, '2022-06-13')['credo'] == 'Ne se dit pas' != lire(ordo_1954, '2022-06-13')['credo']


def test_homelie_de_saint_gregoire(ordo_1939):
    """B27, 12 mars : deux leçons d'homélie, la neuvième de la férie."""
    lecons = heures(ordo_1939, '2026-03-12')['matines']['lecons'].lignes
    assert len(lecons) == 9
    assert lecons[6].texte.startswith('Considerándum nobis est') and lecons[7].texte.startswith('Et sæpe vidémus')


def test_oraisons_du_temps(ordo_1939):
    """Comme en 1954 (AVM VI, 1)."""
    assert titres(ordo_1939, '2026-02-19', 'oraisons') == ['Pour demander les suffrages des saints', 'Pour les vivants et les morts']


def test_rien_ne_manque(ordo_1939):
    """L'office et la messe de chaque jour de 2025 sont entiers, sans texte vide ni marque technique."""
    for n in range(365):
        j = _jour(ordo_1939, date(2025, 1, 1) + timedelta(n))
        for heure, parties in j.heures.items():
            assert {'psaumes', 'oraison'} <= set(parties), (j.jour, heure)
            for ligne in (l for p in parties.values() for l in p.lignes):
                assert ligne.texte or ligne.psaume or ligne.note, (j.jour, heure)
                assert not re.search(r'[{}<>_@$&*]|None', f'{ligne.texte} {ligne.psaume} {ligne.note}'), (j.jour, ligne)
        for m in presenter(ordo_1939._messes('', '', '', j.jour)):
            if m['name'] not in CEREMONIES:
                assert {'Introït', 'Collecte', 'Épître', 'Évangile', 'Offertoire', 'Secrète', 'Préface', 'Communion', 'Postcommunion'} \
                       <= {p['name'] for p in m['parts']}, (j.jour, m['name'])
            for ligne in (l for p in m['parts'] for l in p['lines']):
                assert any(ligne.values()), (j.jour, m['name'])
                assert not re.search(r'None|[{$@_]|\bN\.|\(RG', str(list(ligne.values()))), (j.jour, ligne)
