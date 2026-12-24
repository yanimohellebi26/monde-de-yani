import * as THREE from 'three/webgpu'

import { Debug } from './Debug.js'
import { Inputs } from './Inputs/Inputs.js'
import { Physics } from './Physics/Physics.js'
import { Rendering } from './Rendering.js'
import { ResourcesLoader } from './ResourcesLoader.js'
import { Ticker } from './Ticker.js'
import { Time } from './Time.js'
import { Player } from './Player.js'
import { Pieton } from '../yani/Pieton.js'
import { Panneau } from '../yani/Panneau.js'
import { Piste } from '../yani/Piste.js'
import { Circuit } from '../yani/Circuit.js'
import { Bowling } from '../yani/Bowling.js'
import { CarFoot } from '../yani/CarFoot.js'
import { Peche } from '../yani/Peche.js'
import { Accessibilite } from '../yani/Accessibilite.js'
import { FeteLumieres } from '../yani/FeteLumieres.js'
import { Aide } from '../yani/Aide.js'
import { Salle } from '../yani/Salle.js'
import { Fluidite } from '../yani/Fluidite.js'
import { Halos } from '../yani/Halos.js'
import { Archipel } from '../yani/Archipel.js'
import { Biomes } from '../yani/Biomes.js'
import { Garage } from '../yani/Garage.js'
import { Degommables } from '../yani/Degommables.js'
import { Autopilote } from '../yani/Autopilote.js'
import { Conduite } from '../yani/Conduite.js'
import { Effets } from '../yani/Effets.js'
import { Passeport } from '../yani/Passeport.js'
import { Visite } from '../yani/Visite.js'
import { Place } from '../yani/Place.js'
import { Passants } from '../yani/Passants.js'
import { View } from './View.js'
import { Viewport } from './Viewport.js'
import { World } from './World/World.js'
import { Tracks } from './Tracks.js'
// import { Monitoring } from './Monitoring.js'
import { Lighting } from './Ligthing.js'
import { Materials } from './Materials.js'
import { Objects } from './Objects.js'
import { Fog } from './Fog.js'
import { DayCycles } from './Cycles/DayCycles.js'
import { Weather } from './Weather.js'
import { Noises } from './Noises.js'
import { Wind } from './Wind.js'
import { Terrain } from './Terrain.js'
import { Explosions } from './Explosions.js'
import { YearCycles } from './Cycles/YearCycles.js'
import { Server } from './Server.js'
import { Modals } from './Modals.js'
import { PhysicsVehicle } from './Physics/PhysicsVehicle.js'
import { PhysicsWireframe } from './Physics/PhysicsWireframe.js'
import { Zones } from './Zones.js'
import { Overlay } from './Overlay.js'
import { Tornado } from './Tornado.js'
import { InteractivePoints } from './InteractivePoints.js'
import { Respawns } from './Respawns.js'
import { Audio } from './Audio.js'
import { ClosingManager } from './ClosingManager.js'
import { RayCursor } from './RayCursor.js'
import { Water } from './Water.js'
import { Reveal } from './Reveal.js'
import { KonamiCode } from './KonamiCode.js'
import { Achievements } from './Achievements.js'
import { Notifications } from './Notifications.js'
import { Quality } from './Quality.js'
import { Menu } from './Menu.js'
import { Title } from './Title.js'
import { PreRenderer } from './PreRenderer.js'
import { Options } from './Options.js'
import gsap from 'gsap'
import { Map } from './Map.js'
import { t } from '../yani/langue.js'

export class Game
{
    static getInstance()
    {
        return Game.instance
    }

    constructor()
    {
        // Singleton
        if(Game.instance)
            return Game.instance

        Game.instance = this

        // Yani : une erreur au démarrage (fichier introuvable après plusieurs essais, réseau coupé)
        // ne laisse plus la barre de chargement figée sans rien dire
        this.init().catch((erreur) => this.erreurChargement(erreur))
    }

    erreurChargement(erreur)
    {
        console.error('Démarrage > le jeu n\'a pas pu se charger', erreur)
        if(document.querySelector('.yani-erreur'))
            return

        const boite = document.createElement('div')
        boite.className = 'yani-erreur'
        boite.setAttribute('role', 'alert')
        boite.style.cssText = 'position: fixed; inset: 0; z-index: 1000; display: grid; place-items: center; padding: 24px; background: rgba(8, 14, 32, 0.86); color: #f4f1e8; font: 500 17px/1.5 Nunito, system-ui, sans-serif; text-align: center;'
        const carte = document.createElement('div')
        carte.style.cssText = 'max-width: 420px; display: grid; gap: 14px; justify-items: center;'
        const titre = document.createElement('strong')
        titre.style.cssText = 'font-size: 21px;'
        titre.textContent = t({ fr: 'Le jeu n\'a pas pu se charger', en: 'The game could not load' })
        const texte = document.createElement('p')
        texte.style.margin = '0'
        texte.textContent = t({ fr: 'Un fichier n\'est pas arrivé, sans doute à cause du réseau. Vérifie ta connexion, puis recharge la page.', en: 'A file did not come through, probably because of the network. Check your connection, then reload the page.' })
        const detail = document.createElement('small')
        detail.style.cssText = 'opacity: 0.6; word-break: break-all;'
        detail.textContent = erreur?.fichier ?? erreur?.message ?? ''
        const bouton = document.createElement('button')
        bouton.type = 'button'
        bouton.textContent = t({ fr: 'Recharger', en: 'Reload' })
        bouton.style.cssText = 'padding: 10px 22px; border: 0; border-radius: 999px; background: #f2c14e; color: #0d1730; font: inherit; font-weight: 700; cursor: pointer;'
        bouton.addEventListener('click', () => location.reload())
        carte.append(titre, texte, detail, bouton)
        boite.append(carte)
        document.body.append(boite)
        bouton.focus()
    }

    async init()
    {
        // Setup
        this.domElement = document.querySelector('.game')
        this.canvasElement = this.domElement.querySelector('.js-canvas')
        document.documentElement.classList.add('is-started')

        // First batch for intro
        this.scene = new THREE.Scene()
        await Debug.preparer()
        this.debug = new Debug()
        this.resourcesLoader = new ResourcesLoader()
        this.quality = new Quality()
        this.server = new Server()
        this.ticker = new Ticker()
        this.time = new Time()
        this.dayCycles = new DayCycles()
        this.yearCycles = new YearCycles()
        this.inputs = new Inputs([], [ 'intro' ])
        this.audio = new Audio()
        this.sons = this.audio.sons
        this.notifications = new Notifications()
        this.rayCursor = new RayCursor()
        this.viewport = new Viewport(this.domElement)
        this.modals = new Modals()
        this.menu = new Menu()
        this.rendering = new Rendering()
        await this.rendering.setRenderer()

        const compressed = !!import.meta.env.VITE_COMPRESSED
        const compressedModelSuffix = compressed ? '-compressed' : ''
        const compressedTextureFormat = compressed ? 'textureKtx' : 'texture'
        const compressedTextureExtension = compressed ? 'ktx' : 'png'

        // Yani : l'empreinte change à chaque nouvelle version des modèles (vite.config.js)
        const cb = `?cb=${__EMPREINTE__}`
        this.resources = await this.resourcesLoader.load([
            [ 'behindTheSceneStarsTexture', `behindTheScene/stars.${compressedTextureExtension}${cb}`,      compressedTextureFormat, (resource) => { resource.colorSpace = THREE.SRGBColorSpace; resource.minFilter = THREE.NearestFilter; resource.magFilter = THREE.NearestFilter; resource.generateMipmaps = false; resource.wrapS = THREE.RepeatWrapping; resource.wrapT = THREE.RepeatWrapping; } ],
            [ 'soundTexture',               `intro/sound.${compressedTextureExtension}${cb}`,               compressedTextureFormat, (resource) => { resource.minFilter = THREE.LinearFilter; resource.magFilter = THREE.LinearFilter; resource.generateMipmaps = false; resource.repeat.x = 0.5; } ],
            [ 'paletteTexture',             `palette.${compressedTextureExtension}${cb}`,                   compressedTextureFormat, (resource) => { resource.minFilter = THREE.NearestFilter; resource.magFilter = THREE.NearestFilter; resource.generateMipmaps = false; resource.colorSpace = THREE.SRGBColorSpace; } ],
            // palette de l'île de Yani (blender/lib.py)
            [ 'yaniPaletteTexture',         `yani/palette.png${cb}`,                                         'texture', (resource) => { resource.minFilter = THREE.NearestFilter; resource.magFilter = THREE.NearestFilter; resource.generateMipmaps = false; resource.colorSpace = THREE.SRGBColorSpace; } ],

        ])
        this.options = new Options()
        this.respawns = new Respawns(import.meta.env.VITE_PLAYER_SPAWN || 'landing')
        this.view = new View()
        this.rendering.setPostprocessing()
        this.rendering.start()
        this.reveal = new Reveal()
        this.noises = new Noises()
        this.weather = new Weather()
        this.wind = new Wind()
        this.tracks = new Tracks()
        this.lighting = new Lighting()
        this.fog = new Fog()
        this.water = new Water()
        this.halos = new Halos()
        this.fete = new FeteLumieres()
        this.materials = new Materials()
        this.objects = new Objects()
        this.explosions = new Explosions()
        this.world = new World()

        // Load and init RAPIER
        const rapierPromise = import('@dimforge/rapier3d')

        // Load rest of resources
        const resourcesPromise = this.resourcesLoader.load(
            [
                // Yani : le champ de distance du feuillage en PNG (11 ko) avec mipmaps et filtrage linéaire, compression ou
            // non : en « nearest » sans mipmaps, les bords des feuilles crénelaient et scintillaient de loin
            [ 'foliageTexture',                        `foliage/foliageSDF.png${cb}`,                                                       'texture', (resource) => { resource.minFilter = THREE.LinearMipmapLinearFilter; resource.magFilter = THREE.LinearFilter; resource.generateMipmaps = true; } ],
                [ 'bushesReferences',                      `bushes/bushesReferences${compressedModelSuffix}.glb${cb}`,                           'gltf' ],
                [ 'vehicle',                               `yani/voiture-draco.glb${cb}`,                                   'gltf' ],
                [ 'flowersReferencesModel',                `flowers/flowersReferences${compressedModelSuffix}.glb${cb}`,                         'gltf' ],
                [ 'bricksModel',                           `bricks/bricks${compressedModelSuffix}.glb${cb}`,                                     'gltf' ],
                [ 'fencesModel',                           `fences/fences${compressedModelSuffix}.glb${cb}`,                                     'gltf' ],
                [ 'benchesModel',                          `benches/benches${compressedModelSuffix}.glb${cb}`,                                   'gltf' ],
                [ 'explosiveCratesModel',                  `explosiveCrates/explosiveCrates${compressedModelSuffix}.glb${cb}`,                   'gltf' ],
                [ 'lanternsModel',                         `lanterns/lanterns${compressedModelSuffix}.glb${cb}`,                                 'gltf' ],
                [ 'terrainTexture',                        `terrain/terrain.${compressedTextureExtension}${cb}`,                                 compressedTextureFormat, (resource) => { resource.flipY = false; } ],
                [ 'terrainModel',                          `terrain/terrain${compressedModelSuffix}.glb${cb}`,                                   'gltf' ],
                // Yani : relief et couleurs des biomes (scripts/terrain.py)
                [ 'reliefTexture',                         `terrain/relief.png${cb}`,                                                           'texture', (resource) => { resource.flipY = false; resource.minFilter = THREE.LinearFilter; resource.magFilter = THREE.LinearFilter; resource.generateMipmaps = false; } ],
                [ 'biomesTexture',                         `terrain/biomes.webp${cb}`,                                                           'texture', (resource) => { resource.flipY = false; resource.colorSpace = THREE.SRGBColorSpace; resource.minFilter = THREE.LinearFilter; resource.magFilter = THREE.LinearFilter; resource.generateMipmaps = false; } ],
                [ 'floorSlabsTexture',                     `floor/slabs.${compressedTextureExtension}${cb}`,                                   compressedTextureFormat, (resource) => { resource.wrapS = THREE.RepeatWrapping; resource.wrapT = THREE.RepeatWrapping; resource.minFilter = THREE.LinearFilter; resource.magFilter = THREE.LinearFilter; resource.generateMipmaps = false } ],
                [ 'birchTreesVisualModel',                 `birchTrees/birchTreesVisual${compressedModelSuffix}.glb${cb}`,                       'gltf' ],
                [ 'birchTreesReferencesModel',             `birchTrees/birchTreesReferences${compressedModelSuffix}.glb${cb}`,                   'gltf' ],
                [ 'oakTreesVisualModel',                   `oakTrees/oakTreesVisual${compressedModelSuffix}.glb${cb}`,                           'gltf' ],
                [ 'oakTreesReferencesModel',               `oakTrees/oakTreesReferences${compressedModelSuffix}.glb${cb}`,                                               'gltf' ],
                [ 'cherryTreesVisualModel',                `cherryTrees/cherryTreesVisual${compressedModelSuffix}.glb${cb}`,                     'gltf' ],
                [ 'cherryTreesReferencesModel',            `cherryTrees/cherryTreesReferences${compressedModelSuffix}.glb${cb}`,                 'gltf' ],
                [ 'yaniBatiments',                         `yani/batiments-draco.glb${cb}`,                                                          'gltf' ],
                [ 'yaniDecor',                             `yani/decor-draco.glb${cb}`,                                                              'gltf' ],
                [ 'yaniBellecour',                         `yani/bellecour-draco.glb${cb}`,                                                         'gltf' ],
                [ 'yaniBiomes',                            `yani/biomes-draco.glb${cb}`,                                                             'gltf' ],
                [ 'yaniPerso',                             `yani/perso-draco.glb${cb}`,                                                              'gltf' ],
                [ 'poleLightsModel',                       `poleLights/poleLights${compressedModelSuffix}.glb${cb}`,                             'gltf' ],
                [ 'tornadoPathReferencesModel',            `tornado/tornadoPathReferences${compressedModelSuffix}.glb${cb}`,                     'gltf' ],
                [ 'overlayPatternTexture',                 `overlay/overlayPattern.${compressedTextureExtension}${cb}`,                          compressedTextureFormat, (resource) => { resource.wrapS = THREE.RepeatWrapping; resource.wrapT = THREE.RepeatWrapping; resource.magFilter = THREE.NearestFilter; resource.minFilter = THREE.NearestFilter; resource.generateMipmaps = false } ],
                [ 'interactivePointsKeyIconCrossTexture',  `interactivePoints/interactivePointsKeyIconCross.${compressedTextureExtension}${cb}`, compressedTextureFormat, (resource) => { resource.minFilter = THREE.NearestFilter; resource.magFilter = THREE.NearestFilter; resource.generateMipmaps = false } ],
                [ 'interactivePointsKeyIconEnterTexture',  `interactivePoints/interactivePointsKeyIconEnter.${compressedTextureExtension}${cb}`, compressedTextureFormat, (resource) => { resource.minFilter = THREE.NearestFilter; resource.magFilter = THREE.NearestFilter; resource.generateMipmaps = false } ],
                [ 'interactivePointsKeyIconATexture',      `interactivePoints/interactivePointsKeyIconA.${compressedTextureExtension}${cb}`,     compressedTextureFormat, (resource) => { resource.minFilter = THREE.NearestFilter; resource.magFilter = THREE.NearestFilter; resource.generateMipmaps = false } ],
            ],
            (toLoad, total) =>
            {
                this.world.intro.updateProgress(1 - toLoad / total)
            }
        )

        const [ newResources, RAPIER ] = await Promise.all([ resourcesPromise, rapierPromise ])
        this.RAPIER = RAPIER
        this.resources = { ...newResources, ...this.resources }

        this.terrain = new Terrain()
        this.physics = new Physics()
        this.wireframe = new PhysicsWireframe()
        this.physicalVehicle = new PhysicsVehicle()
        this.zones = new Zones()
        this.player = new Player()
        this.pieton = new Pieton()
        this.panneau = new Panneau()
        this.piste = new Piste()
        this.circuit = new Circuit()
        this.bowling = new Bowling()
        this.carfoot = new CarFoot()
        this.peche = new Peche()
        this.aide = new Aide()
        this.accessibilite = new Accessibilite()
        this.salle = new Salle()
        this.fluidite = new Fluidite()
        this.closingManager = new ClosingManager()
        this.interactivePoints = new InteractivePoints()
        this.konamiCode = new KonamiCode()
        this.achievements = new Achievements()
        this.tornado = new Tornado()
        this.map = new Map()
        this.title = new Title()
        // this.monitoring = new Monitoring()
        this.world.step(1)
        this.archipel = new Archipel()
        // passeport de Lyon : un tampon par bâtiment visité ; à dix, la porte du phare s'ouvre
        this.passeport = new Passeport()
        this.biomes = new Biomes()
        this.garage = new Garage()
        this.degommables = new Degommables()
        // effets rendus dans Blender (sprint 4) : lueurs, fumée, onde, confettis, feuilles
        this.effets = new Effets()
        // place centrale : sol en stabilisé, pigeons, feuilles de platane (sprint 6)
        this.place = new Place()
        // les passants arrivent après le premier affichage : le chargement n'attend pas leur modèle
        this.resourcesLoader.load([ [ 'passants', `yani/passants-draco.glb${cb}`, 'gltf' ] ])
            .then((r) => { this.passants = new Passants(r.passants) })
            .catch((e) => console.warn('Passants > modèle introuvable', e))
        this.autopilote = new Autopilote()
        this.conduite = new Conduite()
        this.overlay = new Overlay()
        this.visite = new Visite()

        // Pre-render if quality high
        if(this.quality.level === 0 && this.rendering.renderer.backend.isWebGPUBackend)
            PreRenderer.render()

        this.ticker.wait(3, () =>
        {
            this.reveal.updateStep(0)
        })

        // Debug achievement
        if(this.debug.active)
        {
            this.achievements.setProgress('debug', 1)
        }
    }

    reset()
    {
        // Interactive buttons
        this.inputs.interactiveButtons.clearItems()

        // Player respawn
        this.player.respawn(null, () =>
        {
            // Objects reset
            this.objects.resetAll()

            // Explosive crates
            if(this.world.explosiveCrates)
                this.world.explosiveCrates.reset()

            // Bowling
            if(this.world.areas.bowling)
                this.world.areas.bowling.restart()
            this.bowling?.relever?.()

            // Cookie
            if(this.world.areas.cookie)
                this.world.areas.cookie.cookies.instancedGroup.needsUpdate = true

            // Toilet
            if(this.world.areas.toilet)
                this.world.areas.toilet.cabin.down = false

            // Social
            if(this.world.areas.social)
            {
                this.world.areas.social.statue.down = false
                this.world.areas.social.fans.instancedGroup.needsUpdate = true
            }
            
            // Benches
            if(this.world.benches)
                this.world.benches.instancedGroup.needsUpdate = true
            
            // Fences
            if(this.world.fences)
                this.world.fences.instancedGroup.needsUpdate = true
            
            // Bricks
            if(this.world.bricks)
                this.world.bricks.instancedGroup.needsUpdate = true
            
            // Lanterns
            if(this.world.lanterns)
                this.world.lanterns.instancedGroup.needsUpdate = true

            // Achievement
            gsap.delayedCall(2, () =>
            {
                this.achievements.setProgress('reset', 1)
            })
        })
    }
}

