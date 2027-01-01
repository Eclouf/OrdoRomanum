# -*- encoding:utf-8 -*-
import os
import unicodedata
from typing import Dict, List, Optional

from models.utils.file_parsers import parse_kv_document
from .SanctoralFileDAO import SanctoralFiche, SanctoralFileDAO


def _cle(nom: str) -> str:
    """« Évry » -> « evry » : le nom d'un dossier se cherche sans casse ni accents."""
    return unicodedata.normalize('NFKD', nom).encode('ascii', 'ignore').decode().strip().lower()


class DioceseFileDAO(SanctoralFileDAO):
    """
    Calendriers propres, rangés sous models/fr/ :
        <pays>/MM-JJ.txt                     fêtes du pays
        <pays>/diocese/<diocèse>/MM-JJ.txt   fêtes du diocèse
    Le pays est un code de deux lettres. La casse des dossiers ne compte pas.
    """

    def __init__(self, model_manager) -> None:
        super().__init__(model_manager)
        self._couleurs = model_manager.get_colors_dao()
        self._dossiers: Optional[Dict[str, Dict[str, str]]] = None

    @staticmethod
    def _sous_dossiers(racine: str) -> Dict[str, str]:
        return {_cle(e.name): e.path for e in os.scandir(racine) if e.is_dir()}

    def _arbre(self) -> Dict[str, Dict[str, str]]:
        """{'it': {'': dossier du pays, 'florence': dossier du diocèse}}"""
        if self._dossiers is None:
            self._dossiers = {}
            for pays, chemin in self._sous_dossiers(self.locale_root).items():
                if len(pays) == 2:
                    dioceses = self._sous_dossiers(chemin).get('diocese')
                    self._dossiers[pays] = {'': chemin, **(self._sous_dossiers(dioceses) if dioceses else {})}
        return self._dossiers

    def liste(self) -> Dict[str, List[str]]:
        """{'fr': ['strasbourg'], 'it': ['florence']}"""
        return {pays: sorted(d for d in dossiers if d) for pays, dossiers in sorted(self._arbre().items())}

    def dossier(self, country: str, diocese: str = '') -> Optional[str]:
        return self._arbre().get(_cle(country), {}).get(_cle(diocese))

    def get_by_id(self, country: str, diocese: str, month: int, day: int) -> Optional[SanctoralFiche]:
        dossier = self.dossier(country, diocese)
        chemin = os.path.join(dossier, f'{month:02d}-{day:02d}.txt') if dossier else ''
        return self._parse_file(chemin) if os.path.isfile(chemin) else None

    def _parse_file(self, path: str) -> SanctoralFiche:
        fiche = super()._parse_file(path)
        if fiche.color is None:  # « blanc » aussi bien que « 0 »
            nom = _cle(str(parse_kv_document(self._read_text(path)).get('color') or ''))
            fiche.color = next((c.id for c in self._couleurs.get_all() if _cle(c.label) == nom), None)
        return fiche
