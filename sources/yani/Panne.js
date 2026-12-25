import { langue, t } from './langue.js'
import { noterPlace } from './reprise.js'
import './panne.css'

/**
 * Quand le jeu ne peut pas démarrer, ou que l'affichage 3D s'arrête en route.
 * - « fichier » : un modèle ou une texture n'est pas arrivé (réseau) ;
 * - « graphique » : le navigateur ne propose pas la 3D ; on montre l'île en vidéo ;
 * - « perdue » : la carte graphique a coupé l'affichage en cours de partie ;
 * - « autre » : une erreur du jeu lui-même.
 * WebGPU qui lâche : la page se recharge une fois avec WebGL, et s'y tient jusqu'à la fermeture de l'onglet.
 */

const CLE = 'yaniWebGL'

/** vrai si WebGPU a déjà lâché dans cet onglet */
export function webglForce()
{
    try
    {
        return sessionStorage.getItem(CLE) === '1'
    }
    catch(e)
    {
        return false
    }
}

/** recharge la page avec WebGL ; false si c'est déjà fait ou impossible (il faut alors afficher la panne) */
export function passerEnWebGL()
{
    if(webglForce() || !document.createElement('canvas').getContext('webgl2'))
        return false
    try
    {
        sessionStorage.setItem(CLE, '1')
    }
    catch(e)
    {
        // sans stockage, la page rechargée reprendrait WebGPU et tournerait en boucle
        return false
    }
    noterPlace()
    location.reload()
    return true
}

export function genreDePanne(erreur)
{
    if(erreur?.graphique)
        return 'graphique'
    // les modules chargés à la demande (Rapier) échouent sans passer par ResourcesLoader
    if(erreur?.fichier || /dynamically imported module|importing a module script|failed to fetch|networkerror|load failed/i.test(erreur?.message ?? ''))
        return 'fichier'
    return 'autre'
}

const TEXTES = {
    fichier: {
        titre: { fr: 'Le jeu n\'a pas pu se charger', en: 'The game could not load' },
        texte: { fr: 'Un fichier n\'est pas arrivé, sans doute à cause du réseau. Vérifie ta connexion, puis recharge la page.', en: 'A file did not come through, probably because of the network. Check your connection, then reload the page.' },
    },
    graphique: {
        titre: { fr: 'Ton navigateur n\'affiche pas la 3D', en: 'Your browser can\'t display 3D' },
        texte: { fr: 'Le jeu a besoin de WebGL 2 ou de WebGPU. Active l\'accélération graphique dans les réglages du navigateur et recharge la page, ou ouvre le jeu sur un autre appareil.', en: 'The game needs WebGL 2 or WebGPU. Turn on graphics acceleration in your browser settings and reload the page, or open the game on another device.' },
        video: true,
    },
    perdue: {
        titre: { fr: 'L\'affichage 3D s\'est arrêté', en: 'The 3D display stopped' },
        texte: { fr: 'La carte graphique a coupé l\'image. Recharge la page : tu reprendras au même endroit.', en: 'The graphics card cut the picture. Reload the page and you will be back in the same place.' },
    },
    autre: {
        titre: { fr: 'Le jeu n\'a pas pu démarrer', en: 'The game could not start' },
        texte: { fr: 'Une erreur l\'arrête au démarrage. Recharge la page ; si elle revient, essaie un autre navigateur.', en: 'An error stops it at startup. Reload the page; if it happens again, try another browser.' },
        video: true,
    },
}

export function afficherPanne(genre, detail = '')
{
    if(document.querySelector('.yani-panne'))
        return
    const { titre, texte, video } = TEXTES[genre]

    const ecran = document.createElement('section')
    ecran.className = 'yani-panne'
    ecran.classList.toggle('avec-video', !!video)
    ecran.dataset.genre = genre
    ecran.setAttribute('role', 'alert')
    ecran.innerHTML = /* html */`
        <div class="message">
            <h1>${t(titre)}</h1>
            <p>${t(texte)}</p>
            <button type="button" class="recharger">${t({ fr: 'Recharger la page', en: 'Reload the page' })}</button>
            <p class="ailleurs">
                <a href="yani/cv/cv-yani-mohellebi-${langue}.pdf" target="_blank" rel="noopener">${t({ fr: 'Lire mon CV', en: 'Read my CV' })}</a>
                <a href="https://www.yanimohellebi.tech" target="_blank" rel="noopener">${t({ fr: 'Voir mon portfolio', en: 'See my portfolio' })}</a>
            </p>
            <small></small>
        </div>
    `
    // l'erreur brute n'aide pas quelqu'un dont le navigateur n'a pas la 3D : elle reste dans la console
    ecran.querySelector('small').textContent = genre === 'graphique' ? '' : detail
    ecran.querySelector('.recharger').addEventListener('click', () =>
    {
        if(genre === 'perdue')
            noterPlace()
        location.reload()
    })

    if(video)
    {
        const calme = matchMedia('(prefers-reduced-motion: reduce)').matches
        const film = document.createElement('video')
        film.muted = true
        film.loop = true
        film.playsInline = true
        film.controls = true
        film.autoplay = !calme
        film.poster = 'yani/clip/ile.webp'
        film.setAttribute('aria-label', t({ fr: 'L\'île en vidéo, sans le son', en: 'The island on video, no sound' }))
        for(const type of [ 'webm', 'mp4' ])
        {
            const source = document.createElement('source')
            source.src = `yani/clip/ile.${type}`
            source.type = `video/${type}`
            film.append(source)
        }
        ecran.prepend(film)
    }

    document.querySelector('.game')?.setAttribute('inert', '')
    // le clavier du jeu écoute window : Entrée et Espace doivent activer les boutons d'ici
    ecran.addEventListener('keydown', (event) => event.stopPropagation())
    document.body.append(ecran)
    ecran.querySelector('.recharger').focus()
}
