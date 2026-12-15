import { clamp } from 'three/src/math/MathUtils.js'
import { Game } from './Game.js'
import { t } from '../yani/langue.js'

export class Map
{
    constructor()
    {
        this.game = Game.getInstance()

        this.initiated = false
        this.modal = this.game.modals.items.get('map')
        this.element = this.modal.element.querySelector('.js-map-container')

        this.setTrigger()
        this.setInputs()

        this.modal.events.on('open', () =>
        {
            if(!this.initiated)
                this.init()

            this.texture.update()
        })
    }

    init()
    {
        this.initiated = true
        
        this.setLocations()
        this.setPlayer()
        this.setTexture()

        this.game.ticker.events.on('tick', () =>
        {
            this.update()
        }, 14)
    }

    setLocations()
    {
        this.locations = {}
        this.locations.items = [
            { name: t({ fr: 'Place', en: 'Square' }), respawnName: 'landing', offset: { x: 0, y: -0.02 } },
            { name: t({ fr: 'Bibliothèque', en: 'Library' }), respawnName: 'biblio', offset: { x: 0, y: -0.03 }, dessous: true },
            { name: t({ fr: 'Cinéma', en: 'Cinema' }), respawnName: 'cine', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Disquaire', en: 'Record shop' }), respawnName: 'disques', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Musée', en: 'Museum' }), respawnName: 'musee', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Salle de sport', en: 'Gym' }), respawnName: 'gym', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Bureau', en: 'Office' }), respawnName: 'bureau', offset: { x: 0, y: -0.03 }, dessous: true },
            { name: t({ fr: 'Écrits', en: 'Writing' }), respawnName: 'ecrits', offset: { x: 0, y: -0.03 } },
            { name: 'Anime & manga', respawnName: 'anime', offset: { x: 0, y: -0.03 } },
            { name: 'Arcade', respawnName: 'arcade', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Piste et piscine', en: 'Track and pool' }), respawnName: 'sport', offset: { x: 0, y: -0.03 } },
            { name: 'Circuit', respawnName: 'circuit', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Pêche', en: 'Fishing' }), respawnName: 'peche', offset: { x: 0, y: -0.03 } },
        ].filter((item) => this.game.respawns.getByName(item.respawnName))

        for(const item of this.locations.items)
        {
            const respawn = this.game.respawns.getByName(item.respawnName)
            const mapPosition = this.worldToMap(respawn.position)

            // HTML
            const html = /* html */`
                <div class="pin"></div>
                <div class="name-container">
                    <div class="name">${item.name}</div>
                </div>
            `

            const element = document.createElement('div')
            element.classList.add('location')
            // deux bâtiments voisins : l'étiquette de l'un passe sous son repère pour ne pas cacher l'autre
            if(item.dessous)
                element.classList.add('dessous')
            element.innerHTML = html
            element.style.left = `${(mapPosition.x + item.offset.x)* 100}%`
            element.style.top = `${(mapPosition.y + item.offset.y)* 100}%`
            element.style.zIndex = Math.round(mapPosition.y * 1000)
            
            this.element.append(element)

            element.addEventListener('click', () =>
            {
                this.game.player.respawn(item.respawnName, () =>
                {
                    this.game.view.focusPoint.isTracking = true
                })
                this.game.modals.close()
            })
        }
    }
    
    setPlayer()
    {
        this.player = {}
        this.player.element = this.element.querySelector('.js-player')
        this.player.roundedPosition = { x: 0, y: 0 }
    }
    
    setTexture()
    {
        this.texture = {}
        this.texture.element = this.element.querySelector('.js-texture')
        this.texture.previousUrl = null

        this.texture.element.addEventListener('load', () =>
        {
            this.texture.element.classList.add('is-visible')
        })
        
        this.texture.update = () =>
        {
            const url = (this.game.dayCycles.intervalEvents.get('night').inInterval ? 'yani/carte/carte-nuit.webp' : 'yani/carte/carte-jour.webp') + `?cb=${__EMPREINTE__}`

            if(url !== this.texture.previousUrl)
            {
                this.texture.element.classList.remove('is-visible')
                this.texture.previousUrl = url
                this.texture.element.src = url
            }
        }
    }

    setTrigger()
    {
        const element = this.game.domElement.querySelector('.js-map-trigger')
        
        element.addEventListener('click', (event) =>
        {
            this.game.modals.open('map')
        })
        element.addEventListener('keydown', (event) =>
        {
            event.preventDefault()
        })
    }

    setInputs()
    {
        // Inputs keyboard
        this.game.inputs.addActions([
            { name: 'map', categories: [ 'modal', 'menu', 'wandering' ], keys: [ 'Keyboard.m', 'Keyboard.KeyM' ] },
        ])
        this.game.inputs.events.on('map', (action) =>
        {
            if(action.active)
            {
                if(!this.modal.isOpen)
                    this.game.modals.open('map')
                else
                    this.game.modals.close()
            }
        })
    }

    worldToMap(coordinates)
    {
        let x = coordinates.x
        let y = typeof coordinates.z !== 'undefined' ? coordinates.z : coordinates.y

        x /= this.game.terrain.size
        y /= this.game.terrain.size

        x += 0.5
        y += 0.5

        x = clamp(x, 0, 1)
        y = clamp(y, 0, 1)

        return { x, y }
    }

    update()
    {
        if(!this.modal.isOpen)
            return

        const playerRoundedX = Math.round(this.game.player.position.x)
        const playerRoundedY = Math.round(this.game.player.position.z)

        if(playerRoundedX !== this.player.roundedPosition.x || playerRoundedY !== this.player.roundedPosition.y)
        {
            this.player.roundedPosition.x = playerRoundedX
            this.player.roundedPosition.y = playerRoundedY

            const playerCoordinates = this.worldToMap(this.player.roundedPosition)
            const x = Math.round(playerCoordinates.x * 1000) / 10
            const y = Math.round(playerCoordinates.y * 1000) / 10

            this.player.element.style.left = `${x}%`
            this.player.element.style.top = `${y}%`
            this.player.element.style.transform = `rotate(${-this.game.physicalVehicle.yRotation}rad)`
        }
    }
}