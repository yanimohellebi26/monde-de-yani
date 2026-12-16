import { Game } from './Game.js'
import { t } from '../yani/langue.js'

export class Options
{
    constructor()
    {
        this.game = Game.getInstance()
        this.element = this.game.menu.items.get('options').contentElement

        this.setSound()
        this.setQuality()
        this.setRespawn()
        this.setReset()
        this.setRenderer()
        this.setServer()
    }

    setSound()
    {
        const element = this.element.querySelector('.js-audio-toggle')

        element.addEventListener('click', this.game.audio.mute.toggle)

        // Yani : volume général, à côté du bouton (gardé dans le navigateur)
        const sons = this.game.sons
        const curseur = document.createElement('input')
        curseur.type = 'range'
        curseur.min = '0'
        curseur.max = '100'
        curseur.step = '5'
        curseur.value = String(Math.round(sons.volume * 100))
        curseur.className = 'yani-volume'
        curseur.setAttribute('aria-label', t({ fr: 'Volume', en: 'Volume' }))
        curseur.style.cssText = 'width: 110px; margin-left: 12px; vertical-align: middle; accent-color: #f2c14e; cursor: pointer;'
        curseur.addEventListener('input', () => sons.reglerVolume(Number(curseur.value) / 100))
        element.after(curseur)
    }

    setQuality()
    {
        const element = this.element.querySelector('.js-quality-toggle')
        const text = element.querySelector('span')
        text.textContent = this.game.quality.level === 0 ? t({ fr: 'Haute', en: 'High' }) : t({ fr: 'Basse', en: 'Low' })

        element.addEventListener('click', () =>
        {
            this.game.quality.choisie = true
            this.game.quality.changeLevel(this.game.quality.level === 0 ? 1 : 0)
        })

        this.game.quality.events.on('change', () =>
        {
            text.textContent = this.game.quality.level === 0 ? t({ fr: 'Haute', en: 'High' }) : t({ fr: 'Basse', en: 'Low' })
        })
    }

    setRespawn()
    {
        const element = this.element.querySelector('.js-respawn')

        element.addEventListener('click', () =>
        {
            this.game.player.respawn()
            this.game.menu.close()
        })
    }

    setReset()
    {
        const element = this.element.querySelector('.js-reset')

        element.addEventListener('click', () =>
        {
            this.game.reset()
            this.game.menu.close()
        })
    }

    setRenderer()
    {        
        if(this.game.rendering.renderer.backend.isWebGLBackend)
        {
            const element = this.element.querySelector('.js-renderer')
            element.classList.remove('is-success')
            element.classList.add('is-danger')

            const text = element.querySelector('span')
            text.textContent = 'WebGL'

            const tooltip = element.querySelector('.js-tooltip')
            tooltip.innerHTML = t({ fr: 'Ton navigateur <strong>ne gère pas</strong> WebGPU : le jeu tourne un peu moins vite', en: 'Your browser <strong>does not support</strong> WebGPU: the game runs a little slower' })
        }
    }

    setServer()
    {
        const element = this.element.querySelector('.js-server')
        const text = element.querySelector('span')
        const tooltip = element.querySelector('.js-tooltip')
        
        const update = (connected) =>
        {
            if(connected)
            {
                element.classList.add('is-success')
                element.classList.remove('is-danger')
                
                text.textContent = t({ fr: 'En ligne', en: 'Online' })

                tooltip.innerHTML = t({ fr: 'Connecté', en: 'Connected' })
            }
            else
            {
                element.classList.remove('is-success')
                element.classList.add('is-danger')
                text.textContent = t({ fr: 'Hors ligne', en: 'Offline' })

                tooltip.innerHTML = t({ fr: 'Pas de serveur', en: 'No server' })
            }
        }

        update(this.game.server.connected)

        this.game.server.events.on('connected', () =>
        {
            update(true)
        })
        this.game.server.events.on('disconnected', () =>
        {
            update(false)
        })
    }
}