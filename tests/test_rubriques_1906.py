# -*- encoding:utf-8 -*-
"""
    Ordo de 1906 comparé au calendrier d'un bréviaire de cette année-là, puis à Divinum Officium, version « Tridentine - 1906 ».

    Sigles : voir controllers/Rubriques1906.py et tests/README.md.
"""
import re
from datetime import date, datetime, timedelta

import pytest

from controllers import Rubriques1906 as R
from controllers.Ordo1906 import DOCTEURS, OCTAVES_1906
from references import ANNEES, ANNEES_1954, calendrier_1906, memoires_1906, ordo, vepres_1906
from test_rubriques_1954 import ecarts, fixes, meme, rapprocher
from test_rubriques_1955 import COURANTS, decrire, mots


# --- Le calendrier du bréviaire ----------------------------------------------------------------

RITES = ((r'simplex de praecepto', R.SIMPLE), (r'1\. cl', R.PREMIERE), (r'2\. cl', R.SECONDE), (r'maj', R.MAJEUR), (r'semid', R.SEMIDOUBLE),
         (r'\bdup|\bd\.', R.DOUBLE), (r'^De Oct', R.SEMIDOUBLE), (r'', R.SIMPLE))
FIXES = {jour: texte for jour, texte in calendrier_1906().items() if re.match(r'\d\d-\d\d', jour)}
# Trop courts, ou écrits autrement dans les données
NOMS = {'02-24': 'Matthias', '09-19': 'Janvier', '01-06': 'Épiphanie', '03-17': 'Patrick', '05-05': 'Pie V', '07-11': 'Pie Ier', '08-04': 'Dominique'}


def du_calendrier(texte: str) -> tuple[int, str, int]:
    """Rite, nature et nombre des mémoires ; -1 pour « Com. Octavarum », toutes les octaves en cours."""
    texte = re.sub(r'^Com\. Omnium.*et (?=de Oct)|^Com\. (?=S\. Pauli)', '', texte)     # 2 novembre, 30 juin : le mot est dans le titre
    tete, _, memoires = texte.partition('Com. ')
    nature = R.OCTAVE if re.match(r'(De )?Oct', tete, re.I) else R.VIGILE if tete.startswith('Vig') else R.FETE
    nombre = len(re.split(r' et (?=S\.|SS\.|Oct|Vig)', memoires)) if memoires else 0
    return next(r for t, r in RITES if re.search(t, tete, re.I)), nature, -1 if re.search(r'Octavarum|Octt', memoires) else nombre


# Jours où le calendrier abrège ce que le propre du même bréviaire dit en entier
ABREGES = {
    '08-16': 'In Laudibus fit com. Oct. Assumpt. et Octavae S. Laurentii',
    '12-24': '« Vigilia », sans dire qu’elle est privilégiée',
    '12-30': '« De Dom. infra Oct. Nativit. vel de Oct. »',
}


def test_calendrier_du_breviaire(ordo_1906):
    """B06, Kalendarium : chaque jour de l'année, l'office, son rite et ses mémoires."""
    ecarts_ = {}
    for jour, texte in FIXES.items():
        j = fixes(ordo_1906, jour)
        if not texte or not j:
            assert not texte and not j, jour
            continue
        (rite, nature, nombre), o = du_calendrier(texte), j.office
        latins = mots((o.fiche or {}).get('titre_latin', '')) - {m[:6] for m in COURANTS}
        faux = [quoi for quoi, oui in (
            ('rite', rite != o.rite), ('nature', nature != o.nature),
            ('nom', nature == R.FETE and not mots(texte) & latins and NOMS.get(jour, '-') not in o.titre),
            ('mémoires', nombre != len(j.commemoraisons) and not (nombre < 0 and len(j.commemoraisons) > 1)),
            ('docteur', bool(re.search(r'et (Eccl\. )?D(oct)?\.', texte)) != o.docteur)) if oui]
        if faux:
            ecarts_[jour] = faux, texte, o.titre, [c.titre for c in j.commemoraisons]
    assert ecarts_.keys() == ABREGES.keys(), ecarts_


@pytest.mark.parametrize('ident, jour, latin', [
    ('Nom', '2025-01-19', 'Dom. ij. post Epiph.'), ('Quad5-5/fête', '2026-03-27', 'Feria vj. post Dom. Passionis'),
    ('Pasc3-0', '2026-04-26', 'Dom. iij. post Pascha'), ('Pent02-5', '2026-06-12', 'Feria vj. post Oct. Corporis Christi'),
    ('07-DP', '2026-07-05', 'Dom. j. Julii'), ('08-DO', '2026-08-16', 'Dom. infra Octavam Assumpt.'),
    ('09-DO', '2026-09-13', 'Dom. infra Oct. Nativit. B. M. V.'), ('09-DT', '2026-09-20', 'Dom. iij. Septembris'),
    ('10-DP', '2026-10-04', 'Dom. j. Octobris'),
])
def test_fetes_mobiles_du_breviaire(ordo_1906, ident, jour, latin):
    office = ordo_1906.journee('', '', '', date.fromisoformat(jour)).office
    assert office.ident == ident and office.rite == du_calendrier(calendrier_1906()[latin])[0]
    assert {t for t in calendrier_1906() if t not in FIXES} >= {latin}


def test_docteurs():
    """B06 : « Conf. et Doct. », seuls doubles mineurs qui se transfèrent."""
    assert {j for j, t in FIXES.items() if re.search(r'et (Eccl\. )?D(oct)?\.', t)} == DOCTEURS


# --- Les vêpres du bréviaire -------------------------------------------------------------------

# Le renvoi ne nomme que l'office qui finit ; les autres mémoires sont écrites le lendemain
SUITE_LE_LENDEMAIN = {'01-24', '05-26', '07-31', '08-27'}


def memoires_des_vepres(texte: str) -> int:
    """Sans la férie, que le calendrier fixe n'a pas."""
    texte = re.sub(r'com\. Feriae tantum|sine com.*|Feriae in Quadrag\. (?=et)|Feriae et | et Feriae|Fer\. et ', '', texte)
    return len(re.findall(r'com[.m]|pro S|(?:et|ac|Postea|Deinde|,)(?: de)? (?=SS?\.|Nativ|Oct|seq\.)',
                          re.sub(r'Postea fit com\.', 'Postea', texte)))


def test_vepres_du_breviaire(ordo_1906):
    """B06, fin de chaque office : « Vesperae a Capitulo de sequenti, com. praec. »… ; le calendrier fixe seul."""
    def journee(d: date) -> R.Journee:
        return R.resoudre(d, [c for c in ordo_1906._celebrations(d) if re.match(r'\d\d-\d\d', c.ident)])

    for jour, texte in vepres_1906().items():
        d = next(d for d in (date(annee, *map(int, jour.split('-'))) for annee in range(2025, 2045))
                 if all((d + timedelta(n)).weekday() != 6 for n in (-1, 0, 1, 2)))
        v = R.vepres(journee(d), journee(d + timedelta(1)))
        assert (v.de == 'tomorrow') == bool(re.search(r'\bde (seq|die)', texte)), (jour, texte)
        assert v.du_chapitre == ('a Cap' in texte), (jour, texte)
        if jour not in SUITE_LE_LENDEMAIN:
            assert len(v.commemoraisons) == memoires_des_vepres(texte), (jour, texte, [c.titre for c in v.commemoraisons])


# --- Les tables --------------------------------------------------------------------------------

def test_ordre_et_table_d_occurrence():
    """L'ordre qui choisit l'office du jour dit la même chose que la table imprimée."""
    for ligne, cases in R.OCC.items():
        for colonne, n in zip(R.COLONNES_OCC, map(int, cases.split()), strict=True):
            if n in (1, 3, 5) and ligne != colonne:
                assert R.ORDRE.index(colonne) < R.ORDRE.index(ligne), (ligne, colonne)
            elif n in (2, 4, 6) and ligne != colonne:
                assert R.ORDRE.index(ligne) < R.ORDRE.index(colonne), (ligne, colonne)
    assert all(len(c.split()) == len(R.COLONNES_CONC) for c in R.CONC.values())


# --- Divinum Officium --------------------------------------------------------------------------

def annees(*jours: str, parmi=ANNEES) -> str:
    return ' '.join(f'{a}-{j}' for a in parmi for j in jours)


def meme_06(latin: str, c: R.Celebration) -> bool:
    """DO nomme parfois l'octave du nom de sa fête : « Commemoratio: In Epiphania Domini »."""
    mot = OCTAVES_1906.get(c.octave, ('', '', ''))[2]
    return c.nature == R.OCTAVE and bool(mot) and mot in latin and not latin.startswith('Dominica') or meme(latin, c)


# Jours où le projet suit B06 contre la page calendrier de Divinum Officium (DO), par cause.
ECARTS = {
    # B06 : au calendrier depuis 1904, double ; DO ne l'a pas. D'où saint Athanase au 21 mai en 2038
    'saint Jean-Baptiste de la Salle': '2008-05-15 2024-05-14 2024-05-15 2025-05-14 2025-05-15 2026-05-15 2038-05-15 2038-05-20 '
                                       '2038-05-21',
    # RG X, 1 ; B06 : « Gregorii Nazianzeni Episc., Conf. et Doct. », il se transfère
    'saint Grégoire de Nazianze': '2024-05-10 2024-05-11',
    # PR, 13 janvier : le deuxième dimanche, sans place avant la Septuagésime, se dit le premier jour libre de double après
    # l'octave ; DO le met au 14 janvier, à la place d'un double. D'où saint Hilaire et la suite de ses transferts
    'deuxième dimanche après l’Épiphanie': '2008-01-14 2008-01-16 2008-02-12 2008-02-13 2008-02-14',
    # RG X, 1 : un double mineur ne se transfère pas, il se commémore ; DO reporte saint Fabien et saint Sébastien au 13 février
    'double mineur empêché': '2008-01-20',
    # RG XI, 7 ; NOT 2, 2 et 3 : ni le dimanche in Albis, ni le jour octave de la Vierge et des Apôtres ne cèdent leurs vêpres
    'jours octaves': '2008-08-22 2024-08-22 2025-04-27 2025-08-22 2026-07-06 2026-08-22 2038-07-06',
    # CONC : un double majeur garde ses vêpres contre un mineur ; à rite égal, la fête du Seigneur, puis la primaire (RG X, 6)
    'noblesse': '2008-08-06 2024-03-21 2024-08-06 2024-09-14 2025-08-06 2026-08-06 2038-08-06 2038-09-19 2038-05-11 2038-05-13',
    # RG VI, 2 : rien de la vigile en avent, en carême et aux Quatre-Temps
    'vigiles omises': '2008-02-24 2008-09-20 2008-12-20 2024-02-24 2024-09-20 2024-12-20 2025-09-20 2025-12-20 2026-02-23 '
                      '2026-09-19 2026-12-19 2038-11-29 2038-12-20',
    # RG IX, 4 et 5 : la 1re classe ne garde rien des doubles et des simples
    '1re classe': '2026-06-12 2038-06-25 2038-07-02',
    # B06 : « VII. Dolorum B. M. V. duplex majus. Com. Feriae »
    'vendredi de la Passion': '2008-03-14 2024-03-22 2025-04-11 2026-03-27 2038-04-16',
    # RG IX, 7 ; B06 : « Patrocinii S. Joseph. Com. Dnicae »
    'dimanche empêché': '2008-04-13 2008-05-18 2024-04-21 2024-05-26 2025-05-11 2025-06-15 2026-04-26 2026-05-31 2038-05-16 '
                        '2038-06-20 2038-08-15',
    # RG IV, 2 : « Officium fit sicut infra Octavam cum commemoratione Octavae » ; l'office de DO le fait, sa page l'omet
    'octave le dimanche': '2008-01-12 2024-01-07 2024-05-12 2024-06-02 2025-01-12 2025-06-01 2025-06-22 2026-01-11 2026-06-07 '
                          '2038-01-10 2038-06-27',
    # B06 : « Com. Octavarum » ; de même pour les autres jours à plusieurs mémoires : la page de DO n'en écrit qu'une
    'octaves de Noël': annees('01-02', '01-03', '12-27', '12-28', '12-29', '12-30', '12-31'),
    'plusieurs mémoires': '2008-02-06 2008-05-04 2008-05-10 2008-05-25 2008-09-28 2024-05-25 2024-09-22 2025-01-19 2025-04-14 '
                          '2025-06-12 2025-09-28 2026-05-17 2038-06-06 2038-06-12 2038-06-19 2038-08-22',
    # PR, 24 décembre : la vigile a son office propre, sans mémoire de la férie
    'vigile de Noël': annees('12-24'),
}

# De même pour les mémoires de laudes (L) et de vêpres (V), comparées à l'office complet.
ECARTS_DES_MEMOIRES = {
    'saint Jean-Baptiste de la Salle': '2024-05-14V 2024-05-15L 2024-05-15V 2026-05-14V 2026-05-15L 2026-05-15V 2038-05-15V '
                                       '2038-05-20V 2038-05-21V',
    'saint Grégoire de Nazianze': '2024-05-10V 2024-05-11L 2024-05-11V',
    'jours octaves': '2024-08-22V 2026-07-06V 2026-08-22V 2038-07-06V',
    'noblesse': '2024-03-21V 2024-08-06V 2024-09-14V 2026-08-06V 2038-08-06V 2038-09-19V',
    '1re classe': '2026-06-12L 2038-06-25L 2038-07-02L',
    # RG V, 2 et XI, 8 : le simple finit à none
    'simple à none': '2024-03-07V 2026-03-07V 2038-03-07V',
    # RG IX, 11 : la férie majeure avant le simple, l'octave de la Fête-Dieu avant une octave commune
    'ordre des mémoires': '2024-03-07L 2026-03-07L 2038-04-16V 2038-06-26V',
    # RG IX, 11 : l'office qui commence avant le dimanche empêché ; sauf PR, 29 décembre : « cum commem. Dnicae et Octavarum »
    'rang du dimanche': '2024-12-29V 2038-06-06V',
    # RG IX, 4 à 6 : « In secundis Vesperis fit commem. de Duplici, Semiduplici et Dominica sequentibus »
    'office du lendemain': '2024-05-09V 2024-05-30V 2024-08-15V 2026-06-04V 2026-08-15V 2038-04-27V 2038-06-03V 2038-06-24V '
                           '2038-08-15V 2038-11-28V',
    # PR, samedi avant la Pentecôte ; RG IX, 7 : les doubles empêchés, à laudes et aux deux vêpres
    'doubles à la Trinité': '2024-05-25V 2024-05-26L 2024-05-26V 2026-05-30V 2026-05-31L 2026-05-31V 2038-06-19V 2038-06-20L',
    # RG IX, 6 : l'octave de la Fête-Dieu, « quocumque Festo »
    'octave de la Fête-Dieu': '2038-06-25V 2038-06-28V 2038-06-29V',
    # PR, jour octave : ni le septième jour à ses premières vêpres, ni aux secondes autre chose que saint Jean (RG XI, 7)
    'jour octave de la Fête-Dieu': '2024-06-05V 2024-06-06V 2026-06-11V 2038-06-30V 2038-07-01V',
    # RG IX, 4 : « Quod si Festum solemne venerit in quacumque Dnica, fit commemoratio de ea in utrisque Vesperis et Laudibus »
    'Assomption le dimanche': '2038-08-14V 2038-08-15L',
    # RG IX, 6 : aux premières vêpres d'une fête de 2e classe, « de Dominica vero non fit commem. »
    'dimanche avant une 2e classe': '2026-08-23V 2026-09-20V',
    # B06, 13 août : « In ij. Vesp. fit com. S. Eusebii »
    'saint Eusèbe': '2024-08-13V 2026-08-13V 2038-08-13V',
    # RG VIII, 2 : la même personne ne se commémore pas ; B06, 13 septembre : « Com. Dnicae »
    'Nom de Marie': '2026-09-12V 2038-09-11V 2038-09-12V',
    # RG IX, 7 : « De Feriis secunda Rogationum in Laudibus tantum »
    'Rogations': '2026-05-11V',
    # DO dit deux fois la même octave, ou oublie le simple
    'octave de la Nativité de Notre-Dame': '2024-09-10V 2026-09-10V 2038-09-10V',
    'plusieurs mémoires': '2024-09-21V 2024-09-22L 2038-08-22L',
}


def sans_habillage(ligne: dict) -> dict:
    """Cette page écrit « dirge » le jour où l'on dit l'office des Défunts, et « De Dominica » pour un dimanche déplacé."""
    return ligne | {cle: re.sub(r'\bdirge\b *|^De (?=Dominica)', '', ligne[cle]) for cle in ('titre', 'complement', 'autre')}


@pytest.mark.parametrize('annee', ANNEES)
def test_annee_entiere(ordo_1906, annee):
    trouves = {jour for jour, ligne in ordo('1906', annee).items() if ecarts(ordo_1906, date.fromisoformat(jour), sans_habillage(ligne))}
    assert trouves == {j for jours in ECARTS.values() for j in jours.split() if j.startswith(str(annee))}


@pytest.mark.parametrize('annee', ANNEES_1954)
def test_memoires_de_laudes_et_de_vepres(ordo_1906, annee):
    """Titre et ordre de chaque mémoire, dans l'office complet de Divinum Officium."""
    trouves = set()
    for ligne in memoires_1906(annee):
        jour, laudes = date.fromisoformat(ligne['date']), ligne['heure'] == 'laudes'
        memoires = (ordo_1906.journee('', '', '', jour) if laudes else ordo_1906.vepres(jour)).commemoraisons
        seules, meme_ordre = rapprocher([t for t in ligne['memoires'].split(' / ') if t], [m.celebration for m in memoires], meme_06)
        if seules or not meme_ordre:
            trouves.add(f"{ligne['date']}{'L' if laudes else 'V'}")
    assert trouves == {j for jours in ECARTS_DES_MEMOIRES.values() for j in jours.split() if j.startswith(str(annee))}


# --- Cas choisis -------------------------------------------------------------------------------

@pytest.mark.parametrize('jour, office, rang, memoires', [
    ('2025-01-05', 'Vigile de l’Épiphanie', 'Semi-double', ['Saint Télesphore, Pape et Martyr']),                       # B06 : semid.
    ('2026-01-11', 'Dimanche dans l’octave de l’Épiphanie', 'Dimanche', [                                                # sans la Sainte Famille
        '6e jour dans l’octave de l’Épiphanie', 'Saint Hygin, Pape et Martyr']),
    ('2024-02-22', 'Chaire de saint Pierre Apôtre à Antioche', 'Double majeur', ['Saint Paul, Apôtre', 'Jeudi de la 1e semaine de Carême']),
    ('2026-05-01', 'Saints Philippe et Jacques', 'Double de 2e classe', []),
    ('2026-05-15', 'Saint Jean-Baptiste de la Salle', 'Double', ['2e jour dans l’octave de l’Ascension']),
    ('2026-05-25', 'Lundi dans l’octave de la Pentecôte', 'Double de 1re classe', []),
    ('2026-06-05', 'Saint Boniface', 'Double', ['2e jour dans l’octave du Très Saint Corps du Christ']),                 # RG VII, 3
    ('2026-06-13', 'Saint Antoine de Padoue', 'Double', []),                                                            # le Sacré-Cœur est sans octave
    ('2026-06-28', '5e dimanche après la Pentecôte', 'Dimanche', [
        'Saint Léon, Pape et Confesseur', '5e jour dans l’octave de la Nativité de saint Jean-Baptiste']),
    ('2038-07-01', 'Octave du Très Saint Corps du Christ', 'Double', [                                                  # RG XI, 7
        'Octave de la Nativité de saint Jean-Baptiste', '3e jour dans l’octave des saints Apôtres Pierre et Paul']),
    ('2026-08-22', 'Octave de l’Assomption', 'Double', [
        'Vigile de saint Barthélemy, Apôtre', 'Saints Timothée, Hippolyte et Symphorien, Martyrs']),
    ('2026-11-02', '2e jour dans l’octave de la Toussaint', 'Semi-double', []),                                         # B06 : « et de Oct. »
    ('2024-12-08', 'Immaculée Conception', 'Double de 1re classe', ['2e dimanche de l’Avent']),
    ('2023-12-24', 'Vigile de la Nativité', 'Vigile privilégiée', ['4e dimanche de l’Avent']),
    ('2026-12-27', 'Saint Jean, Apôtre', 'Double de 2e classe', [                                                        # PR, 27 décembre
        '3e jour dans l’octave de la Nativité', '2e jour dans l’octave de saint Étienne']),
    ('2026-12-30', 'Dimanche dans l’octave de la Nativité', 'Dimanche', [
        '6e jour dans l’octave de la Nativité', '5e jour dans l’octave de saint Étienne',
        '4e jour dans l’octave de saint Jean, Apôtre et Évangéliste', '3e jour dans l’octave des saints Innocents']),
    ('2008-01-16', '2e dimanche après l’Épiphanie', 'Dimanche avancé dans la semaine', ['Saint Marcel, Pape et Martyr']),
])
def test_occurrence(ordo_1906, jour, office, rang, memoires):
    titre, commemorees = decrire(ordo_1906, jour)
    assert titre.startswith(office) and commemorees == memoires
    assert ordo_1906.office('', '', '', datetime.fromisoformat(jour))['rank'] == rang


@pytest.mark.parametrize('origine, jour, titre', [
    ('1997-02-02', '1997-02-03', 'Purification'),                   # RG X, 1 : au lendemain
    ('2008-01-20', '2008-01-28', 'Le Saint Nom de Jésus'),          # PR : si son dimanche est la Septuagésime
    ('2008-03-19', '2008-04-02', 'Saint Joseph'),                   # PR : au mercredi après l'octave de Pâques
    ('2024-03-25', '2024-04-08', 'Annonciation'),                   # PR : au lundi
    ('2026-02-22', '2026-02-25', 'Chaire de saint Pierre'),         # RG X : premier jour libre
    ('2028-07-02', '2028-07-03', 'Le Très Précieux Sang'),          # PR : devant la Visitation, fête primaire
    ('2025-09-21', '2025-09-28', 'Les Sept Douleurs'),              # PR : au dimanche suivant
    ('2026-10-04', '2026-10-05', 'Saint François d’Assise'),
    ('2024-05-09', '2024-05-11', 'Saint Grégoire de Nazianze'),     # RG X, 1 : un Docteur
])
def test_transferts(ordo_1906, origine, jour, titre):
    fete = ordo_1906.office('', '', '', datetime.fromisoformat(jour))
    assert fete['title'].startswith(titre) and fete['transferred_from'] == origine
    assert not decrire(ordo_1906, origine)[0].startswith(titre)


def test_aucune_fete_perdue(ordo_1906):
    for annee in range(1900, 2101, 2):
        a = ordo_1906._annee(annee)
        placees = [(f.ident, origine) for f, origine in a._ajouts.values()]
        assert sorted(placees) == sorted((ident, j) for j, fetes in a._retraits.items() for ident in fetes), annee


def test_dimanches_apres_l_epiphanie(ordo_1906):
    """RG IV, 4 et 5 : chaque dimanche après l'Épiphanie se dit une fois par an, dans la semaine s'il n'a pas de place."""
    for annee in range(1950, 2051, 4):
        codes = [d.ident for n in range(359) if (d := ordo_1906.journee('', '', '', date(annee, 1, 1) + timedelta(n)).dimanche)]
        assert sum(bool(re.match(r'Epi[2-6]', c)) for c in codes) == 5 and len(set(codes)) == len(codes), annee


@pytest.mark.parametrize('jour, de, office, memoires', [
    ('2026-01-01', 'today', 'Circoncision', ['Octave de saint Étienne']),
    ('2026-06-11', 'today', 'Octave du Très Saint Corps', []),                       # PR : « sine ulla commemoratione »
    ('2024-05-17', 'today', 'Saint Pascal Baylon', ['Saint Venant, Martyr', 'Vendredi après l’octave de l’Ascension']),
    ('2024-12-29', 'today', 'Saint Thomas', ['Dimanche dans l’octave de la Nativité', '6e jour dans l’octave de la Nativité',
                                            '4e jour dans l’octave de saint Étienne', '3e jour dans l’octave de saint Jean, Apôtre et Évangéliste',
                                            '2e jour dans l’octave des saints Innocents']),
    ('2026-12-31', 'tomorrow', 'Circoncision', []),                                  # PR : « Et nulla fit commemoratio »
])
def test_vepres(ordo_1906, jour, de, office, memoires):
    v = ordo_1906.vepres(date.fromisoformat(jour))
    assert v.de == de and v.office.titre.startswith(office)
    assert [c.titre for c in v.commemoraisons] == memoires


@pytest.mark.parametrize('jour, couleur', [
    ('2026-01-11', 'Blanc'), ('2026-01-16', 'Rouge'), ('2026-01-18', 'Blanc'), ('2026-02-18', 'Violet'), ('2026-06-23', 'Violet'),
    ('2026-07-05', 'Rouge'), ('2026-08-13', 'Rouge'), ('2026-09-20', 'Blanc'), ('2026-11-02', 'Blanc'), ('2026-12-28', 'Violet'),
])
def test_couleurs(ordo_1906, jour, couleur):
    assert ordo_1906.office('', '', '', datetime.fromisoformat(jour))['color'].label == couleur


@pytest.mark.parametrize('jour, extrait', [
    ('2008-01-16', 'se dit dans la semaine'), ('2025-04-25', 'Litanies majeures'), ('2026-01-19', 'ad libitum'), ('2026-10-01', 'de précepte'),
    ('2026-02-23', 'vigile de saint Matthias'), ('2026-11-01', 'vêpres des Défunts'), ('2026-11-02', 'matines et laudes des Défunts'),
])
def test_notes(ordo_1906, jour, extrait):
    assert extrait in ordo_1906.office('', '', '', datetime.fromisoformat(jour))['note']


def test_heures_a_venir(ordo_1906):
    """Les textes de 1906 ne sont pas encore là : l'ordo le dit, et donne déjà les vêpres."""
    jour = date(2026, 12, 26)
    assert ordo_1906.heures('', '', '', jour)['hours'] == ordo_1906.messes('', '', '', jour) == []
    assert 'ne le sont pas encore' in ordo_1906.heures('', '', '', jour)['notices'][0]
    assert [l['label'] for l in ordo_1906.abrege('', '', '', jour)] == ['Vêpres', 'Mémoires à vêpres']


def test_calendrier_universel_seulement(ordo_1906):
    with pytest.raises(ValueError, match='seul le calendrier universel'):
        ordo_1906.office('fr', 'strasbourg', '', datetime(2026, 1, 1))
