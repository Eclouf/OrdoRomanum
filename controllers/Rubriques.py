# -*- encoding:utf-8 -*-
"""
    Choix des rubriques. Chaque jeu de règles répond aux mêmes méthodes : office, annee, heures, messes, abrege.
"""
from functools import lru_cache

RUBRIQUES = {'1960': 'de 1960', '1955': 'de 1955', '1954': 'de 1954', '1939': 'de 1939', '1906': 'de 1906'}
PAR_DEFAUT = '1960'


@lru_cache(maxsize=None)
def _creer(rubriques: str):
    if rubriques == '1955':
        from controllers.Ordo1955 import Ordo1955
        return Ordo1955()
    if rubriques == '1954':
        from controllers.Ordo1954 import Ordo1954
        return Ordo1954()
    if rubriques == '1939':
        from controllers.Ordo1939 import Ordo1939
        return Ordo1939()
    if rubriques == '1906':
        from controllers.Ordo1906 import Ordo1906
        return Ordo1906()
    from controllers.Ordinarium import Ordination
    return Ordination()


def ordination(rubriques: str = ''):
    """Moteur des rubriques demandées ; ValueError si elles n'existent pas."""
    rubriques = rubriques or PAR_DEFAUT
    if rubriques not in RUBRIQUES:
        raise ValueError(f"Rubriques inconnues : {rubriques}. Disponibles : {', '.join(RUBRIQUES)}")
    return _creer(rubriques)
