import { Game } from '../Game/Game.js'
import './aide.css'

/**
 * « Comment jouer » : s'ouvre une fois, à la fin de l'intro, puis revient avec le bouton « ? ».
 * Deux versions : clavier et souris, ou écran tactile.
 */

const CLAVIER = [
    [ [ 'Z', 'Q', 'S', 'D' ], 'ou les flèches', 'Rouler, puis marcher une fois descendu' ],
    [ [ 'Clic' ], 'maintenu, puis glisser', 'Tourner la caméra. La molette zoome.' ],
    [ [ 'E' ], null, 'Entrer dans un bâtiment, ouvrir un présentoir' ],
    [ [ 'F' ], null, 'Descendre de la voiture ou y remonter' ],
    [ [ 'Maj', 'Espace', 'P' ], null, 'Courir, sauter, mettre les patins' ],
    [ [ 'M' ], null, 'La carte, pour trouver les bâtiments' ],
]

const TACTILE = [
    [ [ 'Un doigt' ], null, 'Pose-le et glisse : on roule, on marche' ],
    [ [ 'Deux doigts' ], null, 'Tourner la caméra, pincer pour zoomer' ],
    [ [ 'Interagir' ], null, 'Entrer dans un bâtiment, ouvrir un présentoir' ],
    [ [ 'Descendre' ], null, 'Quitter la voiture, puis « Monter » pour y revenir' ],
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
        const raccourci = location.hash.includes('skip')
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
        this.bouton.setAttribute('aria-label', 'Comment jouer')
        this.bouton.innerHTML = '<span class="interieur"><span class="point">?</span></span>'
        this.bouton.addEventListener('click', () => this.ouvrir())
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
            if(event.key === 'Escape' || event.key === 'Enter')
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
            const caps = touches.map((t) => `<kbd>${t}</kbd>`).join('')
            const suite = apres ? `<span class="apres">${apres}</span>` : ''
            return `<li><span class="touches">${caps}${suite}</span><span class="texte">${texte}</span></li>`
        }).join('')

        this.element.innerHTML = `
            <div class="carte">
                <h2 id="yani-aide-titre">Bienvenue sur mon île</h2>
                <p class="chapeau">Neuf bâtiments, un par passion : livres, films, musique, dessins, sport, anime… Roule jusqu'à l'un d'eux et entre. Au nord-est, il y a un circuit chronométré, et un bowling au milieu de la boucle.</p>
                <ul class="gestes">${lignes}</ul>
                <div class="pied">
                    <button class="js-fermer partir">C'est parti</button>
                    <p class="note">Ce panneau revient avec le bouton <b>?</b> en haut à droite.</p>
                </div>
            </div>`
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
        this.game.canvasElement?.focus?.()

        if(!this.vue)
        {
            this.vue = true
            localStorage.setItem('yaniAideVue', '1')
            setTimeout(() => this.game.pieton?.montrerIndice('Astuce : la carte (M) montre où sont les bâtiments', 5), 2500)
        }
    }
}
