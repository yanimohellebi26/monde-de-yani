/**
 * Langue du jeu : français ou anglais.
 * Ordre : ?lang=fr|en dans l'adresse, puis le choix gardé dans le navigateur, puis la langue du navigateur
 * (français pour un navigateur en français, anglais pour tous les autres).
 * Changer de langue recharge la page : les étiquettes 3D sont dessinées une fois au chargement.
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

export function changerLangue(nouvelle)
{
    if(nouvelle === langue)
        return
    try
    {
        localStorage.setItem(CLE, nouvelle)
    }
    catch(e) {}
    const url = new URL(location.href)
    url.searchParams.delete('lang')
    location.replace(url.toString())
}

/**
 * Textes de la page (sources/index.html) : un élément marqué data-en="…" prend ce contenu en anglais.
 * data-en-placeholder, data-en-aria-label, data-en-title : idem pour ces attributs.
 */
export function traduirePage(racine = document)
{
    if(!anglais)
        return
    for(const el of racine.querySelectorAll('[data-en]'))
        el.innerHTML = el.dataset.en
    for(const attribut of [ 'placeholder', 'aria-label', 'title' ])
    {
        const cle = 'en' + attribut.split('-').map((m) => m[0].toUpperCase() + m.slice(1)).join('')
        for(const el of racine.querySelectorAll(`[data-en-${attribut}]`))
            el.setAttribute(attribut, el.dataset[cle])
    }
}
