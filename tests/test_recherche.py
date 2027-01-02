# -*- encoding:utf-8 -*-
"""Moteur de recherche de l'ordo : lecture de la demande, classement des jours, textes."""
from datetime import date

import pytest

from views import donnees, recherche
from views.recherche import Demande, lire

LE_JOUR = date(2026, 12, 31)


def chercher(texte: str, rubriques: str = '1960', annee: int = 2027) -> list[str]:
    demande = lire(texte, annee, LE_JOUR)
    return [j['date'] for j in recherche.trouver(donnees.annee({'year': demande.annee, 'rubrics': rubriques})['days'], demande)]


@pytest.mark.parametrize('texte, attendu', [
    ('25 décembre', (2027, 12, 25)), ('25 dec 2030', (2030, 12, 25)), ('lundi 25 Décembre', (2027, 12, 25)), ('1er mai', (2027, 5, 1)),
    ('25/12', (2027, 12, 25)), ('25/12/2030', (2030, 12, 25)), ('25-12-30', (2030, 12, 25)), ('2030-12-25', (2030, 12, 25)),
    ('mars', (2027, 3, None)), ('mars 2028', (2028, 3, None)), ('3/2028', (2028, 3, None)), ('1962', (1962, None, None)),
    ('demain', (2027, 1, 1)), ('aujourd’hui', (2026, 12, 31)), ('avant-hier', (2026, 12, 29)),
])
def test_dates(texte, attendu):
    lue = lire(texte, 2027, LE_JOUR)
    assert ((lue.annee, lue.mois, lue.jour), lue.mots) == (attendu, ())


def test_mots_et_dates():
    assert lire('violet mars 2028', 2027, LE_JOUR) == Demande(2028, 3, None, ('violet',))
    assert lire('Fête-Dieu 2030', 2027, LE_JOUR) == Demande(2030, mots=('fete dieu',))
    assert lire('la St Joseph', 2027, LE_JOUR).mots == ('saint', 'joseph')
    assert lire('3000', 2027, LE_JOUR) == Demande(2027, mots=('3000',))


def test_dates_impossibles():
    assert chercher('31 février') == chercher('45/13') == []


@pytest.mark.parametrize('rubriques', ['1960', '1955', '1954', '1939', '1906'])
@pytest.mark.parametrize('texte, jour', [
    ('Noël', '12-25'), ('Pâques', '03-28'), ('Toussaint', '11-01'), ('Chandeleur', '02-02'), ('fête-dieu', '05-27'),
    ('Sacré-Cœur', '06-04'), ('sacre coeur', '06-04'), ('fête des rois', '01-06'), ('jour des morts', '11-02'), ('st joseph', '03-19'),
    ('ascension', '05-06'), ('assomption', '08-15'), ('marc', '04-25'), ('cendres', '02-10'),
])
def test_noms_courants(rubriques, texte, jour):
    """Le jour attendu vient en tête, sous chaque rubrique."""
    assert chercher(texte, rubriques)[0] == f'2027-{jour}'


def test_traits():
    assert chercher('noir') == ['2027-03-26', '2027-11-02']
    assert chercher('rose') == ['2027-08-30', '2027-03-07', '2027-12-12']       # sainte Rose, puis les jours en rose
    assert chercher('vendredi 13') == ['2027-08-13']
    violets = chercher('violet mars')
    assert violets == sorted(violets) and len(violets) == 24 and '2027-03-19' not in violets
    assert sorted(chercher('1re classe')) == [j['date'] for j in donnees.annee({'year': 2027})['days'] if j['degree'] == 1]
    assert '2027-01-10' in chercher('double majeur', '1939')


def test_memoires_et_accents():
    assert chercher('telesphore') == chercher('TÉLESPHORE') == ['2027-01-05']


def test_mot_mal_ecrit():
    jours = donnees.annee({'year': 2027})['days']
    for texte, mots in (('telesfore', ('telesphore',)), ('ascencion', ('ascension',)), ('xyzzy', None), ('joseph', None)):
        corrigee = recherche.corriger(jours, lire(texte, 2027, LE_JOUR))
        assert (corrigee and corrigee.mots) == mots


def test_dans_les_textes():
    lignes = recherche.index(donnees.jour({'date': '2027-07-26'}))

    def extrait(texte: str) -> str | None:
        return recherche.dans_les_textes(lignes, lire(texte, 2027, LE_JOUR))
    assert extrait('gaudeamus omnes').startswith('Messe : Gaudeámus omnes in Dómino')
    assert extrait('psaume 109').startswith('Vêpres : ')
    assert extrait('stabat mater') is None
    strasbourg = recherche.index(donnees.jour({'date': '2027-10-15'}))
    assert recherche.dans_les_textes(strasbourg, lire('Strasbourg', 2027, LE_JOUR)) == 'Martyrologe : À Strasbourg, sainte Aurélie, Vierge.'


def test_extrait_coupe():
    texte = ' '.join(f'mot{n}' for n in range(40))
    assert recherche._extrait(texte, ('mot20',)) == '… ' + ' '.join(f'mot{n}' for n in range(16, 33)) + ' …'
    assert recherche._extrait('Dies iræ, dies illa.', ('irae',)) == 'Dies iræ, dies illa.'
