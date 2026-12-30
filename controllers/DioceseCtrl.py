# -*- encoding:utf-8 -*-
from datetime import datetime
from pathlib import Path

from .SanctoralCtrl import SanctoralCtrl


"""
    Diocesan calendar controller.
    Contains logic regarding actions performed by the user about the diocesan calendar
"""


class DioceseCtrl(SanctoralCtrl):
    """Mêmes fiches et même mise en forme que le sanctoral, prises dans le calendrier d'un pays et d'un diocèse."""

    def __init__(self, model):
        super().__init__(model)
        self.dao = model.get_diocese_dao()

    def liste(self) -> dict:
        """{'fr': ['strasbourg'], ...}"""
        return self.dao.liste()

    def a_des_fetes(self, country: str) -> bool:
        """Vrai si le pays a ses propres fêtes, en plus de celles de ses diocèses."""
        return any(Path(self.dao.dossier(country)).glob('*.txt'))

    def verifier(self, country: str, diocese: str) -> None:
        """Refuse un pays ou un diocèse inconnu, plutôt que de rendre en silence le calendrier universel."""
        if diocese and not country:
            raise ValueError('Un diocèse se demande avec son pays.')
        if country and not self.dao.dossier(country, diocese):
            connus = '; '.join(f"{pays} : {', '.join(noms) or 'aucun diocèse'}" for pays, noms in self.liste().items())
            raise ValueError(f"Calendrier inconnu : {' / '.join(filter(None, (country, diocese)))}. Disponibles : {connus}")

    def fetes(self, country: str, diocese: str, day: datetime) -> list:
        """
        Fêtes propres inscrites à une date, celle du pays avant celle du diocèse (Rubriques générales de 1960, n. 52
        et 91) : [(identifiant du calendrier, fête)]
        """
        fetes = []
        for calendrier in [''] + ([diocese] if diocese else []):
            fiche = self.dao.get_by_id(country, calendrier, day.month, day.day)
            if fiche:
                fetes.append((f'{country}/{calendrier}'.strip('/').lower(), self._format_fest(fiche)))
        return fetes
