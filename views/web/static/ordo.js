'use strict';
/* Interface de l'ordo. L'adresse porte tout l'état : #2026-12-13/fr/strasbourg, ou #2026-12-13/1955 */

const $ = id => document.getElementById(id);
const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre',
  'novembre', 'décembre'];
const CLASSES = { 1: 'I', 2: 'II', 3: 'III', 4: 'IV' };
const JOUR_COURT = new Intl.DateTimeFormat('fr', { weekday: 'short', timeZone: 'UTC' });
const DATE_COURTE = new Intl.DateTimeFormat('fr', { day: 'numeric', month: 'short', timeZone: 'UTC' });
const DATE_LONGUE = new Intl.DateTimeFormat('fr',
  { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
const PREMIERE = '1900-01-01', DERNIERE = '2100-12-31';

const PAR_DEFAUT = '1960';

const etat = { date: '', rubriques: PAR_DEFAUT, lieu: '', jours: [], cle: '', anneeEntiere: false, simple: true };
const ecranLarge = matchMedia('(min-width: 861px)');
let demande = 0;   // seule la dernière demande s'affiche

/* --- Outils ------------------------------------------------------------------------------ */

/** el('p', {className: 'x'}, 'texte', autre) : le texte n'est jamais lu comme du HTML */
function el(nom, proprietes = {}, ...enfants) {
  const noeud = Object.assign(document.createElement(nom), proprietes);
  noeud.append(...enfants.filter(e => e !== null && e !== undefined && e !== ''));
  return noeud;
}
const enDate = iso => new Date(iso + 'T00:00:00Z');
const enIso = d => d.toISOString().slice(0, 10);
const decaler = (iso, n) => { const d = enDate(iso); d.setUTCDate(d.getUTCDate() + n); return enIso(d); };
const sansAccent = t => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[’']/g, ' ').toLowerCase();
const adresse = date => '#' + [date, etat.rubriques === PAR_DEFAUT ? '' : etat.rubriques, etat.lieu].filter(Boolean).join('/');
const pastille = couleur => el('span', { className: 'pastille ' + (couleur || '') });

function aujourdhui() {
  const d = new Date();
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map(n => String(n).padStart(2, '0')).join('-');
}

function decalerMois(iso, n) {
  const d = enDate(iso.slice(0, 7) + '-01');
  d.setUTCMonth(d.getUTCMonth() + n);
  return enIso(d);
}

async function lire(chemin, parametres = {}) {
  const reponse = await fetch(chemin + '?' + new URLSearchParams(parametres));
  const contenu = await reponse.json();
  if (!reponse.ok) throw new Error(contenu.error);
  return contenu;
}

function annoncer(texte, erreur = false) {
  $('etat').textContent = texte;
  $('etat').classList.toggle('erreur', erreur);
}

/* --- Liste --------------------------------------------------------------------------------- */

function ligne(jour, avecDate) {
  const d = enDate(jour.date);
  const memoires = jour.commemorations.map(c => c.title).join(' ; ');
  const lien = el('a', { href: adresse(jour.date) },
    ...(avecDate
      ? [el('span', { className: 'date-longue' }, DATE_COURTE.format(d))]
      : [el('span', { className: 'semaine' }, JOUR_COURT.format(d)),
        el('span', { className: 'quantieme' }, String(d.getUTCDate()))]),
    pastille(jour.color),
    el('span', { className: 'fete' }, jour.title, memoires && el('span', { className: 'memoire' }, 'Mém. ' + memoires)),
    el('span', { className: 'classe', title: jour.rank || 'Classe' }, jour.rank_short ?? CLASSES[jour.degree] ?? ''));
  if (jour.date === etat.date) lien.setAttribute('aria-current', 'date');
  return el('li', {
    className: [/1re/.test(jour.rank_short) || jour.degree === 1 ? 'classe-1' : '', d.getUTCDay() === 0 && 'dimanche', jour.date === aujourdhui() && 'maintenant']
      .filter(Boolean).join(' '),
  }, lien);
}

function afficherListe() {
  const cherche = sansAccent($('recherche').value.trim());
  const mois = etat.date.slice(0, 7);
  const tout = etat.anneeEntiere && !cherche;
  const jours = cherche
    ? etat.jours.filter(j => sansAccent([j.title, ...j.commemorations.map(c => c.title), j.also || ''].join(' ')).includes(cherche))
    : etat.jours.filter(j => tout || j.date.startsWith(mois));
  const precisions = [etat.rubriques !== PAR_DEFAUT && 'rubriques ' + $('rubriques').selectedOptions[0].text,
    $('calendrier').value && $('calendrier').selectedOptions[0].text].filter(Boolean).join(', ');
  const annee = etat.date.slice(0, 4);
  $('titre-liste').textContent = (cherche
    ? `${jours.length} jour${jours.length > 1 ? 's' : ''} en ${annee}`
    : tout ? `Ordo de l’année ${annee}` : `${MOIS[+mois.slice(5) - 1]} ${annee}`) + (precisions && ` (${precisions})`);
  const liste = choisis => el('ul', { className: 'jours' }, ...choisis.map(j => ligne(j, Boolean(cherche))));
  $('jours').replaceChildren(...(!jours.length
    ? [el('p', {}, 'Aucune fête ni mémoire de ce nom cette année-là.')]
    : tout
      ? MOIS.flatMap((nom, i) => [el('h3', {}, nom), liste(jours.filter(j => +j.date.slice(5, 7) === i + 1))])
      : [liste(jours)]));
  $('mois').value = tout ? 'tout' : String(+mois.slice(5) - 1);
  $('annee').value = annee;
  const unite = tout ? 'Année' : 'Mois';
  $('avant').ariaLabel = unite + (tout ? ' précédente' : ' précédent');
  $('apres').ariaLabel = unite + (tout ? ' suivante' : ' suivant');
  if (ecranLarge.matches) $('jours').querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' });
}

/* --- Jour ---------------------------------------------------------------------------------- */

function rubrique(titre, ...contenu) {
  return contenu.length ? [el('h3', {}, titre), ...contenu] : [];
}
const definitions = lignes => lignes.length
  ? [el('dl', {}, ...lignes.flatMap(l => [el('dt', {}, l.label), el('dd', {}, l.text)]))] : [];

/** Une ligne d'office : psaume et antienne, leçon et répons, ou simple incipit */
function ligneOffice(l) {
  return [l.heading ? el('p', { className: 'nocturne' }, l.heading) : null,
    el('p', { className: 'a-dire' },
      l.psalm ? el('span', { className: 'reference' }, l.psalm) : null,
      l.text ? el('span', { lang: 'la' }, l.text) : null,
      l.note ? el('span', { className: 'reference' }, l.note) : null,
      l.source ? el('small', {}, l.source) : null,
      l.response ? el('span', { className: 'repons', lang: 'la' }, '℟. ' + l.response) : null)];
}

function heure(h) {
  return el('section', { className: 'heure', id: 'heure-' + h.id },
    el('h4', {}, h.name, h.form ? el('small', {}, h.form) : null),
    el('dl', {}, ...h.parts.flatMap(p => [
      el('dt', {}, p.name, p.source ? el('small', {}, p.source) : null),
      el('dd', {}, ...p.lines.flatMap(ligneOffice).filter(Boolean))])));
}

const avertissements = jour => jour.office.notices.map(t => el('p', { className: 'reserve' }, t));

/** Mode simple : une ligne pour la messe, quelques-unes pour l'office */
function abrege(jour) {
  return [...avertissements(jour), ...definitions([...jour.summary, ...jour.mass_notes])];
}

/** Mode détaillé : chaque partie de la messe et de chaque heure */
function detail(jour) {
  const bouton = h => el('button', {
    type: 'button', onclick: () => document.getElementById('heure-' + h.id).scrollIntoView(),
  }, h.name);
  return [
    ...avertissements(jour),
    el('nav', { className: 'heures', ariaLabel: 'Messe et heures' }, ...[...jour.masses, ...jour.office.hours].map(bouton)),
    ...jour.masses.map(heure),
    ...definitions(jour.mass_notes),
    ...jour.office.hours.map(heure)];
}

function choixDuMode(jour) {
  const bouton = (nom, simple) => el('button', {
    type: 'button', ariaPressed: String(etat.simple === simple), onclick: () => {
      etat.simple = simple;
      localStorage.setItem('affichage', simple ? 'simple' : 'detaille');
      afficherJour(jour);
      $('jour').querySelector('.modes [aria-pressed="true"]').focus();
    },
  }, nom);
  return el('div', { className: 'modes', role: 'group', ariaLabel: 'Affichage' },
    bouton('Simple', true), bouton('Détaillé', false));
}

function voisin(date, texte) {
  return date < PREMIERE || date > DERNIERE ? el('span') : el('a', { href: adresse(date) }, texte);
}

function afficherJour(jour) {
  const detaillable = jour.office.hours.length > 0;   // pas encore pour les rubriques de 1906
  const memoires = jour.commemorations.map(c => el('li', {}, c.title,
    c.lauds_only && el('small', {}, ' (à laudes seulement)') || ''));
  $('jour').replaceChildren(
    el('nav', { className: 'voisins', ariaLabel: 'Jours voisins' },
      voisin(decaler(jour.date, -1), '‹ Veille'), voisin(decaler(jour.date, 1), 'Lendemain ›')),
    el('p', { className: 'date' }, DATE_LONGUE.format(enDate(jour.date))),
    el('h2', {}, jour.title),
    el('ul', { className: 'traits' },
      el('li', {}, pastille(jour.color), jour.color || 'Couleur inconnue'),
      jour.rank ? el('li', {}, jour.rank) : null,
      CLASSES[jour.degree] ? el('li', {}, CLASSES[jour.degree], el('sup', {}, jour.degree === 1 ? 're' : 'e'), ' classe') : null,
      jour.category ? el('li', {}, jour.category) : null),
    ...(jour.transferred_from
      ? [el('p', {}, 'Fête transférée du ' + DATE_LONGUE.format(enDate(jour.transferred_from)) + '.')] : []),
    ...rubrique('Mémoires', ...(memoires.length ? [el('ul', {}, ...memoires)] : [])),
    ...rubrique('Notes', ...(jour.notes ? [el('p', { className: 'notes' }, jour.notes)] : [])),
    el('div', { className: 'titre-office' }, el('h3', {}, detaillable ? 'Messe et office' : 'Office'), detaillable ? choixDuMode(jour) : null),
    ...(etat.simple || !detaillable ? abrege : detail)(jour),
    ...(jour.martyrology.length
      ? [el('details', { className: 'martyrologe', open: ecranLarge.matches && !etat.simple }, el('summary', {}, 'Martyrologe'),
        ...jour.martyrology.map(t => el('p', {}, t)))] : []));
  $('jour').scrollTop = 0;
  document.title = jour.title + ' – Ordo Romanum';
  $('logo').src = $('favicon').href = `icone-${(jour.color || 'Rouge').toLowerCase()}.svg`;   // le logo prend la couleur du jour
}

/* --- Navigation ---------------------------------------------------------------------------- */

const aller = date => {
  if (date >= PREMIERE && date <= DERNIERE) location.hash = adresse(date);
};

async function suivreAdresse() {
  const [date, ...suite] = decodeURIComponent(location.hash.slice(1)).split('/');
  const rubrics = /^\d{4}$/.test(suite[0]) ? suite.shift() : PAR_DEFAUT;
  const [country = '', diocese = ''] = suite;
  if (!/^\d{4}-\d\d-\d\d$/.test(date) || isNaN(enDate(date))) {
    location.replace(adresse(aujourdhui()));
    return;
  }
  etat.date = date;
  etat.rubriques = rubrics;
  $('rubriques').value = rubrics;
  localStorage.setItem('rubriques', rubrics);
  etat.lieu = [country, diocese].filter(Boolean).join('/');
  $('calendrier').value = etat.lieu;
  $('calendrier').disabled = rubrics !== PAR_DEFAUT;   // les calendriers propres sont ceux de 1960
  localStorage.setItem('calendrier', etat.lieu);

  const numero = ++demande;
  const year = date.slice(0, 4), cle = [year, rubrics, etat.lieu].join('/');
  try {
    if (etat.cle !== cle) {
      annoncer('Calcul de l’année ' + year + '…');
      const { days } = await lire('api/annee', { year, rubrics, country, diocese });
      if (numero !== demande) return;
      Object.assign(etat, { jours: days, cle });
    }
    const jour = await lire('api/jour', { date, rubrics, country, diocese });
    if (numero !== demande) return;
    annoncer('');
    afficherListe();
    afficherJour(jour);
  } catch (erreur) {
    if (numero !== demande) return;
    etat.cle = '';
    $('jours').replaceChildren();
    $('jour').replaceChildren();
    $('titre-liste').textContent = '';
    annoncer(erreur instanceof TypeError ? 'L’ordo ne répond plus. Relancez l’application.' : erreur.message, true);
  }
}

async function demarrer() {
  $('mois').append(...MOIS.map((nom, i) => el('option', { value: String(i) }, nom)),
    el('option', { value: 'tout' }, 'Toute l’année'));
  annoncer('Ouverture de l’ordo…');
  const [rubriques, choix] = await Promise.all([lire('api/rubriques'), lire('api/calendriers')]);
  $('rubriques').append(...rubriques.map(r => el('option', { value: r.id }, r.name)));
  $('calendrier').append(...choix.map(c =>
    el('option', { value: [c.country, c.diocese].filter(Boolean).join('/') }, c.name)));

  etat.simple = localStorage.getItem('affichage') !== 'detaille';
  etat.lieu = localStorage.getItem('calendrier') || '';
  if (![...$('calendrier').options].some(o => o.value === etat.lieu)) etat.lieu = '';
  etat.rubriques = localStorage.getItem('rubriques') || PAR_DEFAUT;
  if (!rubriques.some(r => r.id === etat.rubriques)) etat.rubriques = PAR_DEFAUT;
  if (etat.rubriques !== PAR_DEFAUT) etat.lieu = '';

  $('rubriques').addEventListener('change', e => {
    etat.rubriques = e.target.value;
    if (etat.rubriques !== PAR_DEFAUT) etat.lieu = '';
    aller(etat.date);
  });
  $('calendrier').addEventListener('change', e => { etat.lieu = e.target.value; aller(etat.date); });
  $('recherche').addEventListener('input', afficherListe);
  const sauter = sens => () => {
    $('recherche').value = '';
    aller(decalerMois(etat.date, sens * (etat.anneeEntiere ? 12 : 1)));
  };
  $('avant').addEventListener('click', sauter(-1));
  $('apres').addEventListener('click', sauter(1));
  $('aujourdhui').addEventListener('click', () => { $('recherche').value = ''; aller(aujourdhui()); });
  $('imprimer').addEventListener('click', () => window.print());
  $('mois').addEventListener('change', e => {
    $('recherche').value = '';
    etat.anneeEntiere = e.target.value === 'tout';
    if (etat.anneeEntiere) { afficherListe(); return; }
    const choisi = String(+e.target.value + 1).padStart(2, '0');
    if (choisi === etat.date.slice(5, 7)) { afficherListe(); return; }
    aller(etat.date.slice(0, 5) + choisi + '-01');
  });
  $('annee').addEventListener('change', e => {
    const annee = Math.min(2100, Math.max(1900, Math.trunc(+e.target.value) || +etat.date.slice(0, 4)));
    e.target.value = annee;
    aller(annee + etat.date.slice(4, 8) + '01');
  });
  document.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.target.closest?.('input, select')) return;
    if (e.key === 'ArrowLeft') aller(decaler(etat.date, -1));
    if (e.key === 'ArrowRight') aller(decaler(etat.date, 1));
  });
  window.addEventListener('hashchange', suivreAdresse);
  suivreAdresse();
}

demarrer().catch(() => annoncer('L’ordo ne répond pas. Relancez l’application.', true));
