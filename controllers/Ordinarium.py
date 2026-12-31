# -*- encoding:utf-8 -*-
"""
    Office et messe du jour, rubriques de 1960.

    Lit les fiches du temporal, du sanctoral, du diocèse et de la congrégation, et laisse
    Rubriques1960 décider de l'office, des commémoraisons, des transferts et des vêpres.
    Office1960 et Messe1960 donnent ensuite ce qu'il faut dire à chaque heure et à la messe ; Abrege1960 le résume.
"""
import re
from dataclasses import replace
from datetime import date, datetime, timedelta
from functools import lru_cache

from controllers import Abrege1960, Messe1960, Office1960
from controllers import Rubriques1960 as R
from controllers.ControllerManager import ControllerManager

SAMEDI_DE_LA_VIERGE = 'sat_bmv'  # fiche du temporal, sans date propre
MESSE_SEULE = {'12-25'}          # sainte Anastasie : seulement à la 2e messe de Noël

_MEMOIRE = re.compile(r'\s*(?:Commémoration|Commémoraison|Mémoire)\s*:\s*(.*)$', re.S)


def date_du_sanctoral(jour: date) -> date | None:
    """Années bissextiles : le 24 février est intercalé, les fêtes du 24 au 28 reculent d'un jour."""
    bissextile = jour.year % 4 == 0 and (jour.year % 100 != 0 or jour.year % 400 == 0)
    if bissextile and jour.month == 2 and jour.day >= 24:
        return None if jour.day == 24 else jour - timedelta(1)
    return jour


def nature_du_temporal(ident: str) -> str:
    if ident in R.DU_SEIGNEUR:
        return R.FETE
    if ident.startswith('sun_') or ident in ('septuagesima', 'sexagesima', 'quinquagesima'):
        return R.DIMANCHE
    if ident in ('vigil_pentecost', 'wed_rogations'):
        return R.VIGILE
    if re.fullmatch(r'\w+_(easter|pentecost)', ident) and '4tps' not in ident:
        return R.OCTAVE
    return R.FERIE


def nature_du_sanctoral(ident: str, titre: str) -> str:
    if titre == 'Férie':
        return R.FERIE
    if titre.startswith('Vigile'):
        return R.VIGILE
    return R.OCTAVE if ident in ('12-29', '12-30', '12-31', '01-01') else R.FETE


def separer_memoires(laudes: str | None) -> tuple[str, list[str]]:
    """« Laudes II. Commémoration: A; B » -> « Laudes II. », ['A', 'B']"""
    m = _MEMOIRE.search(laudes or '')
    if not m:
        return laudes or '', []
    return laudes[:m.start()], [t.strip(' .\n') for t in m[1].split(';') if t.strip(' .\n')]


class Ordination:
    def __init__(self):
        cm = ControllerManager()
        self.calendar_ctrl = cm.get_calendar_ctrl()
        self.temporal_ctrl = cm.get_temporal_ctrl()
        self.sanctoral_ctrl = cm.get_sanctoral_ctrl()
        self.diocese_ctrl = cm.get_diocese_ctrl()
        self.congregation_ctrl = cm.get_congregation_ctrl()
        self._annees = lru_cache(maxsize=16)(self._annee)
        self._identifiants = lru_cache(maxsize=16)(self.calendar_ctrl.date_to_id_map)

    # --- Des fiches aux célébrations ----------------------------------------------------------

    def _celebration(self, ident: str, fiche: dict, nature: str, **options) -> R.Celebration:
        titre = fiche.get('title') or ''
        memoires = []
        for n, texte in enumerate(separer_memoires(fiche.get('lauds'))[1], 1):
            octave = "dans l'Octave de Noël" in texte
            memoires.append(R.Celebration(
                f'{ident}/{n}', texte, 2 if octave else 5, R.OCTAVE if octave else R.MEMOIRE,
                privilegiee=octave, inseparable='même conclusion' in texte))
        classe = fiche.get('degree')
        # Classe absente, nulle ou hors de 1-4 : simple mémoire
        if classe not in (1, 2, 3, 4):
            classe, nature = 5, R.MEMOIRE
        return R.Celebration(ident, titre, classe, nature, memoires=tuple(memoires), fiche=fiche, **options)

    def _celebrations(self, country: str, diocese: str, congregation: str, jour: date) -> list[R.Celebration]:
        quand = datetime(jour.year, jour.month, jour.day)
        celebrations = []

        ident = self._identifiants(jour.year).get(jour.isoformat())
        if ident is not None:
            ident = str(ident)
            fiche = self.temporal_ctrl.get_fest(quand)
            if '_advent_' in ident and jour.month == 12 and jour.day >= 17 and not ident.startswith('sun') and fiche['degree'] == 3:
                fiche = fiche | {'degree': 2}  # RG 24 a : féries du 17 au 23 décembre
            celebrations.append(self._celebration(ident, fiche, nature_du_temporal(ident), mobile=True))
        else:
            celebrations.append(self._celebration('ferie', {'title': 'Férie', 'degree': 4}, R.FERIE))

        propre = date_du_sanctoral(jour)
        if propre:
            ident = propre.strftime('%m-%d')
            universelle = None
            fiche = self.sanctoral_ctrl.get_fest(datetime(propre.year, propre.month, propre.day))
            if fiche:
                universelle = self._celebration(ident, fiche, nature_du_sanctoral(ident, fiche['title']))
                celebrations.append(universelle)

            propres = self.diocese_ctrl.fetes(country, diocese, propre)
            fiche = self.congregation_ctrl.calendar_congregation(congregation, quand)
            if fiche:
                propres.append((congregation, fiche))
            for calendrier, fiche in propres:
                ident = f'{calendrier}/{propre:%m-%d}'
                particuliere = self._celebration(ident, fiche, nature_du_sanctoral(ident, fiche['title']), particuliere=True)
                if universelle and universelle.nom == particuliere.nom:
                    particuliere = replace(particuliere, universel=universelle.ident)
                celebrations.append(particuliere)

        # RG 78 : la Vierge le samedi, quand l'office serait d'une férie de 4e classe
        if jour.weekday() == 5:
            fiche = self.temporal_ctrl.get_by_id(SAMEDI_DE_LA_VIERGE)
            celebrations.append(self._celebration(SAMEDI_DE_LA_VIERGE, fiche, R.SAMEDI))
        return celebrations

    def _annee(self, country: str, diocese: str, congregation: str, annee: int) -> R.Annee:
        self.diocese_ctrl.verifier(country, diocese)
        lire = lru_cache(maxsize=400)(lambda jour: self._celebrations(country, diocese, congregation, jour))
        return R.Annee(annee, lire)

    def journee(self, country: str, diocese: str, congregation: str, day: date) -> R.Journee:
        """Décision des rubriques pour un jour, sans mise en forme."""
        jour = date(day.year, day.month, day.day)
        return self._annees(country, diocese, congregation, jour.year).journee(jour)

    # --- Mise en forme ------------------------------------------------------------------------

    def office(self, country: str, diocese: str, congregation: str, day: datetime) -> dict:
        """
        Fiche de l'office du jour, commémoraisons et vêpres décidées.

        Aux champs de la fiche s'ajoutent :
            commemorations   [{'title', 'lauds_only', 'privileged'}]
            vespers_of       'today' ou 'tomorrow'
            vespers_commemorations [titre]
            transferred_from date ISO d'origine d'une fête transférée, ou None
        Une férie sans fiche prend la couleur du temps. Pays ou diocèse inconnu : ValueError.
        """
        jour = self.journee(country, diocese, congregation, day)
        vepres = R.vepres(jour, self.journee(country, diocese, congregation, day + timedelta(1)))
        fest = dict(jour.office.fiche)
        fest['degree'] = jour.office.classe if jour.office.classe <= 4 else fest.get('degree')

        titres = '; '.join(c.titre for c in jour.commemoraisons)
        fest['commemorations'] = [{'title': c.titre, 'lauds_only': c.laudes_seules, 'privileged': c.privilegiee}
                                  for c in jour.commemoraisons]
        fest['lauds'] = self._joindre(separer_memoires(fest.get('lauds'))[0], titres)
        messe = dict(fest.get('mass') or {})
        if jour.office.ident not in MESSE_SEULE:
            messe['commemoration'] = titres
            fest['com'] = titres
        fest['mass'] = messe

        fest['vespers_of'] = 'tomorrow' if vepres.du_lendemain else 'today'
        texte = f'Premières vêpres : {vepres.office.titre}' if vepres.du_lendemain else fest.get('vespers') or ''
        fest['vespers_commemorations'] = [c.titre for c in vepres.commemoraisons]
        fest['vespers'] = self._joindre(texte, '; '.join(fest['vespers_commemorations']))
        if jour.office.titre == 'Férie':
            fest['color'] = self._couleur_du_temps(jour.jour)
        fest['transferred_from'] = jour.transferee_du.isoformat() if jour.transferee_du else None

        # Le martyrologe suit la date, pas l'office
        propre = date_du_sanctoral(jour.jour)
        fiche = self.sanctoral_ctrl.get_fest(datetime(propre.year, propre.month, propre.day)) if propre else None
        fest['martyrology'] = (fiche or {}).get('martyrology')
        return fest

    def heures(self, country: str, diocese: str, congregation: str, day: date) -> dict:
        """Ce qu'il faut dire à chaque heure : voir Office1960.presenter."""
        return Office1960.presenter(self.journee(country, diocese, congregation, day),
                                    self.journee(country, diocese, congregation, day + timedelta(1)))

    def sans_propre(self, country: str, diocese: str, congregation: str, day: date) -> bool:
        """Fête propre d'un diocèse dont seul le commun est dans les données."""
        jour = self.journee(country, diocese, congregation, day)
        return Office1960.fichier(jour.office, jour.jour) is None

    def messes(self, country: str, diocese: str, congregation: str, day: date) -> list[dict]:
        """Les messes du jour, partie par partie : voir Messe1960.presenter."""
        return Messe1960.presenter(Messe1960.messes(self.journee(country, diocese, congregation, day)))

    def abrege(self, country: str, diocese: str, congregation: str, day: date) -> list[dict]:
        """La messe et l'office en quelques lignes : voir Abrege1960.abreger."""
        return Abrege1960.abreger(self.journee(country, diocese, congregation, day),
                                  self.journee(country, diocese, congregation, day + timedelta(1)))

    def annee(self, country: str, diocese: str, congregation: str, year: int) -> list[dict]:
        """Ordo d'une année civile : l'essentiel de chaque jour."""
        offices = self.get_office_for_period(datetime(year, 1, 1), datetime(year, 12, 31),
                                             country=country, diocese=diocese, congregation=congregation)
        return [{'date': jour.date().isoformat(), 'color': getattr(fest['color'], 'label', None),
                 **{k: fest[k] for k in ('title', 'degree', 'commemorations', 'vespers_of', 'transferred_from')}}
                for jour, fest in offices.items()]

    def _couleur_du_temps(self, jour: date):
        dates = {ident: date.fromisoformat(d) for d, ident in self._identifiants(jour.year).items()}
        return self.sanctoral_ctrl.color_dao.get_by_id(R.couleur_du_temps(
            jour, dates['septuagesima'], dates['easter_sunday'], dates['pentecost'], dates['sun_advent_1']))

    @staticmethod
    def _joindre(texte: str, memoires: str) -> str | None:
        """« Laudes II », « A; B » -> « Laudes II. Commémoration: A; B »"""
        texte = texte.strip()
        if not memoires:
            return texte or None
        if texte and not texte.endswith('.'):
            texte += '.'
        return f'{texte} Commémoration: {memoires}'.strip()

    def get_office_for_period(self, start_date: datetime, end_date: datetime, **kwargs) -> dict:
        """Offices d'une période, par date. kwargs : country, diocese, congregation."""
        if end_date < start_date:
            raise ValueError("La date de fin doit être postérieure à la date de début")
        if (end_date - start_date).days > 365:
            raise ValueError("La période ne peut pas dépasser un an")
        jours = (start_date + timedelta(n) for n in range((end_date - start_date).days + 1))
        return {jour: self.office(day=jour, **kwargs) for jour in jours}
