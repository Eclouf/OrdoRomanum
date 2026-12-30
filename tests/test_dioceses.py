# -*- encoding:utf-8 -*-
"""Calendriers propres : lecture des fiches et place dans l'ordo de 1960."""
from datetime import datetime

import pytest

from references import RACINE

FLORENCE, STRASBOURG, ITALIE = ('it', 'florence'), ('fr', 'strasbourg'), ('it', '')


def office(ordination, lieu, jour):
    return ordination.office(*lieu, '', datetime.fromisoformat(jour))


@pytest.mark.parametrize('lieu, jour, titre, classe, couleur, commemoraisons, transferee_du', [
    (STRASBOURG, '2025-12-13', 'Sainte Odile', 1, 'Blanc', ["Samedi de la deuxième semaine de l'Avent"], None),
    # Le 3e dimanche de l'Avent l'emporte : la patronne passe au lundi
    (STRASBOURG, '2026-12-14', 'Sainte Odile', 1, 'Blanc', ["Lundi de la troisième semaine de l'Avent"], '2026-12-13'),
    # À classe égale, la fête propre passe avant l'universelle
    (STRASBOURG, '2025-05-16', 'Saint Adelphe', 3, 'Blanc', ['Saint Ubald, Évêque et Confesseur'], None),
    (STRASBOURG, '2025-02-15', 'Saints Prict', 3, 'Rouge', ['Saints Faustin et Jovite, Martyrs'], None),
    # Une simple mémoire, et une fête de 3e classe un jour de férie de Carême
    (STRASBOURG, '2025-12-23', "Mardi de la quatrième semaine de l'Avent", 2, 'Violet',
     ['Saint Dagobert, Roi et Martyr'], None),
    (STRASBOURG, '2026-03-05', 'Jeudi de la 2e semaine de Carême', 3, 'Violet',
     ['Saint Fridolin de Säckingen, Abbé'], None),
    # Le même saint dans les deux calendriers n'est pas commémoré avec lui-même
    (STRASBOURG, '2026-04-27', 'Saint Pierre Canisius', 3, 'Blanc', [], None),
    # Le diocèse reçoit aussi les fêtes de son pays
    (FLORENCE, '2025-04-30', 'Sainte Catherine de Sienne', 1, 'Blanc', [], None),
    (ITALIE, '2025-04-30', 'Sainte Catherine de Sienne', 1, 'Blanc', [], None),
    (ITALIE, '2025-05-10', 'Saint Antonin, Évêque', 3, 'Blanc', ['Saints Gordien et Épimaque, Martyrs'], None),
    # Mardi saint 2024 : la Dédicace attend la fin de l'octave de Pâques, après l'Annonciation
    (FLORENCE, '2024-04-08', 'Annonciation', 1, 'Blanc', [], '2024-03-25'),
    (FLORENCE, '2024-04-09', 'Dédicace', 1, 'Blanc', [], '2024-03-26'),
])
def test_fetes_propres(ordination, lieu, jour, titre, classe, couleur, commemoraisons, transferee_du):
    fete = office(ordination, lieu, jour)
    assert fete['title'].startswith(titre)
    assert (fete['degree'], fete['color'].label) == (classe, couleur)
    assert [c['title'] for c in fete['commemorations']] == commemoraisons
    assert fete['transferred_from'] == transferee_du


def test_universel_inchange(ordination):
    """Le calendrier universel ne voit pas les fêtes propres."""
    assert office(ordination, ('fr', ''), '2025-12-13')['title'].startswith('Sainte Lucie')
    assert office(ordination, ('', ''), '2025-04-30')['degree'] == 3


@pytest.mark.parametrize('lieu', [('FR', 'Strasbourg'), ('fr', ' STRASBOURG ')])
def test_casse_sans_importance(ordination, lieu):
    assert office(ordination, lieu, '2025-12-13')['title'].startswith('Sainte Odile')


@pytest.mark.parametrize('lieu', [('fr', 'florence'), ('xx', ''), ('', 'strasbourg'), ('..', 'x')])
def test_calendrier_inconnu(ordination, lieu):
    with pytest.raises(ValueError):
        office(ordination, lieu, '2025-01-01')


def test_toutes_les_fiches_sont_lues(ordination):
    """Chaque fiche propre est trouvée à sa date, avec un titre, une classe et une couleur."""
    fiches = [p for pays in ('fr', 'it') for p in (RACINE / 'models' / 'fr' / pays).rglob('*.txt')]
    lues = 0
    for pays, dioceses in ordination.diocese_ctrl.liste().items():
        dossiers = {''} | set(dioceses)
        for diocese in dossiers:
            for mois, jour in {tuple(map(int, p.stem.split('-'))) for p in fiches}:
                fiche = ordination.diocese_ctrl.dao.get_by_id(pays, diocese, mois, jour)
                if fiche:
                    lues += 1
                    assert fiche.title and fiche.degree and fiche.color is not None
    assert lues == len(fiches) >= 23
