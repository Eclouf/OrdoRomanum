# -*- encoding:utf-8 -*-
"""
    Ordo calculé comparé à Divinum Officium, rubriques 1960 : office, classe, commémoraisons, vêpres de chaque jour.
"""
import re
import sys
from datetime import date, datetime, timedelta
from functools import lru_cache

import pytest

from controllers import Rubriques1960 as R
from references import ANNEES_1960, RACINE, classe_1960, ordo

sys.path.insert(0, str(RACINE / 'scripts'))
from comparer_fiches_do import donnees, meme_office  # noqa: E402


def office(ordination, jour: str) -> dict:
    return ordination.office('FR', '', '', datetime.fromisoformat(jour))


# Jours où le projet suit les Rubriques générales (RG) contre la page calendrier de Divinum Officium (DO).
# « office DO » : l'office complet affiché par DO ce jour-là donne raison au projet.
ECARTS = {
    '2000-04-14': {'commémoraisons'},   # trois mémoires dans DO ; RG 111 d : deux au plus
    '2000-05-31': {'commémoraisons',    # RG 111 c : une seule, la vigile avant sainte Pétronille ; office DO
                   'vêpres'},           # table de concurrence : rien d'une 2e classe aux vêpres d'une 1re
    '2008-01-12': {'titre'},            # RG 78 : la Vierge le samedi
    '2008-01-13': {'commémoraisons'},   # RG 112 a : la Sainte Famille exclut le Baptême du Seigneur ; office DO
    '2011-07-04': {'titre', 'classe'},  # RG 95 : le Précieux Sang est omis quand il tombe le jour du Sacré-Cœur
    '2011-07-03': {'vêpres'},           # même cause
    '2011-09-21': {'commémoraisons'},   # RG 108 et 109 d : Quatre-Temps de septembre, aussi à vêpres
    '2038-07-01': {'vêpres'},           # RG 105 : à classe égale, vêpres du jour
    # Page calendrier incomplète le samedi de la Vierge ; office DO
    '2000-10-21': {'commémoraisons'}, '2008-01-19': {'commémoraisons'}, '2023-10-21': {'commémoraisons'},
    '2025-01-11': {'commémoraisons'},
    # RG 111 c : une seule commémoraison un jour de 2e classe ; office DO
    '2000-09-22': {'commémoraisons'}, '2000-09-23': {'commémoraisons'}, '2011-09-23': {'commémoraisons'},
    '2023-03-04': {'commémoraisons'}, '2023-09-22': {'commémoraisons'}, '2023-09-23': {'commémoraisons'},
    '2026-09-23': {'commémoraisons'}, '2038-09-22': {'commémoraisons'},
    # RG 108 et 109 a : le dimanche remplacé par une fête se commémore dès les premières vêpres ; office DO
    '2008-06-28': {'vêpres'}, '2024-09-28': {'vêpres'}, '2024-12-07': {'vêpres'}, '2025-06-28': {'vêpres'},
    '2026-10-31': {'vêpres'}, '2038-08-14': {'vêpres'},
}
TEMPS = re.compile(r'(Feria|Sabbato|Dominica|Di\w+ \w+ Januarii)\b')


def _cle(titre: str) -> str:
    return re.sub(r'\W+', ' ', titre).strip().lower()


@lru_cache(maxsize=None)
def titres_francais() -> dict[str, str]:
    tables = [t for nom in ('sanctoral', 'temporal', 'mobiles') for t in donnees(nom).values()]
    return {_cle(e['titre_latin']): e['titre'] or e['titre_latin']
            for t in tables for e in (t if isinstance(t, list) else [t])}


def designe(titre_latin: str, celebration) -> bool:
    if TEMPS.match(titre_latin):
        return celebration.de_la_saison or celebration.ident in (
            'easter_sunday', 'vigil_pentecost', 'pentecost', 'sun_pentecost_1')  # « Dominica », « Sabbato » aussi
    if 'Mariæ Sabbato' in titre_latin:
        return celebration.nature == R.SAMEDI
    if 'S. Lucii' in titre_latin:  # « saint Lucius Premier » dans la fiche
        return 'Lucius' in celebration.titre
    return any(meme_office(celebration.titre, t)
               for t in (titres_francais().get(_cle(titre_latin), titre_latin), titre_latin))


def commemoraisons_do(ligne: dict) -> list[tuple[str, bool]]:
    """[(titre latin, à laudes seulement)]"""
    return [(titre, bool(m[1])) for champ in ('complement', 'autre')
            if (m := re.match(r'Commemoratio( ad Laudes tantum)?: (.*)$', ligne[champ])) for titre in m[2].split(' & ')]


def ecarts(ordination, jour: date, ligne: dict) -> set[str]:
    j = ordination.journee('FR', '', '', jour)
    vepres = R.vepres(j, ordination.journee('FR', '', '', jour + timedelta(1)))
    trouves = set()
    if j.office.classe != classe_1960(ligne['rang']):
        trouves.add('classe')
    if not designe(ligne['titre'], j.office):
        trouves.add('titre')

    attendues = commemoraisons_do(ligne)
    if (jour.month, jour.day) == (12, 24):  # RG 30 : la vigile de Noël n'admet rien ; office DO
        attendues = []
    # DO n'écrit ni l'inséparable (RG 110) ni les Sept Douleurs du vendredi de la Passion, mais les affiche dans l'office
    restantes = [c for c in j.commemoraisons if not c.celebration.inseparable
                 and not (j.office.ident == 'fri_lent_5' and 'Sept Douleurs' in c.titre)]
    for titre, laudes_seules in attendues:
        trouvee = next((c for c in restantes if designe(titre, c.celebration)), None)
        if trouvee is None:
            trouves.add('commémoraisons')
            continue
        restantes.remove(trouvee)
        # La fin de semaine et pour sainte Barbe, DO omet « ad Laudes tantum » sans rien commémorer aux vêpres
        if trouvee.laudes_seules != laudes_seules and (
                laudes_seules or (jour.weekday() < 5 and 'Barbaræ' not in titre)):
            trouves.add('commémoraisons')
    if restantes:
        trouves.add('commémoraisons')

    indications = ligne['indications']
    du_jour = {c.titre for c in j.commemoraisons}
    nouvelles = [c for c in vepres.commemoraisons if vepres.du_lendemain or c.titre not in du_jour]
    if vepres.du_lendemain != indications.startswith('Vesp. de seq.') or bool(nouvelles) != ('com. de' in indications):
        trouves.add('vêpres')
    return trouves


@pytest.mark.parametrize('annee', ANNEES_1960)
def test_annee_entiere(ordination, annee):
    obtenus = {jour: e for jour, ligne in ordo('1960', annee).items()
               if (e := ecarts(ordination, date.fromisoformat(jour), ligne))}
    assert obtenus == {jour: e for jour, e in ECARTS.items() if jour.startswith(str(annee))}


@pytest.mark.parametrize('jour, classe, extrait', [
    ('2025-08-14', 2, "Vigile de l'Assomption"),
    ('2025-08-15', 1, 'Assomption'),
    ('2025-09-21', 2, 'Dimanche après la Pentecôte'),
    ('2025-09-28', 2, 'Dimanche après la Pentecôte'),
    ('2025-03-09', 1, '1e Dimanche de Carême'),
    ('2025-06-11', 1, 'Quatre-Temps de Pentecôte'),
    ('2024-11-17', 2, "6E DIMANCHE APRÈS L'ÉPIPHANIE"),
    ('2025-11-23', 2, '24e Dimanche après la Pentecôte'),
    ('2025-11-30', 1, '1ER DIMANCHE DE L’AVENT'),
    ('2025-12-17', 2, 'Quatre-Temps de l’Avent'),
    ('2025-04-18', 1, 'Vendredi Saint'),
    ('2025-04-20', 1, 'Pâques'),
    ('2026-03-19', 1, 'Saint Joseph'),
    ('2026-05-23', 1, 'Vigile de la Pentecôte'),
    ('2025-06-27', 1, 'Cœur de Jésus'),
    ('2026-06-12', 1, 'Cœur de Jésus'),
    ('2026-08-10', 2, 'Laurent'),
    ('2026-10-25', 1, 'Christ Roi'),
    ('2025-11-02', 2, 'Dimanche après la Pentecôte'),
    ('2026-11-02', 1, 'Défunts'),
    ('2026-11-30', 2, 'André'),
    ('2026-12-01', 3, "Mardi de la première semaine de l'Avent"),
    ('2026-12-03', 3, 'François Xavier'),
    ('2026-12-08', 1, 'Immaculée Conception'),
    ('2026-12-21', 2, 'Thomas'),
    ('2026-12-27', 2, "Dimanche dans l'Octave"),
    ('2025-01-05', 2, 'Nom de Jésus'),
    ('2024-01-02', 2, 'Nom de Jésus'),
    ('2024-12-08', 1, 'Conception'),
    ('2024-04-08', 1, 'Annonciation'),
    ('2008-03-31', 1, 'Annonciation'),
    ('2008-04-01', 1, 'Joseph'),
    ('2025-09-14', 2, 'Croix'),
    ('2026-11-01', 1, 'tous les saints'),
    ('2025-11-03', 1, 'Défunts'),
    ('2025-12-18', 2, 'Avent'),
])
def test_dates_choisies(ordination, jour, classe, extrait):
    fete = office(ordination, jour)
    assert extrait in fete['title']
    assert fete['degree'] == classe == classe_1960(ordo('1960', int(jour[:4]))[jour]['rang'])


def test_office_complet(ordination):
    """Ce que reçoivent l'interface et la ligne de commande."""
    fete = office(ordination, '2024-12-08')
    assert fete['commemorations'] == [
        {'title': "2e DIMANCHE DE L'AVENT", 'lauds_only': False, 'privileged': True}]
    assert fete['com'] == fete['mass']['commemoration'] == "2e DIMANCHE DE L'AVENT"
    assert "Commémoration: 2e DIMANCHE DE L'AVENT" in fete['lauds']
    assert (fete['vespers_of'], fete['transferred_from']) == ('today', None)

    fete = office(ordination, '2024-04-08')
    assert fete['transferred_from'] == '2024-03-25'
    assert 'Hérodion' in fete['martyrology'][0]  # le martyrologe est celui du 8 avril


@pytest.mark.parametrize('jour, vepres', [
    ('2026-08-29', 'Premières vêpres : 14e Dimanche après la Pentecôte'),
    ('2023-12-23', "Premières vêpres : 4e DIMANCHE DE L'AVENT"),  # la vigile de Noël tombe un dimanche
])
def test_premieres_vepres(ordination, jour, vepres):
    assert office(ordination, jour)['vespers'].lower().replace('’', "'") == vepres.lower()


@pytest.mark.parametrize('jour, titres', [
    ('2026-01-19', ['Saints Marius, Marthe Audifax et Abachum', 'Saint Canut, Roi et Martyr']),
    ('2026-02-09', ['Sainte Apollonie, Vierge et Martyre']),
    ('2025-08-09', ['Saint Romain, Martyr']),             # la vigile de saint Laurent est omise, pas la mémoire
    ('2025-02-22', ['Saint Paul (même conclusion)']),
    ('2024-12-25', []),                                   # sainte Anastasie : à la 2e messe seulement
])
def test_commemoraisons(ordination, jour, titres):
    assert [c['title'] for c in office(ordination, jour)['commemorations']] == titres


# Jours où d'autres calculs d'ordo se trompent (issue 5888 de Divinum Officium)
@pytest.mark.parametrize('jour, office_attendu, commemoraisons, vepres, commemoraisons_a_vepres', [
    # RG 33 : pas de vigile quand la fête est transférée
    ('2057-06-28', 'Férie', [], 'Cœur de Jésus', []),
    # RG 111 a : rien d'ordinaire un jour de 1re classe, même transféré
    ('2027-04-05', 'Annonciation', [], 'Annonciation', []),
    ('2038-06-25', 'Nativité de Saint Jean', [], 'Nativité de Saint Jean', []),
    # RG 91 : une fête de 2e classe avant la vigile de l'Ascension
    ('2067-05-11', 'Philippe et Jacques', ["Vigile de l'Ascension"], 'Ascension', []),
    # RG 105 : à classe égale, vêpres du jour et mémoire du dimanche
    ('2028-03-25', 'Annonciation', ['Samedi de la 3e semaine de Carême'], 'Annonciation', ['4e Dimanche de Carême']),
    # RG 104 et 112 a : l'Épiphanie le samedi, sans la Sainte Famille
    ('2029-01-06', 'Épiphanie', [], 'Épiphanie', []),
])
def test_cas_difficiles(ordination, jour, office_attendu, commemoraisons, vepres, commemoraisons_a_vepres):
    d = date.fromisoformat(jour)
    j = ordination.journee('FR', '', '', d)
    v = R.vepres(j, ordination.journee('FR', '', '', d + timedelta(1)))
    assert office_attendu in j.office.titre and vepres in v.office.titre
    assert [c.titre for c in j.commemoraisons] == commemoraisons
    assert [c.titre for c in v.commemoraisons] == commemoraisons_a_vepres


@pytest.mark.parametrize('jour, couleur', [
    ('2026-01-07', 'Blanc'), ('2026-01-19', 'Vert'), ('2026-02-03', 'Violet'), ('2026-04-15', 'Blanc'),
    ('2026-04-03', 'Noir'), ('2026-05-27', 'Rouge'), ('2026-05-31', 'Blanc'), ('2026-06-03', 'Vert'),
    ('2026-09-23', 'Violet'), ('2026-09-21', 'Rouge'), ('2026-10-03', 'Blanc'), ('2026-12-13', 'Rose'),
])
def test_couleurs(ordination, jour, couleur):
    assert office(ordination, jour)['color'].label == couleur


def test_messe_de_l_aurore(ordination):
    assert 'Anastasie' in str(office(ordination, '2024-12-25')['mass'])


def test_annees_bissextiles(ordination):
    assert 'thias' in office(ordination, '2028-02-25')['title']
    assert 'thias' in office(ordination, '2025-02-24')['title']


def test_periode(ordination):
    offices = ordination.get_office_for_period(datetime(2025, 12, 30), datetime(2026, 1, 2),
                                               country='FR', diocese='', congregation='')
    assert [j.day for j in offices] == [30, 31, 1, 2]
    with pytest.raises(ValueError):
        ordination.get_office_for_period(datetime(2025, 1, 2), datetime(2025, 1, 1))
