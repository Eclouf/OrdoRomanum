# -*- encoding:utf-8 -*-
"""
    Ordo de 1954 comparé au calendrier du missel de 1957, puis à Divinum Officium, version « Divino Afflatu - 1954 ».

    Sigles : voir controllers/Rubriques1954.py et tests/README.md.
"""
import re
from datetime import date, datetime, timedelta

import pytest

from controllers import Rubriques1954 as R
from controllers.Ordo1954 import OCTAVES
from references import ANNEES, ANNEES_1954, calendrier_1957, office_1954, ordo
from test_rubriques_1955 import decrire, meme as meme_1955


# --- Le calendrier du missel -------------------------------------------------------------------

RITES = (('Duplex I classis', R.PREMIERE), ('Duplex II classis', R.SECONDE), ('Duplex majus', R.MAJEUR), ('Semiduplex', R.SEMIDOUBLE),
         ('Duplex', R.DOUBLE), ('Simplex', R.SIMPLE))
DE_1956 = {'05-01', '05-11'}        # saint Joseph Artisan, et les saints Philippe et Jacques reportés au 11


def fixes(ordo_1954, jour: str) -> R.Journee:
    """L'office de ce jour du calendrier sans le temporal ; une année où aucun dimanche ne déplace la vigile ni les Défunts."""
    mois, quantieme = map(int, jour.split('-'))
    j = next(d for d in (date(a, mois, quantieme) for a in range(2025, 2032) if a != 2028)
             if all((d + timedelta(n)).weekday() != 6 for n in (-1, 0, 1)))
    presentes = [c for c in ordo_1954._celebrations(j) if re.match(r'\d\d-\d\d', c.ident) or c.ident == R.DEFUNTS]
    return R.resoudre(j, presentes) if presentes else None


def memoires_du_missel(texte: str) -> int:
    texte = re.sub(r' in secunda Missa|, ac Juvenalis.*|(?<=Ursulae) ac', '', texte)
    return len(re.split(r',? ac | et (?=Octavae|Vigiliae|S\. Romani)', texte)) if texte else 0


def ecarts_au_missel(moteur, calendrier: dict[str, str]) -> dict:
    """MR, Kalendarium : chaque jour de l'année, le rite et le nombre des mémoires."""
    ecarts = {}
    for jour, texte in calendrier.items():
        j = fixes(moteur, jour)
        tete, _, memoires = texte.partition('Com. ')
        if not texte and not j:
            continue
        if not tete:                                            # 5 décembre : « Com. S. Sabbae Abb. »
            assert j.office.categorie == 'SIM' and memoires
            continue
        rite = next((r for t, r in RITES if t in tete.replace(',.', ',')), None)
        if 'Vigilia' in tete and j.office.nature != R.VIGILE or tete.startswith('Octava') and not j.office.jour_octave \
                or rite and rite != j.office.rite or memoires_du_missel(memoires) != len(j.commemoraisons):
            ecarts[jour] = texte, j.office.titre, [c.titre for c in j.commemoraisons]
    return ecarts


# Mémoires que l'office ne fait pas : la vigile du 7 décembre, « in Missali tantum », et sainte Anastasie à l'aurore
AU_MISSEL_SEUL = {'12-07', '12-25'}


def test_calendrier_du_missel(ordo_1954):
    calendrier = {jour: texte for jour, texte in calendrier_1957().items() if jour not in DE_1956}
    assert set(ecarts_au_missel(ordo_1954, calendrier)) == AU_MISSEL_SEUL


# --- Les tables --------------------------------------------------------------------------------

def test_ordre_et_table_d_occurrence():
    """L'ordre qui choisit l'office du jour dit la même chose que la table imprimée."""
    for ligne, cases in R.OCC.items():
        for colonne, n in zip(R.COLONNES_OCC, map(int, cases.split()), strict=True):
            if (ligne, colonne) == ('I', 'O2'):                 # NOT 13 : la case ne vaut que des fêtes secondaires ou locales
                assert n == 6
            elif n in (1, 3, 5):
                assert R.ORDRE.index(ligne) < R.ORDRE.index(colonne), (ligne, colonne)
            elif n in (2, 4, 6):
                assert R.ORDRE.index(colonne) < R.ORDRE.index(ligne), (ligne, colonne)
            elif n:
                assert ligne == colonne
    assert all(len(c.split()) == len(R.COLONNES_CONC) for c in R.CONC.values())


# --- Divinum Officium --------------------------------------------------------------------------

def meme(latin: str, c: R.Celebration) -> bool:
    if '/mémoire' in c.ident:
        return 'Apostoli' in latin and ('Pauli' in latin) == ('Paul' in c.titre)
    if re.search(r'infra octavam|(de|pro) Octava|^Octavæ|Feria VI post Octavam', latin, re.I) and not latin.startswith('Dominica'):
        mot = OCTAVES.get(c.octave, ('', '', ''))[2] or {'Pasc2-3': 'Joseph', 'Pasc5-4': 'Ascens', 'Pent01-4': 'Corporis',
                                                         'Pent02-5': 'Cordis'}.get(c.octave, '')
        return c.nature == R.OCTAVE and mot in latin
    if latin.startswith('Feri'):
        return c.nature in (R.FERIE, R.OCTAVE) or c.nature == R.VIGILE and 'Vigilia' in latin
    return meme_1955(latin, c)


def rapprocher(attendues: list[str], celebrations: list[R.Celebration]) -> tuple[set[str], bool]:
    """Titres sans pendant d'un côté ou de l'autre, et si l'ordre est le même."""
    restantes, rangs, seules = list(attendues), [], set()
    for c in celebrations:
        trouvee = next((t for t in restantes if meme(t, c)), None)
        if trouvee is None:
            seules.add(c.titre)
        else:
            restantes.remove(trouvee)
            rangs.append(attendues.index(trouvee))
    return seules | set(restantes), rangs == sorted(rangs)


def ecarts(moteur, jour: date, ligne: dict) -> set[str]:
    j, v, trouves = moteur.journee('', '', '', jour), moteur.vepres(jour), set()
    if not meme(ligne['titre'], j.office):
        trouves.add('office')
    attendues = []
    for case in (ligne['complement'], ligne['autre']):
        case = re.sub(r'^(m\.t\.v\.)? ?&? ?|\*[IL].*$', '', case).strip()
        if case and not re.match(r'Tempora|Scriptura|Transfer', case):
            attendues += re.sub(r'^Commemoratio[\w &]*: ', '', case).split(' & ')
    # Cette page n'écrit ni saint Pierre avec saint Paul, ni saint Paul avec saint Pierre
    if rapprocher(attendues, [c.celebration for c in j.commemoraisons if '/mémoire' not in c.celebration.ident])[0]:
        trouves.add('mémoires')
    if (v.de == 'tomorrow') != bool(re.search(r'(Vesp\.|p\.) (a cap\. )?de seq', ligne['indications'])):
        trouves.add('vêpres')
    return trouves


# Jours où le projet suit les textes contre la page calendrier de Divinum Officium (DO), par cause.
ECARTS = {
    # AV II, 1 c : une fête primaire est plus noble qu'une secondaire de même rite (saint Benoît et les Sept Douleurs ; les
    # saints Philippe et Jacques et l'Invention de la Croix). RB X, 7 : l'Apôtre avant l'Évangéliste
    'noblesse': '2008-05-02 2024-03-21 2038-05-03 2038-05-04 2038-05-05',
    # AV II, 1 : toutes deux solennelles et primaires ; la fête du Seigneur l'emporte
    'Christ Roi et Toussaint': '2038-10-31',
    # Le rang de sainte Agathe est 3.01 dans DO ; MR : double, comme saint Tite, d'où le partage au capitule
    'sainte Agathe': '2024-02-05 2025-02-05 2026-02-05 2038-02-05',
    # RB VI, 2 ; MR III, 4 et 5 : l'office omet la vigile pendant l'Avent, le carême et les Quatre-Temps
    'vigiles omises': '2008-02-24 2008-09-20 2008-12-20 2024-02-24 2024-09-20 2024-12-20 2025-09-20 2025-12-20 2026-02-23 '
                      '2026-09-19 2026-12-19 2038-11-29 2038-12-20',
    # MR : « Septem Dolorum B. M. V., Duplex majus. Com. Feriae »
    'vendredi de la Passion': '2008-03-14 2024-03-22 2025-04-11 2026-03-27 2038-04-16',
    # AV VII, 1 et 2 ; MR : le dimanche empêché se commémore toujours
    'dimanche empêché': '2008-05-18 2024-01-07 2024-05-26 2025-01-12 2025-06-15 2026-01-11 2026-05-31 2038-01-10 2038-06-20 '
                        '2038-08-15',
    # RB VII, 1 : le dimanche dans une octave la commémore ; la page de DO l'omet, son office le fait
    'octave le dimanche': '2008-04-13 2008-05-04 2008-05-25 2008-06-01 2008-12-30 2024-04-21 2024-05-12 2024-06-02 '
                          '2024-06-09 2024-12-29 2025-05-11 2025-06-01 2025-06-22 2025-12-30 2026-04-26 2026-05-17 '
                          '2026-06-07 2026-06-14 2026-12-30 2038-05-16 2038-06-06 2038-06-27 2038-07-04 2038-12-30',
    # MR : plusieurs mémoires le même jour ; la page de DO n'en écrit qu'une, son office les fait
    'plusieurs mémoires': '2008-02-06 2008-05-10 2008-05-26 2008-05-27 2024-05-25 2025-01-05 2025-04-14 2025-06-12 2025-06-25 '
                          '2025-06-29 2025-07-01 2026-05-27 2038-06-12 2038-06-18 2038-06-19 2038-06-26 2038-06-28 2038-06-30',
    # AV VII, 1 ; NOT 5 : le Précieux Sang, fête secondaire, garde à laudes la mémoire du semi-double et de l'octave
    'Précieux Sang': '2038-07-03',
    # NOT 5 : une fête primaire du Seigneur ne garde rien des doubles et des simples
    'Sacré-Cœur': '2026-06-12',
    # AV VII, 3 : aucune mémoire à l'office des Défunts
    'Défunts': '2008-11-03 2025-11-03',
    # MR, 24 décembre : la vigile a son office propre, sans mémoire de la férie
    'vigile de Noël': '2008-12-24 2024-12-24 2025-12-24 2026-12-24 2038-12-24',
}

# De même pour les mémoires de laudes (L) et de vêpres (V), comparées à l'office complet.
ECARTS_DES_MEMOIRES = {
    # AV VII, 5 : « in Vesperis semper fit prima Commemoratio de Officio concurrenti, cujusvis ritus et dignitatis »
    'office en concurrence': '2024-01-07V 2024-12-29V 2026-01-10V 2026-01-11V 2026-03-26V 2038-01-09V 2038-01-10V 2038-04-16V',
    # AV VII, 5 : le jour octave (3) avant le double majeur (4)
    'ordre des mémoires': '2038-06-30V',
    # AV VII, 1 et 2 : « De sequenti Officio, etiam impedito, fit semper Commemoratio » ; seuls en sont exclus le simple et
    # le jour dans une octave commune
    'office du lendemain': '2024-01-01V 2024-05-09V 2024-05-26V 2024-08-15V 2026-04-25V 2026-05-14V 2026-05-26V 2026-06-04V '
                           '2026-08-15V 2038-04-27V 2038-06-03V 2038-06-24V 2038-07-02V 2038-07-03V 2038-08-15V',
    # AV VII, 1 : la 1re classe commémore l'octave privilégiée qui finit, et le dimanche qu'elle empêche
    'octave ou dimanche en 1re classe': '2024-06-06V 2026-06-11V 2038-07-01V 2038-08-14V 2038-08-15L',
    'Précieux Sang': '2038-07-03L',
    'Sacré-Cœur': '2026-06-12L',
    # NOT 9 : le vendredi après l'Ascension et la vigile de la Pentecôte, comme des jours dans une octave commune
    'vigile de la Pentecôte': '2024-05-17V 2038-06-11V',
    # NOT 15 : les féries des Rogations à laudes seulement
    'Rogations': '2026-05-11V',
    # RB V, 2 : le simple qu'une férie majeure réduira demain à une mémoire l'a déjà ce soir
    'saint Saturnin': '2038-11-28V',
    # DO dit deux fois la même octave
    'octave de saint Jean': '2038-06-26V',
    'noblesse': '2024-03-21V 2038-05-03V',
    'Christ Roi et Toussaint': '2038-10-31V',
    'sainte Agathe': '2024-02-05V 2026-02-05V 2038-02-05V',
    # MR, 9 octobre : simple mémoire ; les données de DO disent semi-double, d'où ses secondes vêpres
    'saint Denis': '2024-10-09V 2026-10-09V 2038-10-09V',
}


@pytest.mark.parametrize('annee', ANNEES)
def test_annee_entiere(ordo_1954, annee):
    trouves = {jour for jour, ligne in ordo('1954', annee).items() if ecarts(ordo_1954, date.fromisoformat(jour), ligne)}
    assert trouves == {j for jours in ECARTS.values() for j in jours.split() if j.startswith(str(annee))}


@pytest.mark.parametrize('annee', ANNEES_1954)
def test_memoires_de_laudes_et_de_vepres(ordo_1954, annee):
    """Titre et ordre de chaque mémoire, dans l'office complet de Divinum Officium."""
    trouves = set()
    for ligne in office_1954(annee):
        if ligne['heure'] not in ('laudes', 'vepres'):
            continue
        jour, laudes = date.fromisoformat(ligne['date']), ligne['heure'] == 'laudes'
        memoires = (ordo_1954.journee('', '', '', jour) if laudes else ordo_1954.vepres(jour)).commemoraisons
        attendues = [t.split('|')[0] for t in ligne['memoires'].split(' / ') if t]
        seules, meme_ordre = rapprocher(attendues, [m.celebration for m in memoires])
        if seules or not meme_ordre:
            trouves.add(f"{ligne['date']}{'L' if laudes else 'V'}")
    assert trouves == {j for jours in ECARTS_DES_MEMOIRES.values() for j in jours.split() if j.startswith(str(annee))}


# --- Cas choisis -------------------------------------------------------------------------------

@pytest.mark.parametrize('jour, office, rang, memoires', [
    ('2025-01-05', 'Le Saint Nom de Jésus', 'Double de 2e classe', ['Vigile de l’Épiphanie', 'Saint Télesphore, Pape et Martyr']),
    ('2026-01-05', 'Vigile de l’Épiphanie', 'Vigile privilégiée', ['Saint Télesphore, Pape et Martyr']),
    ('2026-01-16', 'Saint Marcel', 'Semi-double', []),
    ('2026-01-31', '4e dimanche après l’Épiphanie', 'Dimanche avancé au samedi', ['Saint Jean Bosco, Confesseur']),   # RB IV, 4
    ('2024-02-22', 'Chaire de saint Pierre Apôtre', 'Double majeur', ['Saint Paul, Apôtre', 'Jeudi de la 1e semaine de Carême']),
    ('2026-04-22', 'Patronage de saint Joseph', 'Double de 1re classe', ['Saints Soter et Caïus, souverains pontifes et Martyrs']),
    ('2026-05-01', 'Saints Philippe et Jacques', 'Double de 2e classe', []),
    ('2026-05-22', 'Vendredi après l’octave de l’Ascension', 'Semi-double', []),
    ('2026-05-25', 'Lundi dans l’octave de la Pentecôte', 'Double de 1re classe', []),
    ('2026-06-05', '2e jour dans l’octave du Très Saint Corps', 'Semi-double', ['Saint Boniface, Évêque et Martyr']),   # OCC : 2e ordre
    ('2026-06-13', 'Saint Antoine de Padoue', 'Double', ['2e jour dans l’octave du Très Sacré-Cœur de Jésus']),        # 3e ordre
    ('2024-06-30', '6e Dimanche après la Pentecôte', 'Dimanche', [                                                    # AV IV, 7
        'Commémoraison de saint Paul, Apôtre', 'Saint Pierre, Apôtre', '7e jour dans l’octave de la Nativité de saint Jean-Baptiste']),
    ('2026-08-22', 'Cœur Immaculé', 'Double de 2e classe', [                                                          # AV IV, 7
        'Vigile de saint Barthélemy, Apôtre', 'Saints Timothée, Hippolyte et Symphorien, Martyrs']),
    ('2026-11-08', '5e dimanche après l’Épiphanie', 'Dimanche', ['Octave de la Toussaint', 'Les quatre Saints couronnés, Martyrs']),
    ('2023-12-24', 'Vigile de la Nativité', 'Vigile privilégiée', ['4e dimanche de l’Avent']),
    ('2024-12-08', 'Immaculée Conception', 'Double de 1re classe', ['2e dimanche de l’Avent']),                       # OCC
    ('2026-12-30', 'Dimanche dans l’octave de la Nativité', 'Dimanche', ['6e jour dans l’octave de la Nativité']),    # AV IV, 2
])
def test_occurrence(ordo_1954, jour, office, rang, memoires):
    titre, commemorees = decrire(ordo_1954, jour)
    assert titre.startswith(office) and commemorees == memoires
    assert ordo_1954.office('', '', '', datetime.fromisoformat(jour))['rank'] == rang


@pytest.mark.parametrize('origine, jour, titre', [
    ('2024-03-25', '2024-04-08', 'Annonciation'),                   # après l'octave de Pâques
    ('2008-03-19', '2008-04-01', 'Saint Joseph'),                   # la plus noble d'abord (RB X, 7)
    ('2025-11-30', '2025-12-01', 'Saint André'),                    # OCC : dimanche de 1re classe
    ('2026-05-31', '2026-06-01', 'Bienheureuse Vierge Marie Reine'),
    ('2038-07-01', '2038-07-03', 'Le Très Précieux Sang'),          # NOT 13 : l'octave de la Fête-Dieu, puis le Sacré-Cœur
    ('2024-02-25', '2024-02-26', 'Saint Matthias'),
])
def test_transferts(ordo_1954, origine, jour, titre):
    fete = ordo_1954.office('', '', '', datetime.fromisoformat(jour))
    assert fete['title'].startswith(titre) and fete['transferred_from'] == origine
    assert not decrire(ordo_1954, origine)[0].startswith(titre)


def test_aucune_fete_perdue(ordo_1954):
    for annee in range(1950, 2051):
        a = ordo_1954._annee(annee)
        placees = [(f.ident, origine) for f, origine in a._ajouts.values()]
        assert sorted(placees) == sorted((ident, j) for j, fetes in a._retraits.items() for ident in fetes)


def test_dimanches_apres_l_epiphanie(ordo_1954):
    """RB IV, 4 et 5 : chaque dimanche après l'Épiphanie se dit une fois par an, le samedi s'il n'a pas de place."""
    for annee in range(1950, 2051):
        samedi = next(d for d in (date(annee, 1, 13) + timedelta(n) for n in range(7)) if d.weekday() == 5)
        fins_de_semaine = (samedi + timedelta(7 * s + n) for s in range(49) for n in (0, 1))
        codes = [d.ident for jour in fins_de_semaine if jour < date(annee, 12, 25)
                 and (d := ordo_1954.journee('', '', '', jour).dimanche)]
        assert sum(bool(re.match(r'Epi[2-6]', c)) for c in codes) == 5, annee
        assert len(set(codes)) == len(codes), annee


@pytest.mark.parametrize('jour, de, office, memoires', [
    ('2025-01-12', 'tomorrow', 'Octave de l’Épiphanie', [                            # AV II, 1 b ; VI, 4
        'Sainte Famille de Jésus, Marie et Joseph', "1er dimanche après l'Épiphanie"]),
    ('2026-01-19', 'tomorrow', 'Saints Fabien et Sébastien', []),                    # RB VIII, 3 : le simple finit à none
    ('2026-04-04', 'tomorrow', 'Dimanche de la Résurrection', []),
    ('2026-08-21', 'tomorrow', 'Cœur Immaculé', ['Sainte Jeanne-Françoise Frémiot de Chantal, Veuve']),
    ('2026-10-06', 'tomorrow', 'Notre-Dame du Rosaire', ['Saint Bruno, Confesseur']),
    ('2026-11-02', 'tomorrow', '3e jour dans l’octave de la Toussaint', []),         # AV IV, 6
    ('2026-12-26', 'today', 'Saint Étienne', ['Saint Jean, Apôtre et Évangéliste', '2e jour dans l’octave de la Nativité']),
    ('2026-12-31', 'tomorrow', 'Circoncision', []),                                  # NOT 13
])
def test_vepres(ordo_1954, jour, de, office, memoires):
    v = ordo_1954.vepres(date.fromisoformat(jour))
    assert v.de == de and v.office.titre.startswith(office)
    assert [c.titre for c in v.commemoraisons] == memoires


def test_vepres_au_capitule(ordo_1954):
    """AV VI, 4 et CONC : à égalité, tout du suivant dès le capitule."""
    assert ordo_1954.vepres(date(2026, 1, 14)).du_chapitre and not ordo_1954.vepres(date(2026, 1, 16)).du_chapitre


@pytest.mark.parametrize('jour, couleur', [
    ('2026-01-12', 'Blanc'), ('2026-01-18', 'Vert'), ('2026-01-31', 'Vert'), ('2026-04-26', 'Blanc'), ('2026-05-22', 'Blanc'),
    ('2026-05-27', 'Rouge'), ('2026-06-07', 'Blanc'), ('2026-06-23', 'Violet'), ('2026-07-04', 'Rouge'), ('2026-07-05', 'Rouge'),
    ('2026-08-18', 'Blanc'), ('2026-11-02', 'Noir'), ('2026-11-05', 'Blanc'), ('2026-12-09', 'Blanc'), ('2026-12-13', 'Rose'),
    ('2026-12-28', 'Violet'), ('2026-12-30', 'Blanc'), ('2026-02-14', 'Blanc'), ('2026-03-02', 'Violet'), ('2026-01-05', 'Blanc'),
])
def test_couleurs(ordo_1954, jour, couleur):
    assert ordo_1954.office('', '', '', datetime.fromisoformat(jour))['color'].label == couleur


@pytest.mark.parametrize('jour, extrait', [
    ('2026-01-31', 'il se dit le samedi'), ('2025-04-25', 'Litanies majeures'),
    ('2024-12-20', 'vigile de saint Thomas'), ('2026-12-07', 'vigile de l’Immaculée Conception'),       # MR III, 5 et 4
])
def test_notes(ordo_1954, jour, extrait):
    assert extrait in ordo_1954.office('', '', '', datetime.fromisoformat(jour))['note']


def test_calendrier_universel_seulement(ordo_1954):
    with pytest.raises(ValueError, match='seul le calendrier universel'):
        ordo_1954.office('fr', 'strasbourg', '', datetime(2026, 1, 1))
