import * as THREE from 'three/webgpu'
import { clamp } from 'three/src/math/MathUtils.js'
import { Game } from './Game.js'
import { t } from '../yani/langue.js'
import { boutonHud, lacherSiPointeur } from '../yani/focus.js'
import { Arrivees } from '../yani/Arrivees.js'
import layout from '../../blender/layout.json'

export class Map
{
    constructor()
    {
        this.game = Game.getInstance()

        this.initiated = false
        // arrivées à portée d'E (Yani) : prêtes avant la première ouverture de la carte
        this.arrivees = new Arrivees()
        this.modal = this.game.modals.items.get('map')
        this.element = this.modal.element.querySelector('.js-map-container')

        this.setTrigger()
        this.setInputs()

        this.modal.element.setAttribute('aria-label', t({ fr: 'Carte de l\'île', en: 'Island map' }))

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
        this.setConsigne()
        this.setLegende()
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
            { name: t({ fr: 'Place et CV', en: 'Square and CV' }), respawnName: 'landing', epingle: layout.place, offset: { x: 0, y: -0.02 } },
            { name: t({ fr: 'Bibliothèque', en: 'Library' }), respawnName: 'biblio', offset: { x: 0, y: -0.03 }, dessous: true },
            { name: t({ fr: 'Cinéma', en: 'Cinema' }), respawnName: 'cine', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Disquaire', en: 'Record shop' }), respawnName: 'disques', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Musée', en: 'Museum' }), respawnName: 'musee', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Salle de sport', en: 'Gym' }), respawnName: 'gym', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Bureau', en: 'Office' }), respawnName: 'bureau', offset: { x: 0, y: -0.03 }, dessous: true },
            { name: t({ fr: 'Écrits', en: 'Writing' }), respawnName: 'ecrits', offset: { x: 0, y: -0.03 } },
            { name: 'Anime & manga', respawnName: 'anime', offset: { x: 0, y: -0.03 } },
            { name: 'Arcade', respawnName: 'arcade', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Piste et <br>piscine', en: 'Track and <br>pool' }), respawnName: 'sport', offset: { x: 0, y: -0.03 } },
            { name: 'Circuit', respawnName: 'circuit', offset: { x: 0, y: -0.03 } },
            { name: 'Car-Foot', respawnName: 'carfoot', offset: { x: 0, y: -0.03 } },
            { name: 'Bowling', respawnName: 'bowling', offset: { x: 0, y: 0 }, dessous: true },
            { name: t({ fr: 'Pêche', en: 'Fishing' }), respawnName: 'peche', offset: { x: 0, y: -0.03 } },
            { name: t({ fr: 'Phare et <br>labo IA', en: 'Lighthouse <br>and AI lab' }), respawnName: 'phare', offset: { x: 0, y: -0.03 } },
        ]

        // Yani : le bowling n'a pas de point de réapparition dans placements.json ;
        // on en pose un à côté de la piste, voiture tournée vers les quilles
        this.ajouterBowling()

        this.locations.items = this.locations.items.filter((item) => this.game.respawns.getByName(item.respawnName))

        for(const item of this.locations.items)
        {
            const respawn = this.game.respawns.getByName(item.respawnName)
            // l'épingle se pose sur le bâtiment quand il existe (le point de réapparition est sur la route,
            // à côté) ; le clic emmène toujours au point de réapparition
            const batiment = this.game.world.batiments?.items.get(item.respawnName)
            // la place : l'épingle au milieu de l'esplanade (le départ est sur la route, au nord-ouest du livre du CV)
            const mapPosition = this.worldToMap(item.epingle ?? batiment?.centre ?? respawn.position)

            // un vrai bouton : nommé, atteint avec Tab, activé à Entrée ; le nom grossit au survol et au focus
            const element = document.createElement('button')
            element.type = 'button'
            element.classList.add('location')
            // <br> : le nom passe sur deux lignes sur téléphone (map.styl), pas dans le nom lu
            const nom = item.name.replace(/\s*<br>\s*/g, ' ')
            element.setAttribute('aria-label', t({ fr: `${nom} : y aller`, en: `${nom}: go there` }))
            element.innerHTML = /* html */`
                <span class="pin" aria-hidden="true"></span>
                <span class="name-container" aria-hidden="true">
                    <span class="name">${item.name}</span>
                </span>
            `
            // deux bâtiments voisins : l'étiquette de l'un passe sous son repère pour ne pas cacher l'autre
            if(item.dessous)
                element.classList.add('dessous')
            element.style.left = `${(mapPosition.x + item.offset.x)* 100}%`
            element.style.top = `${(mapPosition.y + item.offset.y)* 100}%`
            element.style.zIndex = Math.round(mapPosition.y * 1000)
            
            this.element.append(element)

            element.addEventListener('click', () =>
            {
                // Yani : au volant du Buggy IA, le pilote automatique y conduit par la route ; sinon on y est
                // téléporté, voiture posée sur le sol et tournée vers le lieu (sources/yani/Autopilote.js)
                const suivre = () => { this.game.view.focusPoint.isTracking = true }
                // (sprint 5) la téléportation pose la voiture devant la porte ou le point du lieu, à portée d'E
                // (sources/yani/Arrivees.js) ; l'ancienne pose reste en secours
                this.arrivees ??= new Arrivees()
                if(!this.game.autopilote?.versLieu(item.respawnName, nom) && !this.arrivees.teleporter(item.respawnName, suivre) && !this.game.autopilote?.teleporter(item.respawnName, suivre))
                    this.game.player.respawn(item.respawnName, suivre)
                this.game.modals.close()
            })
        }
    }

    setConsigne()
    {
        const consigne = document.createElement('p')
        consigne.className = 'consigne'
        consigne.setAttribute('aria-hidden', 'true')
        // le mode (tactile ou souris) se décide au premier geste : le texte suit
        const ecrire = () =>
        {
            const toucher = document.documentElement.classList.contains('is-mode-touch')
            consigne.textContent = toucher
                ? t({ fr: 'Touche un lieu pour t\'y rendre', en: 'Tap a place to go there' })
                : t({ fr: 'Clique sur un lieu pour t\'y rendre', en: 'Click a place to go there' })
        }
        ecrire()
        this.game.inputs.events.on('modeChange', ecrire)
        this.element.append(consigne)
    }

    /** Yani : la légende des étoiles dorées de la carte (scripts/carte.py en pose une sur chaque spot) */
    setLegende()
    {
        const legende = document.createElement('p')
        legende.className = 'legende'
        legende.innerHTML = /* html */`<span class="etoile" aria-hidden="true">★</span> ${t({ fr: 'Coin tranquille à découvrir', en: 'Quiet spot to discover' })}`
        this.element.append(legende)
    }

    ajouterBowling()
    {
        if(this.game.respawns.getByName('bowling'))
            return
        const zone = this.game.world.batiments?.items.get('bowling')
        if(!zone)
            return
        const centre = zone.model.position
        // la piste suit l'axe z (blender/layout.json, bowling) : la boule part vers z = −52, les quilles
        // sont vers z = −36. La voiture arrive derrière la boule, face aux quilles : il n'y a plus qu'à pousser.
        this.game.respawns.items.set('bowling', {
            name: 'bowling',
            position: new THREE.Vector3(centre.x, 4, centre.z - 15.5),
            rotation: - Math.PI * 0.5,
        })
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
                // déjà en cache : « load » peut être passé avant qu'on l'écoute
                if(this.texture.element.complete && this.texture.element.naturalWidth)
                    this.texture.element.classList.add('is-visible')
            }
        }
    }

    setTrigger()
    {
        const element = this.game.domElement.querySelector('.js-map-trigger')
        
        element.addEventListener('click', (event) =>
        {
            lacherSiPointeur(event)
            this.game.modals.open('map')
        })
        // Yani : Entrée et Espace ouvrent la carte sans passer au jeu ; Tab n'est plus bloqué
        boutonHud(element)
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