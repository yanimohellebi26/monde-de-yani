import { Game } from '../Game/Game.js'
import './aide.css'
import { langue, t, changerLangue } from './langue.js'
import { boutonHud, garderFocus, lacherSiPointeur, rendreFocus, toucheSon } from './focus.js'
import { Guide } from './Guide.js'

/**
 * « Comment jouer » : la fiche complète des commandes, derrière le bouton « ? ».
 * Au premier lancement, c'est le guide (Guide.js) qui montre les gestes un par un.
 * Deux versions : clavier et souris, ou écran tactile.
 */

const CLAVIER = [
    [ { fr: [ 'Z', 'Q', 'S', 'D' ], en: [ 'W', 'A', 'S', 'D' ] }, { fr: 'ou les flèches', en: 'or the arrows' }, { fr: 'Rouler ; à pied, marcher vers là où regarde la caméra', en: 'Drive; on foot, walk where the camera looks' } ],
    [ { fr: [ 'Clic' ], en: [ 'Click' ] }, { fr: 'maintenu, puis glisser', en: 'hold and drag' }, { fr: 'Tourner et incliner la caméra. La molette zoome.', en: 'Turn and tilt the camera. The wheel zooms.' } ],
    [ { fr: [ 'Clic' ], en: [ 'Click' ] }, { fr: 'à pied', en: 'on foot' }, { fr: 'La souris tourne la vue sans bouton ; Échap la libère', en: 'The mouse turns the view without a button; Esc frees it' } ],
    [ [ 'V' ], null, { fr: 'Vue : à pied, derrière le personnage ou du dessus ; en voiture, caméra suivante (poursuite, lointaine, capot, dessus), comme le bouton Caméra', en: 'View: on foot, behind the character or from above; in the car, next camera (chase, far chase, hood, top), like the Camera button' } ],
    [ [ 'E' ], null, { fr: 'Entrer dans un bâtiment, ouvrir un présentoir', en: 'Enter a building, open a display' } ],
    [ [ 'F' ], null, { fr: 'Descendre de la voiture ; à pied, conduire la voiture la plus proche', en: 'Get out of the car; on foot, drive the nearest car' } ],
    [ [ 'G' ], null, { fr: 'Ramener les quatre voitures au paddock', en: 'Bring the four cars back to the paddock' } ],
    [ { fr: [ 'Maj', 'Espace', 'B' ], en: [ 'Shift', 'Space', 'B' ] }, null, { fr: 'Turbo ou sprint, sauter, freiner', en: 'Boost or sprint, jump, brake' } ],
    [ [ 'C' ], { fr: 'en tournant', en: 'while turning' }, { fr: 'Drift ; relâche pour un petit turbo', en: 'Drift; let go for a small boost' } ],
    [ [ 'H' ], null, { fr: 'Klaxon : il bouscule les objets autour', en: 'Horn: it knocks nearby objects around' } ],
    [ [ 'P' ], null, { fr: 'Mettre ou enlever les patins (à pied)', en: 'Put on or take off skates (on foot)' } ],
    [ [ 'M', 'R' ], null, { fr: 'La carte ; revenir sur la route la plus proche si tu es coincé', en: 'The map; back to the nearest road if you are stuck' } ],
]

const TACTILE = [
    [ { fr: [ 'Pouce gauche' ], en: [ 'Left thumb' ] }, null, { fr: 'Le joystick : rouler, marcher. Tout en haut, la course reste verrouillée.', en: 'The stick: drive, walk. All the way up locks running.' } ],
    [ { fr: [ 'Pouce droit' ], en: [ 'Right thumb' ] }, null, { fr: 'Glisser pour tourner la caméra, pincer pour zoomer', en: 'Slide to turn the camera, pinch to zoom' } ],
    [ { fr: [ 'Vue' ], en: [ 'View' ] }, null, { fr: 'À pied : vue derrière le personnage ou du dessus. En voiture, il nomme la caméra (Proche, Loin, Capot, Dessus) et passe à la suivante', en: 'On foot: behind-the-character or top view. In the car, it names the camera (Close, Far, Hood, Top) and switches to the next one' } ],
    [ { fr: [ 'Sauter', 'Courir', 'Freiner' ], en: [ 'Jump', 'Run', 'Brake' ] }, null, { fr: 'Les boutons ronds à droite ; « Courir » devient « Turbo » en voiture', en: 'The round buttons on the right; "Run" becomes "Boost" in the car' } ],
    [ { fr: [ 'Drift', 'Klaxon' ], en: [ 'Drift', 'Horn' ] }, null, { fr: 'En voiture : Drift en tournant (petit turbo au relâché), Klaxon pour bousculer les objets', en: 'In the car: Drift while turning (small boost when you let go), Horn to knock objects around' } ],
    [ { fr: [ 'Interagir' ], en: [ 'Interact' ] }, null, { fr: 'Entrer dans un bâtiment, ouvrir un présentoir', en: 'Enter a building, open a display' } ],
    [ { fr: [ 'Descendre' ], en: [ 'Get out' ] }, null, { fr: 'Quitter la voiture ; « Monter » prend la voiture la plus proche', en: 'Leave the car; "Get in" takes the nearest car' } ],
]

export class Aide
{
    constructor()
    {
        this.game = Game.getInstance()
        this.ouverte = false
        this.vue = localStorage.getItem('yaniAideVue') === '1'

        this.setBouton()
        this.setBoutonCV()
        this.setCarte()

        // première visite : plus de fiche qui s'ouvre d'office, le guide (Guide.js) montre les gestes
        // un par un ; la fiche reste derrière le bouton « ? »
        this.guide = new Guide()
    }

    setBouton()
    {
        this.bouton = document.createElement('button')
        this.bouton.className = 'yani-aide-bouton'
        this.bouton.setAttribute('aria-label', t({ fr: 'Comment jouer', en: 'How to play' }))
        this.bouton.innerHTML = '<span class="interieur"><span class="point">?</span></span>'
        this.bouton.addEventListener('click', (event) =>
        {
            // ouvert au clavier (detail 0) : le focus reviendra au bouton à la fermeture (bug 20 de l'audit)
            this.retour = event.detail === 0 ? this.bouton : null
            lacherSiPointeur(event)
            this.ouvrir()
        })
        boutonHud(this.bouton)
        document.querySelector('.game')?.appendChild(this.bouton) ?? document.body.appendChild(this.bouton)
    }

    /**
     * « CV » : la fiche CV en un clic, depuis n'importe où (sous le bouton « ? », dans la colonne de droite).
     * Il marche aussi pendant l'écran d'intro : un recruteur pressé n'a pas à jouer.
     */
    setBoutonCV()
    {
        this.boutonCV = document.createElement('button')
        this.boutonCV.className = 'yani-aide-bouton yani-cv-bouton'
        this.boutonCV.setAttribute('aria-label', t({ fr: 'Mon CV', en: 'My CV' }))
        this.boutonCV.title = t({ fr: 'Mon CV', en: 'My CV' })
        this.boutonCV.innerHTML = '<span class="interieur"><span class="point">CV</span></span>'
        this.boutonCV.addEventListener('click', (event) =>
        {
            lacherSiPointeur(event)
            if(this.ouverte)
                this.fermer()
            window.dispatchEvent(new CustomEvent('yani:contenu', { detail: { piece: 'cv', cle: 'cv' } }))
        })
        boutonHud(this.boutonCV)
        document.querySelector('.game')?.appendChild(this.boutonCV) ?? document.body.appendChild(this.boutonCV)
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
            toucheSon(event)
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
                    fr: 'Neuf bâtiments, un par passion : livres, films, musique, dessins, sport, anime… Roule jusqu\'à l\'un d\'eux et entre. Mon CV est dans le grand livre ouvert, au centre de la place (le bouton « CV » en haut à droite l\'ouvre aussi), et mes projets sont dans l\'étang, juste après le passage voûté : on les pêche au bout du ponton. Il y a aussi un circuit chronométré au nord-est et un bowling au milieu de la boucle.',
                    en: 'Nine buildings, one per hobby: books, films, music, drawings, sport, anime… Drive up to one and walk in. My CV is in the big open book in the middle of the square (the "CV" button at the top right opens it too), and my projects are in the pond just past the archway: you fish them from the end of the pier. There is also a timed circuit to the north-east and a bowling lane inside the loop.',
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
        rendreFocus(this.retour)
        this.retour = null

        if(!this.vue)
        {
            this.vue = true
            localStorage.setItem('yaniAideVue', '1')
            setTimeout(() => this.game.pieton?.montrerIndice(document.documentElement.classList.contains('is-mode-touch')
                ? t({ fr: 'Astuce : la carte montre où sont les bâtiments', en: 'Tip: the map shows where the buildings are' })
                : t({ fr: 'Astuce : la carte (M) montre où sont les bâtiments', en: 'Tip: the map (M) shows where the buildings are' }), 5), 2500)
        }
    }
}
