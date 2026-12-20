/**
 * Les tampons du passeport de Lyon : un par bâtiment, chacun au nom d'un quartier de Lyon, dessiné en SVG
 * (forme, encre, pictogramme du quartier). Rien n'est une image : tout tient dans ce fichier.
 *
 * Le lien bâtiment → quartier est un clin d'œil, pas un fait sur Yani : le cinéma à Monplaisir (les frères
 * Lumière), le musée à Confluence, les écrits à Fourvière (ses théâtres antiques), la salle de sport au parc
 * de la Tête d'Or, le labo IA à Gerland (le quartier des labos)…
 */

// encres mates (rien de vif : le tampon est posé sur du papier crème, en mode multiplication)
const ENCRES = {
    bleue: '#284a8f',
    rouge: '#a8322a',
    verte: '#2e6a4a',
    violette: '#58407f',
    sepia: '#7b4a26',
    canard: '#1e6470',
    bordeaux: '#7d2440',
    ardoise: '#3d4f63',
}

// pictogrammes dessinés dans un carré de 40 × 40, au trait (currentColor)
const PICTOS = {
    // la basilique de Fourvière : quatre tours, la nef, la statue au sommet
    basilique: 'M7 34h26 M9 34V16h4v18 M27 34V16h4v18 M9 16l2-3 2 3 M27 16l2-3 2 3 M13 34V23h14v11 M13 23l7-6 7 6 M20 17v-7 M18 12h4 M18 34v-5a2 2 0 0 1 4 0v5',
    // le Gros Caillou de la Croix-Rousse, sur son socle
    caillou: 'M7 34h26 M11 34c-3-5-1-13 5-14 4-4 11-2 12 3 4 2 4 8 1 11z M16 24c2-1 4-1 6 1 M24 28c1 1 2 1 3 0',
    // la tour « Crayon » de la Part-Dieu
    crayon: 'M8 34h24 M16 34V14h8v20 M16 14l4-8 4 8 M19 18v12 M21 18v12 M11 34V26h5 M24 28h5v6',
    // une traboule du Vieux-Lyon : façade à arcades sous un pignon
    traboule: 'M6 34h28 M8 34V19h24v15 M6 19l14-10 14 10 M11 34v-6a3 3 0 0 1 6 0v6 M23 34v-6a3 3 0 0 1 6 0v6 M18 15h4',
    // le musée des Confluences : un cristal posé sur l'eau
    cristal: 'M5 30l9-15 11-4 10 9-5 10z M14 15l5 15 M25 11l-6 19 M5 34q4-2 8 0t8 0t8 0t8 0',
    // le cinématographe des Lumière, à Monplaisir
    cinema: 'M9 17h17v11H9z M26 20l6-3v11l-6-3 M14 11m-4 0a4 4 0 1 0 8 0a4 4 0 1 0-8 0 M23 11m-4 0a4 4 0 1 0 8 0a4 4 0 1 0-8 0 M9 22H5 M17 28l-5 7 M17 28l5 7 M17 28v7',
    // la grille du parc de la Tête d'Or
    grille: 'M6 34h28 M9 34V15 M14 34V13 M20 34V10 M26 34V13 M31 34V15 M7 18h26 M7 29h26 M9 15l-1-2 M31 15l1-2 M20 10v-3 M14 13v-2 M26 13v-2',
    // le pont de la Guillotière : arches sur le Rhône
    pont: 'M3 20h34 M3 23h34 M5 23v9 M35 23v9 M5 32q7-10 15 0q8-10 15 0 M20 23v9 M3 36q4-2 8 0t8 0t8 0t8 0',
    // l'Opéra des Terreaux : la voûte de verre sur les façades
    opera: 'M7 34h26 M9 34V22h22v12 M9 22a11 10 0 0 1 22 0 M13 34v-8 M18 34v-8 M22 34v-8 M27 34v-8 M12 17h16',
    // Gerland, quartier des labos : un graphe (le labo IA)
    graphe: 'M10 28l10-15 10 13-8 6z M10 28l12 4 M20 13l2 19 M10 28m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M20 13m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M30 26m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M22 32m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0',
    // le phare de l'îlot (tampon du sommet)
    phare: 'M15 34l2-18h6l2 18z M16 25h8 M17 20h6 M14 16h12 M17 16v-4h6v4 M16 12l4-4 4 4 M8 10l5 2 M32 10l-5 2 M6 34h28',
}

/**
 * L'ordre du carnet : en partant de la place, dans le sens des aiguilles d'une montre, le labo de l'îlot en dernier.
 * nom : le bâtiment ; quartier : le tampon ; arr : l'arrondissement de Lyon.
 */
export const TAMPONS = [
    { id: 'bureau', nom: { fr: 'Bureau', en: 'Office' }, quartier: 'Part-Dieu', arr: 3, forme: 'rect', encre: 'ardoise', picto: 'crayon' },
    { id: 'ecrits', nom: { fr: 'Écrits', en: 'Writing' }, quartier: 'Fourvière', arr: 5, forme: 'rond', encre: 'violette', picto: 'basilique' },
    { id: 'arcade', nom: { fr: 'Arcade', en: 'Arcade' }, quartier: 'Guillotière', arr: 7, forme: 'octo', encre: 'bleue', picto: 'pont' },
    { id: 'biblio', nom: { fr: 'Bibliothèque', en: 'Library' }, quartier: 'Vieux-Lyon', arr: 5, forme: 'ovale', encre: 'sepia', picto: 'traboule' },
    { id: 'musee', nom: { fr: 'Musée', en: 'Museum' }, quartier: 'Confluence', arr: 2, forme: 'rond', encre: 'canard', picto: 'cristal' },
    { id: 'cine', nom: { fr: 'Cinéma', en: 'Cinema' }, quartier: 'Monplaisir', arr: 8, forme: 'rect', encre: 'bordeaux', picto: 'cinema' },
    { id: 'disques', nom: { fr: 'Disquaire', en: 'Record shop' }, quartier: 'Croix-Rousse', arr: 4, forme: 'octo', encre: 'rouge', picto: 'caillou' },
    { id: 'anime', nom: { fr: 'Anime & manga', en: 'Anime & manga' }, quartier: 'Terreaux', arr: 1, forme: 'rond', encre: 'rouge', picto: 'opera' },
    { id: 'gym', nom: { fr: 'Salle de sport', en: 'Gym' }, quartier: 'Tête d\'Or', arr: 6, forme: 'ovale', encre: 'verte', picto: 'grille' },
    { id: 'labo', nom: { fr: 'Labo IA', en: 'AI lab' }, quartier: 'Gerland', arr: 7, forme: 'rect', encre: 'bleue', picto: 'graphe' },
]

export const TAMPON_PHARE = { id: 'phare', quartier: { fr: 'Sommet du phare', en: 'Lighthouse top' }, forme: 'rond', encre: 'bleue', picto: 'phare' }

/** un petit nombre fixe par identifiant (inclinaison du tampon, choix du grain d'encre) */
function hache(texte)
{
    let h = 7
    for(const c of texte)
        h = (h * 31 + c.charCodeAt(0)) >>> 0
    return h
}

export function inclinaison(id)
{
    return ((hache(id) % 17) - 8) * 1.1
}

const echapper = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

/** les filtres d'encre (grain, bords irréguliers), posés une fois dans la page ; quatre grains différents */
export function filtresEncre()
{
    if(document.getElementById('yani-encre-0'))
        return
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
    svg.setAttribute('aria-hidden', 'true')
    svg.setAttribute('width', '0')
    svg.setAttribute('height', '0')
    svg.style.position = 'absolute'
    svg.innerHTML = [ 3, 11, 23, 41 ].map((graine, i) => `
        <filter id="yani-encre-${i}" x="-8%" y="-8%" width="116%" height="116%">
            <feTurbulence type="fractalNoise" baseFrequency="0.75" numOctaves="2" seed="${graine}" result="grain"/>
            <feColorMatrix in="grain" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  -2.4 0 0 0 2.05" result="masque"/>
            <feComposite in="SourceGraphic" in2="masque" operator="in" result="encre"/>
            <feTurbulence type="fractalNoise" baseFrequency="0.05" numOctaves="2" seed="${graine + 5}" result="onde"/>
            <feDisplacementMap in="encre" in2="onde" scale="2.4" xChannelSelector="R" yChannelSelector="G"/>
        </filter>`).join('')
    document.body.append(svg)
}

/**
 * Le dessin d'un tampon (SVG, 120 × 120). `haut` : le nom du quartier ; `bas` : « LYON 5e » ; `date` : jour
 * de la première visite (ou rien).
 */
export function dessinTampon({ id, forme, encre, picto }, haut, bas, date = '')
{
    const c = ENCRES[encre] ?? ENCRES.bleue
    const grain = `url(#yani-encre-${hache(id) % 4})`
    const p = `t-${id}-${Math.random().toString(36).slice(2, 7)}`
    const H = echapper(haut.toUpperCase())
    const B = echapper(bas.toUpperCase())
    const D = echapper(date)
    const trait = `fill="none" stroke="${c}" stroke-linecap="round" stroke-linejoin="round"`
    const pictogramme = (x, y, s) => `<path d="${PICTOS[picto]}" transform="translate(${x} ${y}) scale(${s})" ${trait} stroke-width="${2.6 / s}"/>`
    const texte = (x, y, taille, contenu, espace = 1.5) =>
        `<text x="${x}" y="${y}" text-anchor="middle" fill="${c}" font-family="'Bebas Neue', Impact, sans-serif" font-size="${taille}" letter-spacing="${espace}">${contenu}</text>`
    // un nom long rétrécit pour tenir dans la forme
    const taille = (base, max) => Math.min(base, (max / Math.max(1, H.length)) * 1.9)
    let corps = ''

    if(forme === 'rond')
    {
        corps = `
            <defs>
                <path id="${p}-h" d="M18 60a42 42 0 0 1 84 0"/>
                <path id="${p}-b" d="M9 60a51 51 0 0 0 102 0"/>
            </defs>
            <circle cx="60" cy="60" r="55" ${trait} stroke-width="3.4"/>
            <circle cx="60" cy="60" r="38" ${trait} stroke-width="1.4"/>
            <text fill="${c}" font-family="'Bebas Neue', Impact, sans-serif" font-size="${taille(14, 92)}" letter-spacing="1.6"><textPath href="#${p}-h" startOffset="50%" text-anchor="middle">${H}</textPath></text>
            <text fill="${c}" font-family="'Bebas Neue', Impact, sans-serif" font-size="12" letter-spacing="2.2"><textPath href="#${p}-b" startOffset="50%" text-anchor="middle">${B}</textPath></text>
            <path d="M8 60l3-2 3 2-3 2z M106 60l3-2 3 2-3 2z" fill="${c}"/>
            ${pictogramme(40, 33, 1)}
            ${D ? texte(60, 86, 10, D, 1) : ''}`
    }
    else if(forme === 'ovale')
    {
        corps = `
            <ellipse cx="60" cy="60" rx="56" ry="43" ${trait} stroke-width="3.2"/>
            <ellipse cx="60" cy="60" rx="50" ry="37" ${trait} stroke-width="1.2"/>
            ${texte(60, 37, taille(15, 70), H)}
            ${texte(60, 48, 8.5, B, 1.6)}
            <path d="M30 52h60" ${trait} stroke-width="1"/>
            ${pictogramme(46, 53, 0.7)}
            ${D ? texte(60, 91, 9, D, 0.8) : ''}`
    }
    else if(forme === 'octo')
    {
        const o = (r) => Array.from({ length: 8 }, (_, k) =>
        {
            const a = (k + 0.5) * Math.PI / 4
            return `${(60 + Math.cos(a) * r).toFixed(1)},${(60 + Math.sin(a) * r).toFixed(1)}`
        }).join(' ')
        corps = `
            <polygon points="${o(57)}" ${trait} stroke-width="3.2"/>
            <polygon points="${o(50)}" ${trait} stroke-width="1.2"/>
            ${texte(60, 36, taille(14, 72), H)}
            ${pictogramme(42, 40, 0.9)}
            ${texte(60, 86, 11, B, 2)}
            ${D ? texte(60, 97, 9, D, 1) : ''}`
    }
    else
    {
        corps = `
            <rect x="7" y="17" width="106" height="86" rx="7" ${trait} stroke-width="3.2"/>
            <rect x="13" y="23" width="94" height="74" rx="3" ${trait} stroke-width="1.2"/>
            ${texte(60, 38, taille(15, 84), H)}
            ${texte(60, 49, 8.5, B, 1.6)}
            <path d="M18 53h84 M18 84h84" ${trait} stroke-width="1"/>
            ${pictogramme(46, 55, 0.7)}
            ${D ? texte(60, 95, 9.5, D, 1) : ''}`
    }
    return `<svg class="dessin" viewBox="0 0 120 120" aria-hidden="true" style="color:${c}"><g filter="${grain}">${corps}</g></svg>`
}
