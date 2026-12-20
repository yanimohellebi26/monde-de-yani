import { Game } from '../Game/Game.js'
import './camera.css'
import { t } from './langue.js'
import { boutonHud, lacherSiPointeur } from './focus.js'

/**
 * Bouton « Caméra » (sprint 7) : en voiture, sur ordinateur, une tuile de la colonne de droite (sous « CV »)
 * qui nomme la caméra en cours ; un clic passe à la suivante, comme V ou Select. Au téléphone, c'est le bouton
 * rond « Vue » des commandes tactiles qui fait le même travail (Tactile.js).
 */

const ICONE = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" d="M3 8.5A1.5 1.5 0 0 1 4.5 7h2.2l1.5-2h7.6l1.5 2h2.2A1.5 1.5 0 0 1 21 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5z"/><circle cx="12" cy="12.8" r="3.6" fill="none" stroke="currentColor" stroke-width="2"/></svg>'

export class CameraBouton
{
    constructor()
    {
        this.game = Game.getInstance()
        this.visible = false

        this.element = document.createElement('button')
        this.element.className = 'yani-camera-bouton'
        this.element.innerHTML = `<span class="interieur">${ICONE}<span class="nom"></span><kbd class="touche">V</kbd></span>`
        this.elNom = this.element.querySelector('.nom')
        this.elTouche = this.element.querySelector('.touche')
        this.element.addEventListener('click', (event) =>
        {
            lacherSiPointeur(event)
            const view = this.game.view
            if(view?.peutPoursuivre?.())
                view.changerVueVoiture()
        })
        boutonHud(this.element)
        this.monte = false

        this.game.ticker.events.on('tick', () => this.update(), 12)
    }

    majTexte()
    {
        const view = this.game.view
        if(!view?.tps)
            return
        const nom = view.nomCamera(false)
        const manette = this.game.inputs.mode === this.game.inputs.constructor.MODE_GAMEPAD
        const touche = manette ? 'Select' : 'V'
        const cle = nom + touche
        if(this.cle === cle)
            return
        this.cle = cle
        this.elNom.textContent = nom
        this.elTouche.textContent = touche
        const aide = t({ fr: `Caméra : ${nom}. Changer de caméra (${touche})`, en: `Camera: ${nom}. Switch camera (${touche})` })
        this.element.setAttribute('aria-label', aide)
        this.element.title = aide
    }

    update()
    {
        const game = this.game
        if(!this.monte)
        {
            const parent = document.querySelector('.game')
            if(!parent)
                return
            parent.appendChild(this.element)
            this.monte = true
        }
        const tactile = game.inputs.mode === game.inputs.constructor.MODE_TOUCH
        const visible = !tactile && !!game.view?.peutPoursuivre?.() && (game.inputs.filters.has('wandering') || game.inputs.filters.has('racing'))
        if(visible)
            this.majTexte()
        if(visible === this.visible)
            return
        this.visible = visible
        this.element.classList.toggle('visible', visible)
        if(!visible && document.activeElement === this.element)
            this.element.blur()
    }
}
