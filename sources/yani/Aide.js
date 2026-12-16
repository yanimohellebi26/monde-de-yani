import { Game } from '../Game/Game.js'
import './aide.css'
import { langue, t, changerLangue } from './langue.js'
import { boutonHud, garderFocus, lacherSiPointeur, rendreFocus } from './focus.js'
import { reprise } from './reprise.js'

/**
 * « Comment jouer » : s'ouvre une fois, à la fin de l'intro, puis revient avec le bouton « ? ».
 * Deux versions : clavier et souris, ou écran tactile.
 */

const CLAVIER = [
    [ { fr: [ 'Z', 'Q', 'S', 'D' ], en: [ 'W', 'A', 'S', 'D' ] }, { fr: 'ou les flèches', en: 'or the arrows' }, { fr: 'Rouler, puis marcher une fois descendu', en: 'Drive, then walk once you get out' } ],
    [ { fr: [ 'Souris' ], en: [ 'Mouse' ] }, null, { fr: 'Vers un bord de l\'écran : la vue tourne de ce côté', en: 'Toward an edge of the screen: the view turns that way' } ],
    [ { fr: [ 'Clic' ], en: [ 'Click' ] }, { fr: 'maintenu, puis glisser', en: 'hold and drag' }, { fr: 'Tourner la caméra. La molette zoome.', en: 'Rotate the camera. The wheel zooms.' } ],
    [ [ 'E' ], null, { fr: 'Entrer dans un bâtiment, ouvrir un présentoir', en: 'Enter a building, open a display' } ],
    [ [ 'F' ], null, { fr: 'Descendre de la voiture ou y remonter', en: 'Get out of the car or back in' } ],
    [ { fr: [ 'Maj', 'Espace', 'P' ], en: [ 'Shift', 'Space', 'P' ] }, null, { fr: 'Courir, sauter, mettre les patins', en: 'Run, jump, put on skates' } ],
    [ [ 'M' ], null, { fr: 'La carte, pour trouver les bâtiments', en: 'The map, to find the buildings' } ],
]

const TACTILE = [
    [ { fr: [ 'Un doigt' ], en: [ 'One finger' ] }, null, { fr: 'Pose-le et glisse : on roule, on marche', en: 'Put it down and slide: you drive, you walk' } ],
    [ { fr: [ 'Deux doigts' ], en: [ 'Two fingers' ] }, null, { fr: 'Tourner la caméra, pincer pour zoomer', en: 'Rotate the camera, pinch to zoom' } ],
    [ { fr: [ 'Interagir' ], en: [ 'Interact' ] }, null, { fr: 'Entrer dans un bâtiment, ouvrir un présentoir', en: 'Enter a building, open a display' } ],
    [ { fr: [ 'Descendre' ], en: [ 'Get out' ] }, null, { fr: 'Quitter la voiture, puis « Monter » pour y revenir', en: 'Leave the car, then "Get in" to drive again' } ],
]

export class Aide
{
    constructor()
    {
        this.game = Game.getInstance()
        this.ouverte = false
        this.vue = localStorage.getItem('yaniAideVue') === '1'

        this.setBouton()
        this.setCarte()

        // première visite : on attend la fin de l'intro (Reveal détruit l'intro à l'étape 2)
        const raccourci = location.hash.includes('skip') || !!reprise
        if(!this.vue && !raccourci)
        {
            const attendre = () =>
            {
                if(this.game.world?.intro === null && this.game.inputs.filters.has('wandering'))
                {
                    this.game.ticker.events.off('tick', attendre)
                    setTimeout(() => this.ouvrir(), 700)
                }
            }
            this.game.ticker.events.on('tick', attendre)
        }
    }

    setBouton()
    {
        this.bouton = document.createElement('button')
        this.bouton.className = 'yani-aide-bouton'
        this.bouton.setAttribute('aria-label', t({ fr: 'Comment jouer', en: 'How to play' }))
        this.bouton.innerHTML = '<span class="interieur"><span class="point">?</span></span>'
        this.bouton.addEventListener('click', (event) =>
        {
            lacherSiPointeur(event)
            this.ouvrir()
        })
        boutonHud(this.bouton)
        document.querySelector('.game')?.appendChild(this.bouton) ?? document.body.appendChild(this.bouton)
    }

    setCarte()
    {
        this.element = document.createElement('div')
        this.element.className = 'yani-aide'
        this.element.setAttribute('role', 'dialog')
        this.element.setAttribute('aria-modal', 'true')
        this.element.setAttribute('aria-labelledby', 'yani-aide-titre')
        document.body.appendChild(this.element)

        this.element.addEventListener('click', (event) =>
        {
            if(event.target === this.element || event.target.closest('.js-fermer'))
                this.fermer()
        })
        this.element.addEventListener('keydown', (event) =>
        {
            event.stopPropagation()
            garderFocus(this.element.querySelector('.carte') ?? this.element, event)
            // Entrée ferme la carte, sauf sur un bouton ou un lien : c'est lui qu'elle active (« English »…)
            const surCommande = event.target.closest?.('button, a, input')
            if(event.key === 'Escape' || (event.key === 'Enter' && !surCommande))
            {
                event.preventDefault()
                this.fermer()
            }
        })
        // les relâchements passent : le clavier du jeu doit savoir qu'une touche n'est plus enfoncée
    }

    remplir()
    {
        const tactile = document.documentElement.classList.contains('is-mode-touch')
        const lignes = (tactile ? TACTILE : CLAVIER).map(([ touches, apres, texte ]) =>
        {
            const caps = (Array.isArray(touches) ? touches : touches[langue]).map((k) => `<kbd>${k}</kbd>`).join('')
            const suite = apres ? `<span class="apres">${t(apres)}</span>` : ''
            return `<li><span class="touches">${caps}${suite}</span><span class="texte">${t(texte)}</span></li>`
        }).join('')

        this.element.innerHTML = `
            <div class="carte">
                <h2 id="yani-aide-titre">${t({ fr: 'Bienvenue sur mon île', en: 'Welcome to my island' })}</h2>
                <p class="chapeau">${t({
                    fr: 'Neuf bâtiments, un par passion : livres, films, musique, dessins, sport, anime… Roule jusqu\'à l\'un d\'eux et entre. Mon CV est sur le grand panneau près de la fontaine, et mes projets sont dans l\'étang, juste après l\'arche : on les pêche au bout du ponton. Il y a aussi un circuit chronométré au nord-est et un bowling au milieu de la boucle.',
                    en: 'Nine buildings, one per hobby: books, films, music, drawings, sport, anime… Drive up to one and walk in. My CV is on the big billboard by the fountain, and my projects are in the pond just past the arch: you fish them from the end of the pier. There is also a timed circuit to the north-east and a bowling lane inside the loop.',
                })}</p>
                <ul class="gestes">${lignes}</ul>
                <div class="pied">
                    <button class="js-fermer partir">${t({ fr: 'C\'est parti', en: 'Let\'s go' })}</button>
                    <p class="note">${t({ fr: 'Ce panneau revient avec le bouton <b>?</b> en haut à droite.', en: 'This card comes back with the <b>?</b> button at the top right.' })}</p>
                    <p class="yani-langues"><button type="button" data-langue="fr" lang="fr" aria-pressed="${langue === 'fr'}">Français</button><button type="button" data-langue="en" lang="en" aria-pressed="${langue === 'en'}">English</button></p>
                </div>
            </div>`
        for(const bouton of this.element.querySelectorAll('[data-langue]'))
            bouton.addEventListener('click', () => changerLangue(bouton.dataset.langue))
    }

    ouvrir()
    {
        if(this.ouverte)
            return
        this.ouverte = true
        this.remplir()
        this.filtresAvant = [ ...this.game.inputs.filters ]
        this.game.inputs.filters.clear()
        this.game.inputs.filters.add('aide')
        this.element.classList.add('visible')
        requestAnimationFrame(() => this.element.querySelector('.partir')?.focus())
    }

    fermer()
    {
        if(!this.ouverte)
            return
        this.ouverte = false
        this.element.classList.remove('visible')
        this.game.inputs.filters.clear()
        const avant = this.filtresAvant?.filter((f) => f !== 'aide') ?? []
        for(const filtre of (avant.length ? avant : [ 'wandering' ]))
            this.game.inputs.filters.add(filtre)
        rendreFocus()

        if(!this.vue)
        {
            this.vue = true
            localStorage.setItem('yaniAideVue', '1')
            setTimeout(() => this.game.pieton?.montrerIndice(t({ fr: 'Astuce : la carte (M) montre où sont les bâtiments', en: 'Tip: the map (M) shows where the buildings are' }), 5), 2500)
        }
    }
}
