# -*- encoding:utf-8 -*-
"""
    Ordo de 1955 comparé à Divinum Officium, puis au décret et au missel de 1957.

    CN : décret Cum nostra hac aetate ; AV : Additiones et Variationes ; RB : Rubriques du bréviaire ; MR : missel de 1957.
"""
import re
from datetime import date, datetime, timedelta

import pytest

from controllers import Rubriques1955 as R
from controllers.Ordo1955 import Ordo1955, developper
from references import ANNEES, ordo


@pytest.fixture(scope='module')
def ordo_1955():
    return Ordo1955()


COURANTS = {'martyris', 'martyrum', 'papae', 'confessoris', 'episcopi', 'virginis', 'ecclesiae', 'doctoris', 'infra', 'post',
            'hebd', 'hebdomadam', 'apostoli', 'apostolorum', 'octavam', 'beatae', 'mariae', 'dominica', 'feria', 'sociorum',
            'episc', 'abbatis', 'viduae', 'regis', 'festum', 'sanctissimi', 'pentecosten', 'epiphaniam', 'adventus',
            'quadr', 'sancti', 'sanctae', 'commemoratio', 'commemoratione', 'decembris', 'januarii'}


def mots(titre: str) -> set[str]:
    titre = titre.replace('æ', 'ae').replace('œ', 'oe').replace('Æ', 'Ae').lower()
    return {m[:6] for m in re.findall(r'[a-zéáíóúñë]{4,}', titre)}


def meme(latin: str, c: R.Celebration) -> bool:
    """Le même office ? Dimanches, féries et jours d'octave ne sont jamais deux le même jour."""
    if re.match(r'Dominica(?! Sanctiss)', latin):
        return c.nature == R.DIMANCHE
    if re.match(r'Feria|Sabbato|Di\w+ \w+', latin) and 'Conversione' not in latin:
        return c.nature in (R.FERIE, R.OCTAVE, R.VIGILE) and c.ident != '06-23' or c.ident == 'Pasc6-6'
    if 'Mariæ Sabbato' in latin:
        return c.nature == R.SAMEDI
    propre = (c.fiche or {}).get('titre_latin')
    courants = {m[:6] for m in COURANTS}
    return bool(propre) and bool((mots(latin) - courants) & (mots(propre) - courants) or mots(latin) == mots(propre))


def ecarts(moteur, jour: date, ligne: dict) -> set[str]:
    j, v = moteur.journee('', '', '', jour), moteur.vepres(jour)
    trouves = set()
    if not meme(ligne['titre'], j.office):
        trouves.add('office')
    attendues = [t for champ in ('complement', 'autre') for m in [re.search(r'(?:Commemoratio[\w &]*: |^)(In .*|(?<=: ).*)$',
                 ligne[champ])] if m and not re.match('Tempora|Scriptura|Transfer', ligne[champ]) for t in m[1].split(' & ')]
    # Le calendrier de DO n'écrit ni saint Pierre avec saint Paul, ni saint Paul avec saint Pierre ; son office, si
    restantes = [c.celebration for c in j.commemoraisons if '/mémoire' not in c.celebration.ident]
    for titre in attendues:
        trouvee = next((c for c in restantes if meme(titre, c)), None)
        if trouvee is None:
            trouves.add('mémoires')
        else:
            restantes.remove(trouvee)
    if restantes:
        trouves.add('mémoires')
    if (v.de == 'tomorrow') != bool(re.search(r'Vesp\. (a cap\. )?de seq', ligne['indications'])):
        trouves.add('vêpres')
    return trouves


def comparer(moteur, annee: int) -> dict[str, set[str]]:
    return {jour: e for jour, ligne in ordo('1955', annee).items() if (e := ecarts(moteur, date.fromisoformat(jour), ligne))}


# Jours où le projet suit les textes contre la page calendrier de Divinum Officium (DO), par cause.
ECARTS = {
    # AV IV, 3 : un double de 2e classe empêché se transfère ; DO le commémore ou l'omet. 2038 : le 3 mai est pris
    'transferts': '2008-05-19 2008-12-01 2008-12-22 2024-02-26 2025-04-28 2025-12-01 2025-12-22 2026-06-01 '
                  '2038-05-03 2038-05-04 2038-05-05 2038-07-03',
    # CN II, 3 : les dimanches de l'Avent l'emportent sur toute fête ; l'Immaculée Conception passe au 9
    'Immaculée Conception': '2024-12-08 2024-12-09',
    # CN II, 3 : ces dimanches l'emportent aussi aux vêpres ; III, 4 a : aucune mémoire ordinaire
    'dimanches de 1re classe': '2008-03-30 2008-12-07 2008-12-21 2024-04-07 2025-12-07 2025-12-21 2026-12-06 2026-12-13 '
                               '2038-12-05',
    # AV IV, 2 : saint Laurent, de 2e classe, l'emporte sur un dimanche mineur
    'saint Laurent': '2008-08-10 2025-08-10',
    # CN III, 4 b : le dimanche et en 2e classe, une seule mémoire outre celles qui ne s'omettent jamais ; DO : deux
    'une seule mémoire': '2008-05-25 2008-07-20 2008-10-07 2008-11-23 2024-01-14 2024-01-28 2024-04-14 2024-04-28 '
                         '2024-09-01 2024-09-22 2024-10-07 2024-11-10 2024-11-24 2025-01-19 2025-02-09 2025-05-25 '
                         '2025-07-20 2025-10-07 2025-11-23 2026-01-18 2026-05-10 2026-07-12 2026-08-02 2026-08-09 '
                         '2026-08-30 2026-10-07 2038-07-18 2038-08-01 2038-08-29 2038-10-07',
    # Mémoire permise par CN III, 4 b et absente de DO : saint Théodore, saint Jean de Kenty
    'mémoire omise par DO': '2008-11-09 2024-10-20 2025-11-09',
    # MR : « Septem Dolorum B. M. V., Duplex majus. Com. Feriae »
    'vendredi de la Passion': '2008-03-14 2024-03-22 2025-04-11 2026-03-27 2038-04-16',
    # MR : le dimanche se commémore à la Trinité et à la sainte Famille ; CN III, 2 : à l'Assomption aussi
    'dimanche empêché': '2008-05-18 2024-05-26 2025-06-15 2026-05-31 2038-06-20 2024-01-07 2025-01-12 2026-01-11 '
                        '2038-01-10 2038-08-15',
    # CN II, 15 : les féries du 7 au 12 janvier sont de l'année ; elles ne se commémorent pas
    'féries de janvier': '2025-01-11 2026-01-10 2038-01-09',
    # RB VIII, 1 : la Vierge le samedi ; DO garde la férie quand la sainte Famille tombe le 13
    'samedi 12 janvier': '2008-01-12',
    # CN II, 16 : la sainte Famille le 13 janvier, « sans aucune mémoire »
    'sainte Famille le 13 janvier': '2008-01-13',
    # AV, table des féries majeures : le lundi des Rogations se commémore
    'Rogations': '2008-04-28 2024-05-06 2025-05-26 2026-05-11 2038-05-31',
    # CN II, 9 : la vigile des saints Pierre et Paul est conservée ; MR, 28 juin
    'vigile du 28 juin': '2008-06-28 2024-06-28 2025-06-28 2038-06-28',
    # CN II, 10 : une vigile ne s'omet que le dimanche, même si sa fête est transférée ; RB VIII, 1 : double avant la Vierge
    'autres vigiles': '2038-06-23 2008-08-09 2025-08-09',
    # MR, 24 décembre : la vigile a son office propre, sans mémoire de la férie
    'vigile de Noël': '2008-12-24 2024-12-24 2025-12-24 2026-12-24 2038-12-24',
    # CN II, 13 : l'octave de Noël comme avant ; MR la commémore du 26 au 31 décembre, dimanche compris
    'octave de Noël': '2008-12-28 2024-12-29 2025-12-28 2026-12-27 2038-12-26',
    # MR : saint Évariste est du rite simple d'avant 1955, donc simple mémoire (CN II, 21)
    'saint Évariste': '2026-10-26 2038-10-26',
    # AV VI, 1 et 2 : la 2e classe garde ses vêpres devant un dimanche mineur ou de la Septuagésime
    'vêpres de 2e classe': '2008-02-02 2024-08-10 2025-02-23 2026-02-01',
    # CN II, 7 et IV, 11 : la fête du Seigneur qui prend la place du dimanche en a les premières vêpres ; DO ne dit rien
    'fête du Seigneur le dimanche': '2008-09-13 2008-11-08 2025-09-13 2025-11-08',
}


@pytest.mark.parametrize('annee', ANNEES)
def test_annee_entiere(ordo_1955, annee):
    attendus = {j for jours in ECARTS.values() for j in jours.split() if j.startswith(str(annee))}
    assert set(comparer(ordo_1955, annee)) == attendus


def decrire(moteur, jour: str) -> tuple[str, list[str]]:
    fete = moteur.office('', '', '', datetime.fromisoformat(jour))
    return fete['title'], [c['title'] for c in fete['commemorations']]


@pytest.mark.parametrize('jour, office, rang, memoires', [
    ('2025-01-12', 'Sainte Famille', 'Double majeur', ["1er dimanche après l'Épiphanie"]),
    ('2025-01-16', 'Saint Marcel', 'Simple', []),                                      # CN II, 20
    ('2025-02-22', 'Chaire de saint Pierre Apôtre à Antioche', 'Double majeur', ['Saint Paul, Apôtre']),
    ('2025-02-03', 'Lundi de la quatrième semaine', 'Férie', ['Saint Blaise, Évêque et Martyr']),  # CN II, 21
    ('2024-02-22', 'Chaire de saint Pierre Apôtre', 'Double majeur', ['Saint Paul, Apôtre', 'Jeudi de la 1e semaine de Carême']),
    ('2025-05-01', 'Saint Joseph Artisan', 'Double de 1re classe', []),
    ('2025-06-27', 'Le Très Sacré-Cœur', 'Double de 1re classe', []),
    ('2025-09-14', 'Exaltation de la Sainte Croix', 'Double majeur', ['14e dimanche après la Pentecôte']),
    ('2026-09-14', 'Exaltation de la Sainte Croix', 'Double majeur', []),
    ('2025-06-10', 'Mardi dans l’octave de la Pentecôte', 'Double de 1re classe', []),  # CN II, 12 : pas de mémoire
    ('2023-12-24', 'Vigile de la Nativité', 'Vigile privilégiée', ['4e dimanche de l’Avent']),
    ('2025-11-02', '21e dimanche après la Pentecôte', 'Dimanche', []),                  # AV IV, 6
    ('2025-11-03', 'Commémoration de tous les Fidèles Défunts', 'Double', []),
    ('2025-08-24', 'Saint Barthélemy', 'Double de 2e classe', ['11e dimanche après la Pentecôte']),
    ('2025-08-22', 'Cœur Immaculé', 'Double de 2e classe', ['Saints Timothée, Hippolyte et Symphorien, Martyrs']),
])
def test_occurrence(ordo_1955, jour, office, rang, memoires):
    titre, commemorees = decrire(ordo_1955, jour)
    assert titre.startswith(office) and commemorees == memoires
    assert ordo_1955.office('', '', '', datetime.fromisoformat(jour))['rank'] == rang


@pytest.mark.parametrize('origine, jour, titre', [
    ('2024-03-25', '2024-04-08', 'Annonciation'),                   # après l'octave de Pâques
    ('2008-03-25', '2008-03-31', 'Annonciation'),                   # la plus noble d'abord (RB X, 7)
    ('2008-03-19', '2008-04-01', 'Saint Joseph'),
    ('2024-12-08', '2024-12-09', 'Immaculée Conception'),           # CN II, 3
    ('2025-11-30', '2025-12-01', 'Saint André'),                    # AV IV, 3
    ('2011-07-01', '2011-07-04', 'Le Très Précieux Sang'),          # le Sacré-Cœur, la Visitation, un dimanche
    ('2024-02-25', '2024-02-26', 'Saint Matthias'),                 # MR : année bissextile
])
def test_transferts(ordo_1955, origine, jour, titre):
    fete = ordo_1955.office('', '', '', datetime.fromisoformat(jour))
    assert fete['title'].startswith(titre) and fete['transferred_from'] == origine
    assert not decrire(ordo_1955, origine)[0].startswith(titre)


def test_aucune_fete_perdue(ordo_1955):
    """Chaque double de 1re ou de 2e classe empêché trouve sa place, et une seule."""
    for annee in range(1950, 2051):
        a = ordo_1955._annee(annee)
        placees = [(f.ident, origine) for f, origine in a._ajouts.values()]
        assert sorted(placees) == sorted((ident, j) for j, fetes in a._retraits.items() for ident in fetes)


@pytest.mark.parametrize('jour, de, office, memoires', [
    ('2026-01-16', 'feria', 'Vendredi de la première semaine', []),              # RB XI, 8 : le simple finit après none
    ('2025-07-25', 'today', 'Saint Jacques', ['Sainte Anne, mère de la Très Sainte Vierge Marie']),    # AV II : l'Apôtre
    ('2025-10-04', 'tomorrow', '17e dimanche après la Pentecôte', ['Saint François d’Assise, Confesseur']),  # AV VI, 2
    ('2025-12-03', 'today', 'Saint François-Xavier', ['Mercredi de la première semaine de l’Avent']),  # CN III, 2
    ('2023-12-23', 'tomorrow', '4e dimanche de l’Avent', []),                    # la vigile commence à matines
    ('2023-12-31', 'tomorrow', 'Circoncision', []),                              # AV VII, 2
    ('2025-06-30', 'tomorrow', 'Le Très Précieux Sang', []),                     # CN III, 4 a
    ('2025-11-03', 'feria', 'Lundi de la 21e semaine', []),
    ('2024-12-27', 'today', 'Saint Jean', ['Les Saints Innocents', 'IIIème jour de l’octave de la Nativité']),
    ('2025-04-19', 'today', 'Samedi Saint', []),
    ('2025-04-26', 'tomorrow', 'Dimanche dans l’octave de Pâques', []),
    ('2024-05-11', 'today', 'Saints Philippe et Jacques', ['Dimanche après l’Ascension']),
])
def test_vepres(ordo_1955, jour, de, office, memoires):
    v = ordo_1955.vepres(date.fromisoformat(jour))
    assert v.de == de and v.office.titre.startswith(office)
    assert [c.titre for c in v.commemoraisons] == memoires


def test_jamais_plus_de_trois_oraisons(ordo_1955):
    """CN III, 3 ; et II, 12 : rien dans les octaves de Pâques et de la Pentecôte."""
    for annee in ANNEES:
        jour = date(annee, 1, 1)
        while jour.year == annee:
            j, v = ordo_1955.journee('', '', '', jour), ordo_1955.vepres(jour)
            assert len(j.commemoraisons) <= 2 and len(v.commemoraisons) <= 2, jour
            assert not (j.office.ident.startswith(('Pasc0', 'Pasc7')) and j.commemoraisons), jour
            jour += timedelta(1)


@pytest.mark.parametrize('jour, couleur', [
    ('2026-01-18', 'Vert'), ('2025-01-18', 'Blanc'), ('2025-05-06', 'Rouge'), ('2026-12-28', 'Violet'), ('2025-12-28', 'Rouge'),
    ('2025-12-26', 'Rouge'), ('2025-12-27', 'Blanc'), ('2025-05-26', 'Blanc'), ('2025-05-28', 'Blanc'), ('2025-06-07', 'Rouge'),
    ('2025-08-14', 'Violet'), ('2025-09-24', 'Blanc'), ('2025-09-19', 'Rouge'), ('2025-12-14', 'Rose'), ('2025-04-18', 'Noir'),
    ('2025-11-18', 'Blanc'), ('2025-11-03', 'Noir'), ('2025-03-06', 'Rouge'), ('2025-03-05', 'Violet'),
])
def test_couleurs(ordo_1955, jour, couleur):
    assert ordo_1955.office('', '', '', datetime.fromisoformat(jour))['color'].label == couleur


@pytest.mark.parametrize('jour, extrait', [
    ('2025-03-07', 'Au choix'),                 # CN II, 22 : saint Thomas d'Aquin en carême
    ('2025-04-25', 'Litanies majeures'),        # CN III, 2
    ('2024-12-08', 'sauf la messe conventuelle'),    # CN II, 4
])
def test_notes(ordo_1955, jour, extrait):
    assert extrait in ordo_1955.office('', '', '', datetime.fromisoformat(jour))['note']


def test_pas_de_choix_hors_du_careme(ordo_1955):
    assert not any('Au choix' in ordo_1955.office('', '', '', datetime(2025, m, j))['note']
                   for m, j in ((3, 5), (4, 14), (4, 17), (12, 3), (3, 19), (3, 25), (3, 16)))


@pytest.mark.parametrize('abrege, plein', [
    ('S. Agnès, Vierge et Martyre', 'Sainte Agnès, Vierge et Martyre'),
    ('S. Joseph, Époux de la Bse Vierge Marie, Confesseur', 'Saint Joseph, Époux de la Bienheureuse Vierge Marie, Confesseur'),
    ('Dédicace des Basiliques des Ss. Apôtres Pierre et Paul', 'Dédicace des Basiliques des saints Apôtres Pierre et Paul'),
    ('S. Cyprien et Ste Justine, Martyrs', 'Saint Cyprien et sainte Justine, Martyrs'),
])
def test_titres(abrege, plein):
    assert developper(abrege) == plein


def test_calendrier_universel_seulement(ordo_1955):
    with pytest.raises(ValueError, match='seul le calendrier universel'):
        ordo_1955.office('fr', 'strasbourg', '', datetime(2025, 1, 1))
    assert ordo_1955.office('fr', '', '', datetime(2025, 1, 1))['title'].startswith('Circoncision')
