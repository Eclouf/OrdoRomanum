# -*- encoding:utf-8 -*-
"""
    Mise en forme d'un jour de l'ordo (voir views/donnees.py) pour la fenêtre et l'impression. Rien ici ne dépend de Qt.

    Le texte enrichi de Qt n'est qu'un petit sous-ensemble de HTML : des tableaux, des paragraphes, des classes simples.
"""
from datetime import date
from html import escape as echapper

MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')
MOIS_COURTS = ('janv.', 'févr.', 'mars', 'avril', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.')
JOURS = ('lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche')
CLASSES = {1: 'I', 2: 'II', 3: 'III', 4: 'IV'}
MARTYROLOGE, MESSE = 'Martyrologe', 'Messe'
MESSE_ET_OFFICE, OFFICE = 'Messe et office', 'Office'

SERIF = "'Iowan Old Style', 'Palatino Linotype', Palatino, 'Book Antiqua', Georgia, serif"
CLAIR = {'fond': '#f3f3f5', 'surface': '#ffffff', 'encre': '#1e1b1c', 'doux': '#645d60', 'trait': '#dedbdd', 'rubrique': '#a91a2c',
         'sur_rubrique': '#ffffff', 'choisi': '#fbebed', 'survol': '#eceaec'}
SOMBRE = {'fond': '#171517', 'surface': '#211e20', 'encre': '#efebec', 'doux': '#aba3a6', 'trait': '#3a3538', 'rubrique': '#ff8c97',
          'sur_rubrique': '#1e1b1c', 'choisi': '#40262b', 'survol': '#302b2e'}
# Couleurs liturgiques : toujours doublées de leur nom
TONS = {'Blanc': '#ffffff', 'Rouge': '#c4192d', 'Vert': '#22804a', 'Violet': '#6a3fa0', 'Noir': '#111111', 'Rose': '#ec94ae'}


def escape(texte: str) -> str:
    """En HTML, sans couper une ligne après « ni avant »."""
    return echapper(texte).replace('« ', '«\u00a0').replace(' »', '\u00a0»')


def date_longue(jour: date) -> str:
    return f"{JOURS[jour.weekday()]} {'1er' if jour.day == 1 else jour.day} {MOIS[jour.month - 1]} {jour.year}"


def periode(debut: date, fin: date) -> str:
    """« 3 – 9 janvier 2027 », « 27 déc. 2026 – 2 janv. 2027 »"""
    noms = MOIS if debut.month == fin.month else MOIS_COURTS

    def jour(d: date, mois: bool, annee: bool) -> str:
        return ('1er' if d.day == 1 else str(d.day)) + (f' {noms[d.month - 1]}' if mois else '') + (f' {d.year}' if annee else '')
    return f'{jour(debut, debut.month != fin.month, debut.year != fin.year)} – {jour(fin, True, True)}'


def feuille(couleurs: dict, taille: float) -> str:
    """Feuille de style ; `taille` : corps du texte courant, en points."""
    def pt(rapport: float) -> str:
        return f'{taille * rapport:.1f}pt'
    return f"""
        body {{ color: {couleurs['encre']}; font-size: {pt(1)}; }}
        h1 {{ font-family: {SERIF}; font-size: {pt(1.8)}; font-weight: 600; margin: 0 0 4px 0; }}
        h3 {{ font-family: {SERIF}; font-size: {pt(1.2)}; font-weight: 600; color: {couleurs['rubrique']}; margin: 16px 0 6px 0; }}
        p {{ margin: 0 0 6px 0; }}
        td {{ padding: 4px 0; }}
        .nom {{ padding-right: 16px; }}
        .doux {{ color: {couleurs['doux']}; font-size: {pt(.88)}; }}
        .latin {{ font-family: {SERIF}; font-size: {pt(1.08)}; }}
        .nocturne, .reserve {{ color: {couleurs['rubrique']}; }}
    """


def _tableau(lignes: list[tuple[str, str]], largeur: str) -> str:
    """Deux colonnes, déjà en HTML."""
    return '<table width="100%" cellspacing="0" cellpadding="0">' + ''.join(
        f'<tr><td class="nom" width="{largeur}">{nom}</td><td>{texte}</td></tr>' for nom, texte in lignes) + '</table>' if lignes else ''


def _definitions(lignes: list[dict]) -> str:
    return _tableau([(f"<b>{escape(l['label'])}</b>", escape(l['text']).replace('\n', '<br>')) for l in lignes], '28%')


def _doux(texte: str) -> str:
    return f'<span class="doux">{escape(texte)}</span>'


def _ligne(l: dict) -> str:
    """Une ligne d'office : psaume et antienne, leçon et répons, ou simple incipit."""
    morceaux = [_doux(l['psalm']) if l.get('psalm') else '', f'<span class="latin">{escape(l["text"])}</span>' if l.get('text') else '',
                _doux(l['note']) if l.get('note') else '', _doux(l['source']) if l.get('source') else '']
    texte = '&nbsp; '.join(m for m in morceaux if m)
    if l.get('heading'):
        texte = f'<span class="nocturne">{escape(l["heading"])}</span><br>{texte}'
    if l.get('response'):
        texte += f'<br>&nbsp;&nbsp;&nbsp;<span class="latin">℟. {escape(l["response"])}</span>'
    return texte


def _heure(h: dict) -> str:
    """Une messe ou une heure, partie par partie."""
    forme = f' &nbsp;{_doux(h["form"])}' if h.get('form') else ''
    return f'<h3>{escape(h["name"])}{forme}</h3>' + _tableau([
        (escape(p['name']) + (f'<br>{_doux(p["source"])}' if p.get('source') else ''), '<br>'.join(map(_ligne, p['lines'])))
        for p in h['parts']], '28%')


def detaillable(jour: dict) -> bool:
    """Les rubriques de 1906 ne donnent pas encore les heures ni la messe."""
    return bool(jour['office']['hours'])


def onglets(jour: dict, simple: bool) -> dict[str, str]:
    """Nom de l'onglet -> son contenu."""
    reserves = ''.join(f'<p class="reserve">{escape(t)}</p>' for t in jour['office']['notices'])
    notes = f'<h3>Notes</h3><p>{escape(jour["notes"])}</p>'.replace('\n', '<br>') if jour['notes'] else ''
    if simple or not detaillable(jour):
        pages = {MESSE_ET_OFFICE if detaillable(jour) else OFFICE: reserves + _definitions(jour['summary'] + jour['mass_notes']) + notes}
    else:
        pages = {MESSE: reserves + ''.join(map(_heure, jour['masses'])) + _definitions(jour['mass_notes']) + notes}
        pages |= {h['name']: reserves + _heure(h) for h in jour['office']['hours']}
    pages[MARTYROLOGE] = ''.join(f'<p class="latin">{escape(t)}</p>' for t in jour['martyrology']) or '<p>Pas de martyrologe pour ce jour.</p>'
    return pages


def traits(jour: dict) -> list[str]:
    """Couleur, rang, classe : ce qui s'écrit sous le titre."""
    classe = jour['degree']
    origine = jour['transferred_from']
    return [t for t in (jour['color'] or 'Couleur inconnue', jour['rank'],
                        classe and f"{classe}{'re' if classe == 1 else 'e'} classe", jour['category'],
                        origine and f'fête transférée du {date_longue(date.fromisoformat(origine))}') if t]


def memoires(jour: dict, noms: bool = False) -> str:
    """`noms` : sans dire à quelles heures."""
    return ' ; '.join(c['title'] + (' (à laudes seulement)' if c.get('lauds_only') and not noms else '') for c in jour['commemorations'])


# --- Impression -------------------------------------------------------------------------------

def page_du_jour(jour: dict, simple: bool) -> str:
    """Le jour entier. Au mode simple, sans le martyrologe."""
    pages = onglets(jour, simple)
    lecture = pages.pop(MARTYROLOGE)
    dites = memoires(jour)
    return (f"<p>{date_longue(date.fromisoformat(jour['date'])).capitalize()}</p><h1>{escape(jour['title'])}</h1>"
            f"<p>{escape(' · '.join(traits(jour)))}</p>" + (f'<p>Mémoires : {escape(dites)}</p>' if dites else '')
            + ''.join(pages.values()) + ('' if simple else f'<h3>{MARTYROLOGE}</h3>{lecture}'))


def page_de_la_liste(titre: str, jours: list[dict]) -> str:
    """L'année entière met chaque mois sur sa page."""
    mois = sorted({j['date'][:7] for j in jours})
    corps = ''
    for m in mois:
        saut = ' style="page-break-before: always"' if len(jours) > 300 and m != mois[0] else ''
        corps += (f'<h3{saut}>{MOIS[int(m[5:]) - 1].capitalize()}</h3>' if len(mois) > 1 else '') + _mois([j for j in jours if j['date'].startswith(m)])
    return f'<h1>{escape(titre)}</h1>{corps}'


def _mois(jours: list[dict]) -> str:
    lignes = []
    for j in jours:
        d = date.fromisoformat(j['date'])
        fete = escape(j['title'])
        if dites := memoires(j):
            fete += f'<br>{_doux("Mém. " + dites)}'
        lignes.append(f'<tr><td class="nom" width="11%">{JOURS[d.weekday()][:3]}. {d.day}</td><td class="nom">{fete}</td>'
                      f'<td class="nom" width="10%">{_doux(j["color"] or "")}</td><td width="13%">{_doux(rang_court(j))}</td></tr>')
    return f'<table width="100%" cellspacing="0" cellpadding="0">{"".join(lignes)}</table>'


def rang_court(jour: dict) -> str:
    return jour.get('rank_short') or CLASSES.get(jour['degree'], '')


def solennel(jour: dict) -> bool:
    return jour['degree'] == 1 or '1re' in (jour.get('rank_short') or '')
