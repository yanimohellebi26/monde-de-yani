import { Howler } from 'howler'
import { Game } from './Game.js'
import { t } from '../yani/langue.js'

export class Options
{
    constructor()
    {
        this.game = Game.getInstance()
        this.element = this.game.menu.items.get('options').contentElement

        this.setSound()
        this.setVolume()
        this.setJour()
        this.setQuality()
        this.setRespawn()
        this.setReset()
        this.setRenderer()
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

    // Yani : volume général (musique et sons), gardé d'une visite à l'autre
    setVolume()
    {
        const element = this.element.querySelector('.js-volume')
        if(!element)
            return
        let volume = 100
        try
        {
            const garde = Number(localStorage.getItem('yaniVolume'))
            if(localStorage.getItem('yaniVolume') !== null && garde >= 0 && garde <= 100)
                volume = garde
        }
        catch(e) {}
        const appliquer = () =>
        {
            Howler.volume(volume / 100)
            element.value = volume
            element.setAttribute('aria-valuetext', `${volume} %`)
            element.style.setProperty('--niveau', `${volume}%`)
        }
        appliquer()
        element.addEventListener('input', () =>
        {
            volume = Number(element.value)
            appliquer()
            try
            {
                localStorage.setItem('yaniVolume', String(volume))
            }
            catch(e) {}
        })
        // les flèches règlent le volume, elles ne pilotent pas la voiture
        element.addEventListener('keydown', (event) => event.stopPropagation())
    }

    // Yani : « Journée seulement » arrête le cycle du jour et de la nuit en pleine journée
    setJour()
    {
        const element = this.element.querySelector('.js-jour')
        if(!element)
            return
        const texte = element.querySelector('span')
        const cycle = this.game.dayCycles
        let actif = false
        try
        {
            actif = localStorage.getItem('yaniJour') === '1'
        }
        catch(e) {}
        const appliquer = (duree) =>
        {
            texte.textContent = actif ? t({ fr: 'Oui', en: 'On' }) : t({ fr: 'Non', en: 'Off' })
            element.setAttribute('aria-pressed', String(actif))
            // dans une salle, Salle.js règle déjà la lumière : il reprendra ce choix à la sortie
            if(this.game.salle?.batiment)
            {
                if(this.game.salle.cycleAvant)
                    this.game.salle.cycleAvant = actif ? { strength: 1, progress: 0.15 } : { strength: 0, progress: cycle.override.progress }
                return
            }
            if(actif)
                cycle.override.start({ progress: 0.15 }, duree)
            else if(cycle.override.strength > 0)
                cycle.override.end(duree)
        }
        appliquer(0)
        element.addEventListener('click', () =>
        {
            actif = !actif
            try
            {
                localStorage.setItem('yaniJour', actif ? '1' : '0')
            }
            catch(e) {}
            appliquer(2)
        })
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
            // Yani : WebGL est le rendu de secours normal, pas une erreur : pas de rouge
            element.classList.remove('is-success')

            const text = element.querySelector('span')
            text.textContent = 'WebGL'

            const tooltip = element.querySelector('.js-tooltip')
            tooltip.innerHTML = t({ fr: 'Ton navigateur <strong>ne gère pas</strong> WebGPU : le jeu tourne un peu moins vite', en: 'Your browser <strong>does not support</strong> WebGPU: the game runs a little slower' })
        }
    }
}
