# -*- encoding:utf-8 -*-
"""
    Ce que Divinum Officium ne sait pas des livres de 1939, lu dans ces livres ; scripts/import_divinum_officium.py l'applique.

    Avant le commun des souverains pontifes (1942), chaque pape avait sa messe. Divinum Officium leur donne à tous celle d'un
    commun, et l'homélie de matines qui va avec ; il garde aussi, à saint Pierre, des chants qui ne sont pas les siens.
    M39 : missel romain, Pustet, Ratisbonne, imprimatur du 6 janvier 1939 ; B27 : bréviaire romain, partie de printemps, 1927 ;
    B31 : bréviaire romain, Pustet, Ratisbonne, 1931, partie d'automne. Adresses et détail : tests/README.md.
"""

# Fichier -> partie -> fichier de Divinum Officium où elle se trouve, ou son début quand il ne l'a nulle part
CONFESSEUR, CONFESSEUR_2 = 'Commune/C4', 'Commune/C4-1'     # Státuit ; Sacerdótes tui
MARTYR, MARTYR_2 = 'Commune/C2', 'Commune/C2-1'             # Státuit ; Sacerdótes Dei
SAINT_PIERRE = {'Graduale': 'Commune/Coronatio', 'Communio': 'Sancti/06-29'}    # Exáltent eum ; Tu es Petrus
JURAVIT = ['graduel', 'Jurávit Dóminus, et non pœnitébit']
INVENI = ['graduel', 'Invéni David servum meum, óleo']

MESSES = {
    'Sancti/01-11cc': {'Name': 'Hygíni\nPostcommunio=Hygíno'},
    'Sancti/01-16': {
        'Lectio': MARTYR_2, 'Graduale': [INVENI, ['alleluia', 'Tu es sacérdos in ætérnum']], 'Evangelium': MARTYR_2,
        'Secreta': 'Súscipe, quǽsumus, Dómine, múnera dignánter obláta: et beáti Marcélli Mártyris tui atque',
        'Communio': 'Sancti/12-04', 'Postcommunio': 'Commune/C6a'},
    'Sancti/01-18': SAINT_PIERRE,
    'Sancti/02-22': SAINT_PIERRE,
    'Sancti/03-12': {
        'Introitus': MARTYR_2, 'Lectio': 'Commune/C4a', 'Graduale': [JURAVIT], 'Tractus': [JURAVIT, ['trait', 'Beátus vir, qui timet Dóminum']],
        'Evangelium': 'Commune/C4a', 'Offertorium': MARTYR},
    'Sancti/04-11': {
        'Lectio': 'Eccli 39:6-14', 'Offertorium': CONFESSEUR, 'Secreta': CONFESSEUR_2, 'Communio': CONFESSEUR_2,
        'Postcommunio': CONFESSEUR_2},
    'Sancti/04-17': {'Evangelium': 'Joann 16:20-22'},
    'Sancti/04-22': {'Lectio': 'Apoc 19:1-9'},
    'Sancti/05-19': {'Evangelium': 'Matt 19:27-29'},
    'Sancti/05-25': {'Evangelium': CONFESSEUR_2},
    'Sancti/05-25o': {'Name': 'Urbáni\nPostcommunio=Urbáno', 'Secreta': 'Tempora/Epi3-0'},
    'Sancti/05-30': {'Name': 'Felícis\nSecreta=Felíce\nPostcommunio=Felíce', 'Secreta': MARTYR_2, 'Postcommunio': MARTYR_2},
    'Sancti/06-20': {'Graduale': [INVENI, ['alleluia', 'Tu es sacérdos in ætérnum']]},
    'Sancti/07-03': {
        'Introitus': CONFESSEUR_2, 'Oratio': 'Deus, qui beátum Leónem Pontíficem Sanctórum tuórum méritis coæquásti: concéde propítius; ut,',
        'Lectio': CONFESSEUR_2, 'Graduale': CONFESSEUR_2, 'Offertorium': CONFESSEUR_2,
        'Secreta': 'Annue nobis, quǽsumus, Dómine, ut intercessióne beáti Leónis hæc nobis prosit oblátio:',
        'Communio': CONFESSEUR_2,
        'Postcommunio': 'Deus, qui ánimæ fámuli tui Leónis ætérnæ beatitúdinis prǽmia contulísti: concéde propítius;'},
    'Sancti/07-13': {'Evangelium': MARTYR},
    'Sancti/08-01': {'Communio': 'Sancti/06-29'},
    'Sancti/08-15t': {'Lectio': 'Eccli 24:11-13; 24:15-20'},             # le livre, mal nommé
    'Sancti/09-23': dict.fromkeys(('Introitus', 'Lectio', 'Graduale', 'Tractus', 'Evangelium', 'Offertorium', 'Communio'), MARTYR),
    'Sancti/10-14': {
        'Introitus': MARTYR_2, 'Lectio': 'Hebr 5:1-4', 'Graduale': [INVENI, ['alleluia', 'Amávit eum Dóminus, et ornávit']],
        'Evangelium': 'Matt 10:26-32', 'Communio': CONFESSEUR_2},
    'Sancti/11-12': {'Lectio': '1 Pet 4:13-19', 'Evangelium': MARTYR},
    'Sancti/11-23': {
        'Graduale': [JURAVIT, ['alleluia', 'Hic est Sacérdos, quem coronávit']], 'Evangelium': CONFESSEUR_2, 'Communio': CONFESSEUR_2},
    'Sancti/12-11': {
        'Introitus': CONFESSEUR_2, 'Lectio': CONFESSEUR_2, 'Evangelium': CONFESSEUR_2, 'Secreta': 'Commune/C6a',
        'Communio': 'Sancti/12-04', 'Postcommunio': 'Sancti/10-07t'},
    'Sancti/12-31': {'Introitus': CONFESSEUR_2, 'Communio': CONFESSEUR_2},
}

# Le troisième nocturne explique l'évangile de la messe : B27 pour mars et mai, B31 de septembre à novembre ; les 13 juillet
# et 31 décembre se déduisent de l'évangile de M39 (Divinum Officium a la même homélie au 31 dans ses versions tridentines)
HOMELIES = {
    'Sancti/05-19': 'Commune/C5b', 'Sancti/05-25': CONFESSEUR_2, 'Sancti/07-13': MARTYR, 'Sancti/09-23': MARTYR,
    'Sancti/10-14': 'Commune/C2a-1', 'Sancti/11-12': MARTYR, 'Sancti/11-23': CONFESSEUR_2, 'Sancti/12-31': 'Commune/C5',
}
# B27, 12 mars : la sienne, en deux leçons ; « IX Lectio de Homilia Feriæ »
SAINT_GREGOIRE = {
    'Lectio7': {'titre': 'Léctio sancti Evangélii secúndum Matthǽum', 'homelie': 'Homilía sancti Gregórii Papæ',
                'debut': 'Considerándum nobis est, ut, qui', 'ref': 'Matt 5:13-19'},
    'Lectio8': {'debut': 'Et sæpe vidémus, quod petra'},
}


def corriger_offices(offices: dict) -> None:
    for nom, commun in HOMELIES.items():
        offices[nom]['parties'] |= {s: offices[commun]['parties'][s] for s in ('Lectio7', 'Lectio8', 'Lectio9')}
    offices['Sancti/03-12']['parties'] |= SAINT_GREGOIRE
    del offices['Sancti/03-12']['parties']['Lectio9']


def corriger_messes(messes: dict) -> None:
    for nom, parties in MESSES.items():
        for section, valeur in parties.items():
            source = messes.get(valeur) if isinstance(valeur, str) else None
            messes[nom]['parties'][section] = source['parties'][section] if source else valeur
    # L'octave de l'Assomption redit la messe d'avant 1950, « Gaudeámus », comme ses oraisons
    for messe in messes.values():
        if messe['lien'] and messe['lien'][1].capitalize() == 'Sancti/08-15':
            messe['lien'][1] = 'Sancti/08-15t'
            messe['parties']['Rule'] = messe['parties']['Rule'].replace('Sancti/08-15;', 'Sancti/08-15t;')
    del messes['Sancti/08-15']
