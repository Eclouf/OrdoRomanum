# -*- encoding:utf-8 -*-
"""
    Ce que les interfaces affichent : la fenêtre (views/GUI) et les pages web (views/web) lisent les mêmes données.
"""
import threading
from datetime import date, datetime
from functools import lru_cache

ANNEES = range(1900, 2101)
PAYS = {'fr': 'France', 'it': 'Italie'}

_verrou = threading.Lock()


class Refus(Exception):
    """Demande impossible à satisfaire : (code HTTP, message pour l'utilisateur)"""


def ordination(rubriques: str = ''):
    with _verrou:
        from controllers import Rubriques  # long à charger : la fenêtre s'ouvre avant
        return Rubriques.ordination(rubriques)


def rubriques(_: dict) -> list[dict]:
    from controllers.Rubriques import RUBRIQUES
    return [{'id': ident, 'name': nom} for ident, nom in RUBRIQUES.items()]


def calendriers(_: dict) -> list[dict]:
    """Calendriers au choix. Un pays sans fête propre n'apparaît que par ses diocèses."""
    ctrl = ordination().diocese_ctrl
    choix = [{'country': '', 'diocese': '', 'name': 'Calendrier universel'}]
    for pays, dioceses in ctrl.liste().items():
        nom = PAYS.get(pays, pays.upper())
        if ctrl.a_des_fetes(pays):
            choix.append({'country': pays, 'diocese': '', 'name': nom})
        choix += [{'country': pays, 'diocese': d, 'name': f'{nom} – {d.title()}'} for d in dioceses]
    return choix


@lru_cache(maxsize=32)
def _annee(rubriques: str, pays: str, diocese: str, annee: int) -> list[dict]:
    return ordination(rubriques).annee(pays, diocese, '', annee)


def annee(demande: dict) -> dict:
    try:
        numero = int(demande.get('year', ''))
    except ValueError:
        numero = 0
    if numero not in ANNEES:
        raise Refus(400, f"L'année doit être comprise entre {ANNEES[0]} et {ANNEES[-1]}.")
    return {'year': numero, 'days': _annee(demande.get('rubrics', ''), demande.get('country', ''), demande.get('diocese', ''),
                                              numero)}


def jour(demande: dict) -> dict:
    """Tout ce que l'on sait d'un jour, prêt à afficher : les champs vides sont omis."""
    from controllers.Ordinarium import separer_memoires
    pays, diocese = demande.get('country', ''), demande.get('diocese', '')
    try:
        quand = date.fromisoformat(demande.get('date', ''))
    except ValueError:
        raise Refus(400, 'Date illisible.') from None
    if quand.year not in ANNEES:
        raise Refus(400, f"L'année doit être comprise entre {ANNEES[0]} et {ANNEES[-1]}.")
    ordo = ordination(demande.get('rubrics', ''))
    fete = ordo.office(pays, diocese, '', datetime(quand.year, quand.month, quand.day))
    messe = fete['mass']

    def lignes(*paires) -> list[dict]:
        return [{'label': nom, 'text': texte} for nom, valeur in paires if (texte := str(valeur or '').strip(' .:\n'))]

    return {
        'date': quand.isoformat(),
        **{k: fete[k] for k in ('title', 'degree', 'commemorations', 'transferred_from')},
        'rank': fete.get('rank') if fete['degree'] is None else None,       # en 1960, la classe suffit ; `rank` n'est qu'un champ de fiche
        'color': getattr(fete['color'], 'label', None),
        'category': getattr(fete.get('category'), 'label', None),
        'summary': ordo.abrege(pays, diocese, '', quand),
        'office': ordo.heures(pays, diocese, '', quand),
        'masses': ordo.messes(pays, diocese, '', quand),
        # Saisi dans les fiches ; le reste de la messe se calcule, sauf pour une fête dont le propre manque
        'mass_notes': lignes(('À noter', messe.get('notes')), *([
            ('Messe', messe.get('title')), ('Gloria', messe.get('gloria')), ('Credo', messe.get('credo')),
            ('Préface', messe.get('preface'))] if ordo.sans_propre(pays, diocese, '', quand) else [])),
        'vespers': {'of': fete['vespers_of'], 'text': separer_memoires(fete['vespers'])[0].strip(' .'),
                    'commemorations': fete['vespers_commemorations']},
        'notes': str(fete.get('note') or '').strip(' .\n'),
        'martyrology': [ligne.strip() for texte in fete['martyrology'] or [] for ligne in texte.splitlines()
                        if ligne.strip()],
    }
