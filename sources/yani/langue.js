/**
 * Langue du jeu : français ou anglais.
 * Ordre : ?lang=fr|en dans l'adresse, puis le choix gardé dans le navigateur, puis la langue du navigateur
 * (français pour un navigateur en français, anglais pour tous les autres).
 * Changer de langue recharge la page : les étiquettes 3D sont dessinées une fois au chargement.
 * Le joueur revient au même endroit, sans revoir l'intro (yani/reprise.js).
 */

const CLE = 'yaniLangue'

function lire()
{
    try
    {
        const demandee = new URLSearchParams(location.search).get('lang')
        if(demandee === 'fr' || demandee === 'en')
        {
            localStorage.setItem(CLE, demandee)
            return demandee
        }
        const gardee = localStorage.getItem(CLE)
        if(gardee === 'fr' || gardee === 'en')
            return gardee
    }
    catch(e)
    {
        // stockage refusé (navigation privée stricte) : on suit le navigateur
    }
    return (navigator.language || 'fr').toLowerCase().startsWith('fr') ? 'fr' : 'en'
}

export const langue = lire()
export const anglais = langue === 'en'

document.documentElement.lang = langue

/** un texte des deux langues : { fr, en }, ou une chaîne déjà traduite */
export function t(texte)
{
    if(texte === null || texte === undefined)
        return ''
    if(typeof texte === 'string')
        return texte
    return texte[langue] ?? texte.fr ?? ''
}

/** un nombre à virgule : 12,34 en français, 12.34 en anglais */
export function decimal(x, chiffres = 2)
{
    const s = Number(x).toFixed(chiffres)
    return langue === 'en' ? s : s.replace('.', ',')
}

const avantChangement = []

/** fn est appelée juste avant le rechargement (yani/reprise.js y note la place du joueur) */
export function avantChangementDeLangue(fn)
{
    avantChangement.push(fn)
}

export function changerLangue(nouvelle)
{
    if(nouvelle === langue)
        return
    try
    {
        localStorage.setItem(CLE, nouvelle)
    }
    catch(e) {}
    for(const fn of avantChangement)
    {
        try
        {
            fn(nouvelle)
        }
        catch(e) {}
    }
    // la langue voyage aussi dans l'adresse : elle tient même si le stockage est refusé
    const url = new URL(location.href)
    url.searchParams.set('lang', nouvelle)
    url.hash = ''
    location.replace(url.toString())
}

/**
 * Textes de la page (sources/index.html) : un élément marqué data-en="…" prend ce contenu en anglais.
 * data-en-placeholder, data-en-aria-label, data-en-title : idem pour ces attributs.
 */
export function traduirePage(racine = document)
{
    // boutons de langue (accueil du menu, carte d'aide) : <button data-langue="en">
    for(const bouton of racine.querySelectorAll('[data-langue]'))
    {
        bouton.setAttribute('aria-pressed', String(bouton.dataset.langue === langue))
        bouton.addEventListener('click', () => changerLangue(bouton.dataset.langue))
    }
    if(!anglais)
        return
    document.title = "Yani's World"
    for(const el of racine.querySelectorAll('[data-en]'))
        el.innerHTML = el.dataset.en
    for(const attribut of [ 'placeholder', 'aria-label', 'title' ])
    {
        const cle = 'en' + attribut.split('-').map((m) => m[0].toUpperCase() + m.slice(1)).join('')
        for(const el of racine.querySelectorAll(`[data-en-${attribut}]`))
            el.setAttribute(attribut, el.dataset[cle])
    }
}

/**
 * Étiquettes courtes du contenu d'exemple (genres, statuts, machines, épreuves) : en anglais, on les
 * traduit au vol. Les avis et les notes rédigés restent dans la langue où ils sont écrits.
 */
const MOTS = {
    'Tout': 'All',
    'Science-fiction': 'Science fiction', 'Roman': 'Novel', 'Drame': 'Drama', 'Rap FR': 'French rap', 'Classique': 'Classic',
    'Électro': 'Electronic', 'Technique': 'Technical', 'Essai': 'Essay', 'Comédie': 'Comedy', 'Rap US': 'US rap',
    'Psyché': 'Psychedelic', 'Musique du monde': 'World music', 'Musique de film': 'Film score',
    'Développement perso': 'Self-help', 'Conte': 'Tale',
    'fini': 'finished', 'en cours': 'ongoing', 'en pause': 'on hold', 'abandonné': 'dropped',
    'Tractions lestées': 'Weighted pull-ups', 'Tirage vertical': 'Lat pulldown', 'Tapis de course': 'Treadmill',
    'Soulevé de terre': 'Deadlift', 'Presse à cuisses': 'Leg press', 'Développé militaire haltères': 'Dumbbell shoulder press',
    'Développé couché': 'Bench press', 'Ma salle': 'My gym',
    'banc': 'bench', 'traction': 'pull-up', 'tapis': 'treadmill', 'souleve': 'deadlift', 'presse': 'press', 'poulie': 'cable', 'halteres': 'dumbbells',
    'Plus longue sortie': 'Longest ride', '50 m nage libre': '50 m freestyle',
    '2 sorties': '2 runs', '1 sortie': '1 ride', '1 séance': '1 session',
    'Pieds bien ancrés, omoplates serrées.': 'Feet planted, shoulder blades squeezed.',
    'Le kg affiché est le lest.': 'The weight shown is the added load.',
    'Kg par haltère.': 'Kg per dumbbell.',
    'Échauffement, 10 minutes.': 'Warm-up, 10 minutes.',
    'Plutôt le soir, au bord de l\'eau.': 'Usually in the evening, by the water.',
    'Vélo de route, le week-end.': 'Road bike, at weekends.',
    'Crawl surtout.': 'Mostly front crawl.',
    'Séance préférée : jambes, même si personne ne le croit': 'Favourite session: legs, even if nobody believes it',
    'Repos entre les séries : 2 à 3 minutes sur les gros mouvements': 'Rest between sets: 2 to 3 minutes on the big lifts',
    'Musique : voir le disquaire': 'Music: see the record shop',
}

export function mot(texte)
{
    if(!anglais || typeof texte !== 'string')
        return texte
    return MOTS[texte] ?? texte
}
