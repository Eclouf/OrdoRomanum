# -*- encoding:utf-8 -*-
"""
    Messe du jour (1954), comparée aux messes de Divinum Officium, version « Divino Afflatu - 1954 ».

    `raison` range chaque écart sous le texte qui tranche ; un écart sans raison fait échouer le test.
    MR : missel de 1957 ; AVM : ses Additiones et Variationes ; PR : la rubrique qu'il met en tête de chaque préface.
    Voir controllers/Messe1954.py et tests/README.md.
"""
import re
from datetime import date, timedelta
from functools import lru_cache

import pytest

from controllers import Messe1954, Office1954
from controllers import Rubriques1954 as R
from controllers.Messe1960 import presenter
from controllers.Office1960 import Partie, litanies_majeures, semaine
from references import ANNEES_1954, messe_1954
from test_messe import GRADUEL, JEUDI_SAINT, PARTIES, PEUPLE, meme_partie, partie
from test_messe_1955 import SAINT_JEAN
from test_rubriques_1954 import ECARTS as CALENDRIER

AUTRE_OFFICE = {'noblesse', 'Christ Roi et Toussaint'}      # les autres causes ne changent que les mémoires
CEREMONIES = ('Messe des Présanctifiés', 'Messe du Samedi saint')
LACUNES = {('2024-01-31', 'graduel'): GRADUEL, ('2038-04-14', 'graduel'): GRADUEL,
           ('2024-02-20', 'peuple'): PEUPLE, ('2038-03-16', 'peuple'): PEUPLE,
           **{(jour, p): JEUDI_SAINT for jour in ('2024-03-28', '2026-04-02', '2038-04-22') for p in ('communion', 'postcommunion')},
           ('2038-06-02', None): 'Divinum Officium dit la messe du simple à la place de celle de la vigile (OCC)',
           ('2038-09-11', None): 'Divinum Officium garde l’octave simple de la Nativité (MR III, 1 : rien avant le jour octave)'}
# Oraisons qui s'ajoutent selon le temps ; Divinum Officium n'en écrit que la dernière, et pas chaque jour
DU_TEMPS = ('Pro papa', 'Pro vivis')
PROPAGATION, PAPE = 'Pro fidei propagatione', 'Pro Papa'


class Jour:
    def __init__(self, ordo, jour: date) -> None:
        self.jour, self.fixe, self.journee = jour, f'{jour:%m-%d}', ordo.journee('', '', '', jour)
        self.office, self.messes = self.journee.office, ordo._messes('', '', '', jour)
        self.memoires = [m.celebration for m in self.journee.commemoraisons]
        self.octaves = {o.octave for o in ordo._octaves(jour)}
        self.repris = ordo._dimanche_repris(jour)

    def raison(self, colonne: str, reference: str) -> str | None:
        c, jour = self.office, self.jour.isoformat()
        for cause, jours in CALENDRIER.items():
            if jour in jours.split() and (cause in AUTRE_OFFICE or colonne == 'memoires'):
                return f'calendrier : {cause}'
        if lacune := LACUNES.get((jour, colonne)) or LACUNES.get((jour, None)):
            return lacune
        if (self.fixe, colonne) == SAINT_JEAN:
            return 'MR, 6 mai : secrète propre'
        if colonne in ('oraison', 'secrete', 'postcommunion') and c.octave == Messe1954.FETE_DIEU:
            return 'MR : pendant l’octave, la messe de la Fête-Dieu, et non les oraisons du dimanche'
        if colonne == 'sequence' and c.nature == R.DIMANCHE and 'Lauda' in reference:
            return 'AVM VII, 2 : la séquence est des messes de l’octave, non de celle du dimanche'
        if self.repris and self.repris.ident.startswith('Epi1-0') and colonne != 'memoires':
            return 'AVM I, 6 : ce jour a les deux messes ; Divinum Officium ne donne que celle du dimanche'
        if colonne == 'gloria' and c.octave and reference == 'non':
            return 'MR VIII, 3 : Gloria, comme le Te Deum, dans les octaves'
        if colonne == 'credo' and reference == 'oui':
            if c.ident == R.APRES_L_ASCENSION:
                return 'MR : « sed omittitur Credo »'
            if c.nature == R.FERIE:
                return 'AVM VII, 3 : pas à une messe simple, même si une mémoire le demande'
            if '06-24' in self.octaves:
                return 'MR XI : saint Jean-Baptiste, « in die Octava » seulement'
            if c.ident in ('07-26', '08-10', '09-03'):
                return 'MR XI : ni sainte Anne, ni saint Laurent, ni saint Pie X ne sont nommés'
        if colonne == 'preface':
            return self._preface(reference)
        return self._memoires(reference) if colonne == 'memoires' else None

    def _preface(self, reference: str) -> str | None:
        c, attendue = self.office, partie(self.messes[0], 'preface').lignes[0].note
        if c.ident == '06-24':
            return 'PR : pas de préface de saint Jean-Baptiste ; celle d’une mémoire, ou la commune'
        if attendue == 'des Apôtres' and any(re.search('[Pp]ape|pontifes|Pierre', x.titre) for x in (c, *self.memoires)):
            return 'PR, Apôtres : aux messes et aux mémoires des saints Papes'
        if attendue == 'de la Sainte Trinité' and self.jour.month == 12 and 'Maria' in reference:
            return 'PR, Trinité : dimanches de l’Avent ; « numquam de beata Maria Virgine »'
        if attendue == 'de la Sainte Vierge' and '08-15' in self.octaves:
            return 'PR, Vierge : pendant l’octave de l’Assomption, même sans mémoire'
        if attendue == 'de saint Joseph' and c.jour_octave:
            return 'PR, saint Joseph : au jour octave'
        return 'La page de Divinum Officium omet la préface' if not reference and c.ident == R.VEILLE_DE_LA_PENTECOTE else None

    def _memoires(self, reference: str) -> str | None:
        attendues = [m for m in reference.split(' / ') if m]
        if any(m.startswith(PAPE) for m in attendues):
            return 'MR, messes diverses : ni l’élection ni le couronnement du Pape n’ajoutent d’oraison à la messe du jour'
        if any(m.startswith(PROPAGATION) for m in attendues):
            return 'Pour la propagation de la foi : ni le missel ni ses rubriques ne la nomment'
        if self.jour == litanies_majeures(self.jour.year, avant_1960=True) or semaine(self.jour) == 'Pasc5' and self.jour.weekday() in (0, 1, 2):
            return 'AVM V, 1 : mémoire des Rogations'
        if self.repris:
            return 'AVM I, 6 et V, 1 : mémoire du dimanche empêché, dont la messe se reprend'
        if self.fixe == '08-01':
            return 'MR, 1er août : mémoire de saint Paul'
        if self.fixe == '02-23' and 'Vigilia' in reference:
            return 'MR, 23 février : vigile du commun des Apôtres'
        if any(not all(m.split('|')) for m in attendues):
            return 'La page de Divinum Officium laisse vides la secrète et la postcommunion'
        if self.jour.isoformat() == '2038-05-02':
            return 'AVM V, 1 : toutes les mémoires de laudes ; Divinum Officium fait celle-ci à laudes, non à la messe'
        dites = partie(self.messes[0], 'memoires')
        propres = dites.lignes if dites else ()
        if len(attendues) == len(propres) and all(_dans(l, attendues) for l in propres):
            return 'AV VII, 5 : le dimanche et l’octave, avant les simples'
        return None


def _dans(ligne, attendues: list) -> bool:
    return any(meme_partie(Messe1954.Messe('', '', (Partie('memoires', (ligne,)),)), 'memoires', a) for a in attendues)


@lru_cache(maxsize=None)
def _jour(ordo, jour: date) -> Jour:
    return Jour(ordo, jour)


def comparer(ordo, lignes: list[dict]) -> dict:
    """(date, colonne) -> ce que dit Divinum Officium et ce que dit le moteur, là où l'écart n'a pas de raison."""
    sans_raison = {}
    for ligne in lignes:
        j = _jour(ordo, date.fromisoformat(ligne['date']))
        m = j.messes[int(ligne['messe']) - 1]
        if m.nom in CEREMONIES:
            continue
        ligne['memoires'] = ' / '.join(l for l in ligne['memoires'].split(' / ') if not l.startswith(DU_TEMPS))
        for colonne in list(ligne)[2:]:
            if not meme_partie(m, colonne, ligne[colonne]) and not j.raison(colonne, ligne[colonne]):
                sans_raison[ligne['date'], colonne] = ligne[colonne], partie(m, PARTIES.get(colonne, colonne))
    return sans_raison


@pytest.mark.parametrize('annee', ANNEES_1954)
def test_chaque_partie(ordo_1954, annee):
    assert comparer(ordo_1954, messe_1954(annee)) == {}


@pytest.mark.parametrize('annee', ANNEES_1954)
def test_oraisons_du_temps(ordo_1954, annee):
    """AVM VI, 1 : les mêmes que les fichiers de Divinum Officium, là où ils en nomment (« Suffragium »)."""
    ecarts, vus = [], 0
    for n in range(365):
        jour = date(annee, 1, 1) + timedelta(n)
        c = _jour(ordo_1954, jour).office
        missel = Messe1954.Missel(Messe1954.Contexte(tuple(ordo_1954._octaves(jour))))
        memoires = tuple(_jour(ordo_1954, jour).memoires)
        dites = missel.oraisons_du_temps(Office1954.Office(c, jour), memoires, 0)
        inscrites = re.search(r'Suffragium=(\w+)', Messe1954.Formulaire(missel.nom(c, jour), jour).regles)
        if not dites or not inscrites:
            continue
        vus += 1
        apres_la_purification = inscrites[1] == 'Maria2' and jour > date(annee, 2, 2)           # même fichier en janvier et en février
        vigile = dites[0] == 'Maria3' and any(x.nature == R.VIGILE for x in memoires)           # AVM VI, 1, 4 et 5
        if dites[0] != inscrites[1] and not apres_la_purification and not vigile:
            ecarts.append((jour, inscrites[1], dites))
    assert vus > 40 and ecarts == []


# --- Cas choisis ------------------------------------------------------------------------------

def messes(ordo, jour: str) -> list:
    return _jour(ordo, date.fromisoformat(jour)).messes


def lire(ordo, jour: str, n: int = 0) -> dict:
    """code -> texte ou note de la première ligne"""
    return {p.code: p.texte or p.lignes[0].note for p in messes(ordo, jour)[n].parties}


def titres(ordo, jour: str, code: str, n: int = 0) -> list[str]:
    p = partie(messes(ordo, jour)[n], code)
    return [l.note for l in p.lignes] if p else []


@pytest.mark.parametrize('jour, dit', [
    ('2026-01-14', True), ('2026-07-22', True), ('2026-10-02', True),       # Docteur, sainte Marie-Madeleine, anges
    ('2026-08-18', True), ('2026-07-01', True), ('2026-08-17', True),       # octaves : Assomption, saint Jean (8e jour), et une fête dedans
    ('2026-06-24', False), ('2026-08-10', False), ('2026-05-22', False),    # AVM VII, 3 : « sed omittitur Credo »
    ('2026-01-05', True), ('2026-01-16', False),
])
def test_credo(ordo_1954, jour, dit):
    assert (lire(ordo_1954, jour)['credo'] != 'Ne se dit pas') == dit


@pytest.mark.parametrize('jour, attendue', [
    ('2026-01-03', 'des Apôtres'), ('2026-01-05', 'de Noël'), ('2026-12-28', 'de Noël'),            # MR, à ces jours
    ('2026-06-07', 'de Noël'), ('2026-06-14', 'du Sacré-Cœur'), ('2026-06-21', 'de la Sainte Trinité'),
    ('2026-04-26', 'de Pâques'), ('2026-12-13', 'de la Sainte Trinité'), ('2026-01-31', 'de la Sainte Trinité'),
    ('2026-08-19', 'de la Sainte Vierge'), ('2026-03-04', 'du Carême'), ('2026-03-12', 'des Apôtres'),
    ('2026-08-06', 'de Noël'), ('2026-11-09', 'commune'), ('2026-11-02', 'des défunts'),
])
def test_preface(ordo_1954, jour, attendue):
    assert lire(ordo_1954, jour)['preface'] == attendue


@pytest.mark.parametrize('jour, attendu', [
    ('2026-01-11', 'Communicántes de l’Épiphanie'), ('2026-05-18', 'Communicántes de l’Ascension'), ('2026-05-22', None),
    ('2026-04-02', 'Communicántes, Hanc ígitur et Qui prídie du Jeudi saint'),
])
def test_canon(ordo_1954, jour, attendu):
    assert lire(ordo_1954, jour).get('canon') == attendu


@pytest.mark.parametrize('jour, attendues', [
    ('2026-02-19', ['Pour demander les suffrages des saints', 'Pour les vivants et les morts']),
    ('2026-07-09', ['Pour demander les suffrages des saints', 'Pour les défunts', 'Troisième oraison, au choix']),    # premier jour libre du mois
    ('2026-01-16', ['De la Sainte Vierge', 'Contre les persécuteurs de l’Église']),
    ('2026-03-23', ['Contre les persécuteurs de l’Église']),
    ('2026-08-14', ['Du Saint-Esprit']),                                    # MR, 14 août : « 3a de Spiritu Sancto »
    ('2026-08-15', []), ('2026-03-29', []), ('2026-05-23', []), ('2026-06-07', []),
])
def test_oraisons_choisies(ordo_1954, jour, attendues):
    assert titres(ordo_1954, jour, 'oraisons') == attendues


@pytest.mark.parametrize('jour, evangile', [
    ('2026-03-04', 'Matt 20:17-28'),                                        # la férie du carême
    ('2026-02-23', 'Matt 25:31-46'),                                        # la férie avant la vigile
    ('2026-10-18', 'Matt 18:23-35'), ('2026-06-14', None),                  # dimanche empêché ; dimanche lui-même
    ('2023-12-24', None), ('2026-03-29', 'Matt 21:1-9'),                    # AVM IX, 2 ; MR XIII, 2
])
def test_dernier_evangile(ordo_1954, jour, evangile):
    trouves = [n for n in titres(ordo_1954, jour, 'notes') if n.startswith('Dernier évangile')]
    assert evangile in trouves[0] if evangile else not trouves


@pytest.mark.parametrize('jour, noms', [
    ('2026-05-12', ['Messe', 'Messe des Rogations']),
    ('2026-03-12', ['Messe', 'Au choix : Jeudi de la 3e semaine de Carême']),                       # AVM I, 1
    ('2026-08-18', ['Messe', 'Au choix : 12e dimanche après la Pentecôte']),                        # AVM I, 6
    ('2026-08-15', ['Messe']), ('2026-12-25', ['À minuit', 'À l’aurore', 'Du jour']),
    ('2026-11-02', ['Première messe', 'Deuxième messe', 'Troisième messe']),
    ('2026-04-02', ['Messe']), ('2026-04-03', ['Messe des Présanctifiés']), ('2026-04-04', ['Messe du Samedi saint']),
])
def test_plusieurs_messes(ordo_1954, jour, noms):
    assert [m.nom for m in messes(ordo_1954, jour)] == noms


def test_dimanche_repris(ordo_1954):
    """AVM VII, 1 et 3 : ni Gloria ni Credo ; dans l'octave de l'Épiphanie, l'un et l'autre."""
    repris, epiphanie = lire(ordo_1954, '2026-08-18', 1), lire(ordo_1954, '2024-01-08', 1)
    assert repris['gloria'] == repris['credo'] == 'Ne se dit pas'
    assert epiphanie['gloria'] == 'Glória in excélsis' and epiphanie['credo'] == 'Credo in unum Deum'


def test_vigile_de_l_immaculee_conception(ordo_1954):
    """MR, 7 décembre : « in Missali tantum »."""
    m = partie(messes(ordo_1954, '2026-12-07')[0], 'memoires')
    assert [l.note for l in m.lignes][-1] == 'Vigile de l’Immaculée Conception' and all(l.texte for l in m.lignes)


def test_semaine_sainte_et_pentecote(ordo_1954):
    assert len(partie(messes(ordo_1954, '2026-04-04')[0], 'lecons').lignes) == 12
    assert 'vepres' in lire(ordo_1954, '2026-04-04') and 'rameaux' in lire(ordo_1954, '2026-03-29')
    propheties = partie(messes(ordo_1954, '2026-05-23')[0], 'propheties').lignes
    assert [l.psaume.split(':')[0].split(';')[0] for l in propheties if l.psaume] == ['Gen 22', 'Exod 14', 'Deut 31', 'Isa 4', 'Baruch 3', 'Ezech 37']


def test_rien_ne_manque(ordo_1954):
    """Chaque messe de 2025 est entière, sans texte vide, marque technique, nom à remplacer ni renvoi au code de 1960."""
    for n in range(365):
        jour = (date(2025, 1, 1) + timedelta(n)).isoformat()
        for m in presenter(messes(ordo_1954, jour)):
            if m['name'] not in CEREMONIES:
                assert {'Introït', 'Collecte', 'Évangile', 'Offertoire', 'Secrète', 'Préface', 'Communion', 'Postcommunion'} \
                       <= {p['name'] for p in m['parts']}, (jour, m['name'])
            for ligne in (l for p in m['parts'] for l in p['lines']):
                assert any(ligne.values()), (jour, m['name'])
                assert not re.search(r'None|[{$@_]|\bN\.|\(RG', str(list(ligne.values()))), (jour, ligne)
