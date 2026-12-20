import * as THREE from 'three/webgpu'
import CameraControls from 'camera-controls'
import { Game } from './Game.js'
import { clamp, lerp, remap, smoothstep } from './utilities/maths.js'
import { mix, uniform, vec4, Fn, positionGeometry, attribute } from 'three/tsl'
import gsap from 'gsap'
import { Pointer } from './Inputs/Pointer.js'
import { Inputs } from './Inputs/Inputs.js'
import { alea } from 'seedrandom'
import { t } from '../yani/langue.js'
import { Transparence } from '../yani/Transparence.js'
import { LineGeometry } from 'three/examples/jsm/lines/LineGeometry.js'
import { Line2 } from 'three/examples/jsm/lines/webgpu/Line2.js'

CameraControls.install( { THREE: THREE } )

const rng = new alea('speedLines')

export class View
{
    static MODE_DEFAULT = 1
    static MODE_FREE = 2

    constructor(idealRatio = 1920 / 1080)
    {
        this.game = Game.getInstance()
        
        this.mode = View.MODE_DEFAULT
        this.position = new THREE.Vector3()
        this.delta = new THREE.Vector3()
        this.idealRatio = idealRatio
        this.ratioOverflow = Math.max(1, this.idealRatio / this.game.viewport.ratio) - 1

        if(this.game.debug.active)
        {
            this.debugPanel = this.game.debug.panel.addFolder({
                title: '🎥 View',
                expanded: false,
            })

            this.debugPanel.addBinding(
                this,
                'mode',
                {
                    options:
                    {
                        default: View.MODE_DEFAULT,
                        free: View.MODE_FREE,
                    }
                }
            ).on('change', () => 
            {
                this.setMode(this.mode)
            })
        }

        this.setFocusPoint()
        this.setZoom()
        this.setSpherical()
        this.setDepart()
        this.setRoll()
        this.setCameras()
        this.setOptimalArea()
        this.setFree()
        this.setCinematic()
        this.setSpeedLines()
        this.setMapControls()
        this.setOrbite()
        this.setTroisieme()
        // le décor sans collision entre la caméra basse et le joueur s'écarte en trame (MeshDefaultMaterial)
        this.transparence = new Transparence()

        // Yani : la distance de la caméra dépend du mode d'entrée (souris ou tactile) : la zone
        // couverte par l'herbe, le sol et les ombres se recalcule quand il change
        this.game.inputs.events.on('modeChange', () =>
        {
            this.optimalArea.needsUpdate = true
            this.optimalArea.update()
            this.game.viewport.events.trigger('throttleChange')
        })

        this.game.ticker.events.on('tick', () =>
        {
            this.update()
        }, 7)

        this.update()

        this.game.viewport.events.on('change', () =>
        {
            this.resize()
        })

        this.game.viewport.events.on('throttleChange', () =>
        {
            this.throttleResize()
        }, 1)

        // Toggle
        if(this.game.debug.active)
        {
            this.game.inputs.addActions([
                { name: 'viewToggle', categories: [], keys: [ 'Keyboard.KeyV' ] }
            ])

            this.game.inputs.events.on('viewToggle', (action) =>
            {
                if(action.active)
                {
                    this.toggleMode()
                }
            })
        }
    }

    toggleMode()
    {
        this.setMode(this.mode === View.MODE_FREE ? View.MODE_DEFAULT : View.MODE_FREE)
    }

    setMode(mode)
    {
        this.mode = mode

        this.focusPoint.smoothedPosition.copy(this.focusPoint.position)

        this.freeMode.enabled = this.mode === View.MODE_FREE
        this.freeMode.setTarget(this.focusPoint.position.x, this.focusPoint.position.y, this.focusPoint.position.z)
        this.freeMode.setPosition(this.camera.position.x, this.camera.position.y, this.camera.position.z)
    }

    setFocusPoint()
    {
        const defaultRespawn = this.game.respawns.getDefault()
        
        this.focusPoint = {}
        this.focusPoint.trackedPosition = new THREE.Vector3(defaultRespawn.position.x, 0, defaultRespawn.position.z)
        this.focusPoint.isTracking = true
        this.focusPoint.position = this.focusPoint.trackedPosition.clone()
        this.focusPoint.smoothedPosition = this.focusPoint.trackedPosition.clone()
        this.focusPoint.isEased = true
        this.focusPoint.easing = 1
        this.focusPoint.magnet = {}
        this.focusPoint.magnet.active = true
        this.focusPoint.magnet.multiplier = 0.25

        const focusActionsNames = [
            'forward',
            'right',
            'backward',
            'left',
            'boost',
            'brake',
            'respawn',
            'suspensions',
            'suspensionsFront',
            'suspensionsBack',
            'suspensionsRight',
            'suspensionsLeft',
            'suspensionsFrontLeft',
            'suspensionsFrontRight',
            'suspensionsBackRight',
            'suspensionsBackLeft',
            'interact',
            'whisper'
        ]
        this.game.inputs.events.on('actionStart', (action) =>
        {
            if(focusActionsNames.indexOf(action.name) !== -1)
                this.focusPoint.isTracking = true
        })

        this.focusPoint.helper = new THREE.Mesh(new THREE.SphereGeometry(0.5, 32, 32), new THREE.MeshBasicNodeMaterial({ color: new THREE.Color('orange').multiplyScalar(4), wireframe: false }))
        this.focusPoint.helper.visible = false
        this.focusPoint.helper.userData.preventPreRender = true
        this.game.scene.add(this.focusPoint.helper)

        if(this.game.debug.active)
        {
            const zoomDebugPanel = this.debugPanel.addFolder({
                title: 'Magnet',
                expanded: true,
            })
            zoomDebugPanel.addBinding(this.focusPoint.magnet, 'multiplier', { min: 0, max: 1, step: 0.0001 })
        }
    }

    setOptimalArea()
    {
        this.optimalArea = {}
        this.optimalArea.needsUpdate = true
        this.optimalArea.position = new THREE.Vector3()
        this.optimalArea.basePosition = new THREE.Vector3()
        this.optimalArea.nearPosition = new THREE.Vector3()
        this.optimalArea.farPosition = new THREE.Vector3()
        this.optimalArea.nearDistance = null
        this.optimalArea.farDistance = null
        this.optimalArea.radius = 0
        this.optimalArea.raycaster = new THREE.Raycaster()
        this.optimalArea.quad2 = [
            { base: new THREE.Vector2(), offseted: new THREE.Vector2(), helper: null },
            { base: new THREE.Vector2(), offseted: new THREE.Vector2(), helper: null },
            { base: new THREE.Vector2(), offseted: new THREE.Vector2(), helper: null },
            { base: new THREE.Vector2(), offseted: new THREE.Vector2(), helper: null },
        ]

        this.optimalArea.floorPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0)

        // // Helper
        // this.optimalArea.quad2Helper = {}

        // const geometry = new LineGeometry()
        // geometry.setPositions([
        //     0, 0, 0,
        //     0, 0, 0,
        //     0, 0, 0,
        //     0, 0, 0
        // ])

        // const material = new THREE.Line2NodeMaterial({
        //     color: new THREE.Color('orange').multiplyScalar(4),
        //     linewidth: 10
        // })

        // this.optimalArea.quad2Helper = new Line2(geometry, material)
        // this.optimalArea.quad2Helper.computeLineDistances()
        // this.game.scene.add(this.optimalArea.quad2Helper)

        this.optimalArea.update = () =>
        {
            // Save state
            const savedPosition = this.defaultCamera.position.clone()
            const savedQuaternion = this.defaultCamera.quaternion.clone()

            // Reset with max radius
            let radiusMax = (this.distanceMaxZone() + this.ratioOverflow * this.spherical.radius.nonIdealRatioOffset)

            if(this.game.quality.level === 0)
                radiusMax *= 1 - this.zoom.speedAmplitude

            // Yani : pendant la vue de départ, la zone couvre la caméra reculée (herbe, ombres, brouillard)
            if(this.depart?.large)
                radiusMax = Math.max(radiusMax, this.rayonDepart())
            
            const offset = new THREE.Vector3()
            offset.setFromSphericalCoords(radiusMax, this.spherical.phi, this.spherical.theta)

            this.defaultCamera.position.set(0, 0, 0).add(offset)
            this.defaultCamera.lookAt(new THREE.Vector3())
            this.defaultCamera.updateProjectionMatrix()
            this.defaultCamera.updateWorldMatrix()

            // First near/far diagonal
            this.optimalArea.raycaster.setFromCamera(new THREE.Vector2(1, -1), this.defaultCamera)
            this.optimalArea.raycaster.ray.intersectPlane(this.optimalArea.floorPlane, this.optimalArea.nearPosition)
            this.optimalArea.quad2[0].base.x = this.optimalArea.nearPosition.x
            this.optimalArea.quad2[0].base.y = this.optimalArea.nearPosition.z

            this.optimalArea.raycaster.setFromCamera(new THREE.Vector2(-1, 1), this.defaultCamera)
            this.optimalArea.raycaster.ray.intersectPlane(this.optimalArea.floorPlane, this.optimalArea.farPosition)
            this.optimalArea.quad2[2].base.x = this.optimalArea.farPosition.x
            this.optimalArea.quad2[2].base.y = this.optimalArea.farPosition.z

            const centerA = this.optimalArea.nearPosition.clone().lerp(this.optimalArea.farPosition, 0.5)

            // Second near/far diagonal
            this.optimalArea.raycaster.setFromCamera(new THREE.Vector2(-1, -1), this.defaultCamera)
            this.optimalArea.raycaster.ray.intersectPlane(this.optimalArea.floorPlane, this.optimalArea.nearPosition)
            this.optimalArea.quad2[3].base.x = this.optimalArea.nearPosition.x
            this.optimalArea.quad2[3].base.y = this.optimalArea.nearPosition.z

            this.optimalArea.raycaster.setFromCamera(new THREE.Vector2(1, 1), this.defaultCamera)
            this.optimalArea.raycaster.ray.intersectPlane(this.optimalArea.floorPlane, this.optimalArea.farPosition)
            this.optimalArea.quad2[1].base.x = this.optimalArea.farPosition.x
            this.optimalArea.quad2[1].base.y = this.optimalArea.farPosition.z

            const centerB = this.optimalArea.nearPosition.clone().lerp(this.optimalArea.farPosition, 0.5)

            // Center between the two diagonal centers
            this.optimalArea.basePosition = centerA.clone().lerp(centerB, 0.5)

            // Radius
            this.optimalArea.radius = this.optimalArea.basePosition.distanceTo(this.optimalArea.farPosition)

            // Distances
            this.optimalArea.raycaster.setFromCamera(new THREE.Vector2(0, -1), this.defaultCamera)
            this.optimalArea.raycaster.ray.intersectPlane(this.optimalArea.floorPlane, this.optimalArea.nearPosition)

            this.optimalArea.raycaster.setFromCamera(new THREE.Vector2(0, 1), this.defaultCamera)
            this.optimalArea.raycaster.ray.intersectPlane(this.optimalArea.floorPlane, this.optimalArea.farPosition)
            
            this.optimalArea.nearDistance = this.defaultCamera.position.distanceTo(this.optimalArea.nearPosition)
            this.optimalArea.farDistance = this.defaultCamera.position.distanceTo(this.optimalArea.farPosition)

            // Put back state
            this.defaultCamera.position.copy(savedPosition)
            this.defaultCamera.quaternion.copy(savedQuaternion)

            // Save
            this.optimalArea.needsUpdate = false
        }
    }

    setZoom()
    {
        this.zoom = {}
        this.zoom.baseRatio = 0.6
        this.zoom.ratio = this.zoom.baseRatio
        this.zoom.smoothedRatio = this.zoom.baseRatio
        this.zoom.speedAmplitude = - 0.4
        this.zoom.speedEdge = { min: 5, max: 40 }
        this.zoom.sensitivity = 0.05
        this.zoom.toggle = 0
        this.zoom.toggleLast = -1

        this.game.inputs.addActions([
            { name: 'zoom',    categories: [ 'wandering', 'racing' ], keys: [ 'Wheel.roll' ] },
            { name: 'zoomToggle',  categories: [ 'wandering', 'racing' ], keys: [] }, // R3 sert à monter / descendre de la voiture
        ])

        this.game.inputs.events.on('zoom', (action) =>
        {
            this.zoomer(- action.value * this.zoom.sensitivity)
        })

        this.game.inputs.events.on('zoomToggle', (action) =>
        {
            if(action.active)
            {
                this.zoom.toggle -= this.zoom.toggleLast
                this.zoom.toggleLast = this.zoom.toggle
            }
            else
            {
                this.zoom.toggle = 0
            }
        })

        if(this.game.debug.active)
        {
            const zoomDebugPanel = this.debugPanel.addFolder({
                title: 'Zoom',
                expanded: false,
            })
            zoomDebugPanel.addBinding(this.zoom, 'speedAmplitude', { min: 0, max: 1, step: 0.001 })
            zoomDebugPanel.addBinding(this.zoom, 'speedEdge', { min: 0, max: 100, step: 0.001 })
            zoomDebugPanel.addBinding(this.zoom, 'sensitivity', { min: 0, max: 0.5, step: 0.0001 })
        }
    }

    /** Yani : molette, pincement : 0 est la vue la plus lointaine, 1 la plus proche */
    zoomer(pas)
    {
        // à pied, en troisième personne : la molette rapproche ou recule la caméra derrière le personnage
        if(this.tps && this.tpsVoulu())
        {
            const tps = this.tps
            // Yani : sur une colline ou en haut du phare (caméra haute), la molette recule bien plus loin
            const max = lerp(tps.max, tps.maxLoin, this.loin ?? 0)
            tps.distance = clamp(tps.distance * (1 - pas * 4), tps.min, max)
            return
        }
        // vue de poursuite : la molette rapproche ou recule la caméra derrière la voiture
        if(this.tps && this.poursuiteVoulue())
        {
            const v = this.tps.voiture
            v.distance = clamp(v.distance * (1 - pas * 4), v.min, v.max)
            return
        }
        this.zoom.baseRatio = clamp(this.zoom.baseRatio + pas, 0, 1)
        // rapprocher la vue pendant la vue de départ la termine ; l'éloigner la laisse telle quelle
        if(this.depart?.lance && pas > 0)
            this.finirDepart()
    }

    /** Yani : inclinaison verticale (glisser vers le haut ou le bas), autour de celle de folio-2025 */
    incliner(pas)
    {
        // troisième personne : on regarde vers le haut ou le bas, bien plus librement qu'en vue du dessus
        if(this.tps && this.tpsVoulu())
        {
            const tps = this.tps
            tps.phi = clamp(tps.phi + pas * 2.6, tps.phiMin, tps.phiMax)
            tps.dernierGeste = this.game.ticker.elapsed
            return
        }
        if(this.tps && this.poursuiteVoulue())
        {
            const v = this.tps.voiture
            v.phi = clamp(v.phi + pas * 2.6, v.phiMin, v.phiMax)
            this.tps.dernierGeste = this.game.ticker.elapsed
            return
        }
        const phi = clamp(this.spherical.phi + pas, this.spherical.phiEdges.min, this.spherical.phiEdges.max)
        if(phi !== this.spherical.phi)
        {
            this.spherical.phi = phi
            this.optimalArea.needsUpdate = true
        }
    }

    /**
     * Yani : vue de départ. À l'arrivée, la caméra est bien plus reculée (la place, l'arche, la
     * fontaine, le CV et les premiers bâtiments) ; au premier geste de conduite ou de zoom, elle
     * revient en douceur à la distance de conduite habituelle.
     */
    setDepart()
    {
        // force : 0 pendant l'intro, 1 une fois sur l'île, puis 0 au premier geste
        this.depart = { force: 0, large: true, lance: false, fini: false, base: 60 }

        const finir = () =>
        {
            if(this.depart.fini)
                return
            this.depart.fini = true
            gsap.to(this.depart, {
                force: 0,
                duration: 1.8,
                ease: 'power2.inOut',
                overwrite: true,
                onComplete: () =>
                {
                    // la zone utile reprend sa taille de conduite : herbe et sol se recalculent une fois
                    this.depart.large = false
                    this.optimalArea.needsUpdate = true
                    this.optimalArea.update()
                    this.game.viewport.events.trigger('throttleChange')
                }
            })
        }
        this.finirDepart = finir

        const gestes = [ 'forward', 'backward', 'left', 'right', 'boost', 'vehicule', 'interact' ]
        this.game.inputs.events.on('actionStart', (action) =>
        {
            if(gestes.includes(action.name) && this.game.inputs.filters.has('wandering'))
                finir()
        })
    }

    /** distance de la caméra pendant la vue de départ (plus loin sur un écran étroit, comme la vue normale) */
    rayonDepart()
    {
        return this.depart.base + this.ratioOverflow * this.spherical.radius.nonIdealRatioOffset * 1.2
    }

    /** téléphone tenu en hauteur : l'écran est étroit, la caméra reste à la distance d'origine */
    portraitTactile()
    {
        const tactile = this.game.inputs?.mode === this.game.inputs?.constructor.MODE_TOUCH
        return tactile && this.game.viewport.width < this.game.viewport.height
    }

    /** bornes de distance de la caméra : loin dehors (ordinateur, téléphone à l'horizontale), proche en salle */
    choisirDistance()
    {
        const r = this.spherical.radius
        return !this.portraitTactile() && !this.game.salle?.batiment ? r.edgesLoin : r.edgesProche
    }

    /** la plus grande distance possible pour cet écran (herbe, ombres et sol la couvrent) */
    distanceMaxZone()
    {
        const r = this.spherical.radius
        return this.portraitTactile() ? r.edgesProche.max : r.edgesLoin.max
    }

    setSpherical()
    {
        this.spherical = {}
        this.spherical.phi = Math.PI * (this.game.quality.level === 0 ? 0.31 : 0.27)
        // Yani : on peut redresser la vue (plus du dessus) ou l'abaisser un peu ; plus bas, l'herbe
        // et le brouillard, dimensionnés pour l'angle d'origine, laisseraient voir leurs bords
        this.spherical.phiDefault = this.spherical.phi
        this.spherical.phiEdges = { min: this.spherical.phi - Math.PI * 0.12, max: this.spherical.phi + Math.PI * 0.025 }
        // Yani : au départ, la voiture regarde le portail (sud) ; la caméra est derrière, un peu de biais
        this.spherical.theta = Math.PI * 0.82

        this.spherical.radius = {}
        // Yani : dehors, la caméra recule d'environ 35 % pour voir les façades et les toits (ordinateur,
        // téléphone à l'horizontale) ; en salle et au téléphone en hauteur, distance d'origine
        this.spherical.radius.edgesProche = { min: 15, max: 30 }
        this.spherical.radius.edgesLoin = { min: 18, max: 44 }
        this.spherical.radius.edges = this.choisirDistance()
        this.spherical.radius.current = lerp(this.spherical.radius.edges.min, this.spherical.radius.edges.max, 1 - this.zoom.smoothedRatio)
        this.spherical.radius.nonIdealRatioOffset = 9

        this.spherical.offset = new THREE.Vector3()
        this.spherical.offset.setFromSphericalCoords(this.spherical.radius.current, this.spherical.phi, this.spherical.theta)

        if(this.game.debug.active)
        {
            const sphericalDebugPanel = this.debugPanel.addFolder({
                title: 'Spherical',
                expanded: false,
            })
            sphericalDebugPanel.addBinding(this.spherical, 'phi', { min: 0, max: Math.PI * 0.5, step: 0.001 })
            sphericalDebugPanel.addBinding(this.spherical, 'theta', { min: - Math.PI, max: Math.PI, step: 0.001 })
            sphericalDebugPanel.addBinding(this.spherical.radius, 'edges', { min: 0, max: 100, step: 0.001 })
        }
    }

    setRoll()
    {
        this.roll = {}
        this.roll.value = 0
        this.roll.velocity = 0
        this.roll.speed = 0
        this.roll.damping = 4
        this.roll.pullStrength = 100
        this.roll.kickStrength = 1
        
        this.roll.kick = (strength = 1) =>
        {
            this.roll.speed = strength * this.roll.kickStrength * (Math.random() < 0.5 ? - 1 : 1)
        }

        if(this.game.debug.active)
        {
            const rollDebugPanel = this.debugPanel.addFolder({
                title: 'Roll',
                expanded: false,
            })
            rollDebugPanel
                .addButton({ title: 'kick' })
                .on('click', () =>
                {
                    this.roll.kick()
                })

            rollDebugPanel.addBinding(this.roll, 'damping', { min: 0, max: 20, step: 0.1 })
            rollDebugPanel.addBinding(this.roll, 'pullStrength', { min: 0, max: 400, step: 0.1 })
            rollDebugPanel.addBinding(this.roll, 'kickStrength', { min: 0, max: 10, step: 0.1 })
        }
    }

    setCameras()
    {
        this.fovIso = this.champ()
        this.camera = new THREE.PerspectiveCamera(this.fovIso, this.game.viewport.ratio, 0.1, 200)
        this.camera.position.setFromSphericalCoords(this.spherical.radius.current, this.spherical.phi, this.spherical.theta)

        this.defaultCamera = this.camera.clone()
        this.freeCamera = this.camera.clone()

        this.game.scene.add(this.camera, this.defaultCamera, this.freeCamera)

        this.cameraHelper = new THREE.CameraHelper(this.defaultCamera)
        this.cameraHelper.visible = false
        this.cameraHelper.userData.preventPreRender = true
        this.game.scene.add(this.cameraHelper)

        if(this.game.debug.active)
        {
            this.debugPanel.addBinding(this.cameraHelper, 'visible', { label: 'cameraHelper' })
        }
    }

    setFree()
    {
        this.freeMode = new CameraControls(this.freeCamera, this.game.domElement)
        this.freeMode.enabled = this.mode === View.MODE_FREE
        this.freeMode.smoothTime = 0.075
        this.freeMode.draggingSmoothTime = 0.075
        this.freeMode.dollySpeed = 0.2
    }

    setCinematic()
    {
        this.cinematic = {}
        this.cinematic.active = false
        this.cinematic.progress = 0
        this.cinematic.position = new THREE.Vector3()
        this.cinematic.target = new THREE.Vector3()
        this.cinematic.dummy = this.camera.clone()
        this.cinematic.nonIdealRatioOffset = 10

        // this.cinematic.targetHelper = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicNodeMaterial({ color: '#ff00ff', wireframe: true }))
        // this.cinematic.targetHelper.userData.preventPreRender = true
        // this.game.scene.add(this.cinematic.targetHelper)

        this.cinematic.start = (position, target) =>
        {
            this.cinematic.active = true
            this.cinematic.position = position.clone()
            this.cinematic.target = target.clone()

            this.cinematic.targetHelper?.position.copy(this.cinematic.target)

            if(this.ratioOverflow > 0)
            {
                const delta = this.cinematic.position.clone().sub(this.cinematic.target).setLength(this.ratioOverflow * this.cinematic.nonIdealRatioOffset)
                this.cinematic.position.add(delta)
            }

            gsap.to(this.cinematic, { progress: 1, duration: 1.5, ease: 'power2.inOut', overwrite: true })
            gsap.to(this.game.rendering.cheapDOFPass.strength, { value: 0, duration: 1.5, ease: 'power2.inOut', overwrite: true })
        }

        this.cinematic.end = () =>
        {
            this.cinematic.active = false
            gsap.to(this.cinematic, { progress: 0, duration: 1, ease: 'power2.inOut', overwrite: true })
            gsap.to(this.game.rendering.cheapDOFPass.strength, { value: 1.5, duration: 1.5, ease: 'power2.inOut', overwrite: true })
        }
    }

    setSpeedLines()
    {
        this.speedLines = {}
        this.speedLines.strength = 0
        this.speedLines.smoothedStrength = uniform(this.speedLines.strength)
        this.speedLines.worldTarget = new THREE.Vector3()
        this.speedLines.clipSpaceTarget = uniform(new THREE.Vector3())
        this.speedLines.speed = uniform(12)

        const linesCount = 30
        const positionArray = new Float32Array(linesCount * 3 * 3)
        const timeRandomnessArray = new Float32Array(linesCount * 3)
        const distanceArray = new Float32Array(linesCount * 3)
        const tipnessArray = new Float32Array(linesCount * 3)
        const maxDistance = Math.hypot(1, 1)

        for(let i = 0; i < linesCount; i++)
        {
            const i9 = i * 9
            const i3 = i * 3

            // Base vertex
            const vertexMiddle = new THREE.Vector2(0, 1)
            const angle = Math.PI * 2 * rng()
            vertexMiddle.rotateAround(new THREE.Vector2(), angle)

            // Side vertices 
            const thickness = rng() * 0.01 + 0.002
            const vertexLeft = vertexMiddle.clone().rotateAround(new THREE.Vector2(), thickness)
            const vertexRight = vertexMiddle.clone().rotateAround(new THREE.Vector2(), - thickness)
            
            // Distance to center
            vertexMiddle.multiplyScalar(maxDistance)
            vertexLeft.multiplyScalar(maxDistance)
            vertexRight.multiplyScalar(maxDistance)

            // Position
            positionArray[i9 + 0] = vertexLeft.x
            positionArray[i9 + 1] = vertexLeft.y
            positionArray[i9 + 2] = 0
            
            positionArray[i9 + 3] = vertexMiddle.x
            positionArray[i9 + 4] = vertexMiddle.y
            positionArray[i9 + 5] = 0

            positionArray[i9 + 6] = vertexRight.x
            positionArray[i9 + 7] = vertexRight.y
            positionArray[i9 + 8] = 0

            // Time randomness
            timeRandomnessArray[i3 + 0] = i
            timeRandomnessArray[i3 + 1] = i
            timeRandomnessArray[i3 + 2] = i

            // Distance
            const distance = rng() * 0.4 + 0.4
            distanceArray[i3 + 0] = distance
            distanceArray[i3 + 1] = distance
            distanceArray[i3 + 2] = distance

            // Tipness
            tipnessArray[i3 + 0] = 0
            tipnessArray[i3 + 1] = 1
            tipnessArray[i3 + 2] = 0
        }

        this.speedLines.geometry = new THREE.BufferGeometry()
        this.speedLines.geometry.setAttribute('position', new THREE.Float32BufferAttribute(positionArray, 3))
        this.speedLines.geometry.setAttribute('timeRandomness', new THREE.Float32BufferAttribute(timeRandomnessArray, 1))
        this.speedLines.geometry.setAttribute('distance', new THREE.Float32BufferAttribute(distanceArray, 1))
        this.speedLines.geometry.setAttribute('tipness', new THREE.Float32BufferAttribute(tipnessArray, 1))

        this.speedLines.material = new THREE.MeshBasicNodeMaterial({ wireframe: false, depthWrite: false, depthTest: false })
        this.speedLines.material.vertexNode = Fn(() =>
        {
            const timeRandomness = attribute('timeRandomness')
            const distance = attribute('distance')
            const tipness = attribute('tipness')
            
            const osciliation = this.game.ticker.elapsedScaledUniform.mul(this.speedLines.speed).add(timeRandomness).sin().div(2).add(0.5)
            const newPosition = mix(positionGeometry.xy, this.speedLines.clipSpaceTarget.xy, tipness.mul(osciliation).mul(distance).mul(this.speedLines.smoothedStrength))
            
            return vec4(newPosition, 0, 1)
        })()
        this.speedLines.material.outputNode = vec4(1)

        this.speedLines.mesh = new THREE.Mesh(this.speedLines.geometry, this.speedLines.material)
        this.speedLines.mesh.frustumCulled = false
        this.speedLines.mesh.renderOrder = 10
        this.game.scene.add(this.speedLines.mesh)

        // Debug
        if(this.game.debug.active)
        {
            const folder = this.debugPanel.addFolder({
                title: 'Speed lines',
                expanded: false,
            })
            folder.addBinding(this.speedLines, 'strength', { label: 'strength', min: 0, max: 1, step: 0.001 })
            folder.addBinding(this.speedLines.speed, 'value', { label: 'speed', min: 0, max: 100, step: 0.001 })
        }
    }

    /**
     * Yani : sur un écran en hauteur (téléphone), le champ de 25° ne montrait qu'une bande de 11 m
     * de large et la caméra reculait très loin pour compenser. On ouvre le champ vertical (jusqu'à
     * 1,7 fois) pour garder de la largeur, et on recule d'autant moins.
     */
    champ()
    {
        const ratio = this.game.viewport.width / this.game.viewport.height
        const k = this.champPortrait === false || ratio >= 1 ? 1 : Math.min(1 / ratio, 1.7)
        this.ratioOverflow = Math.max(1, this.idealRatio / (ratio * k)) - 1
        return THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(12.5)) * k))
    }

    resize()
    {
        const fov = this.champ()
        this.fovIso = fov
        if(this.tps)
            this.tps.fovAppliquee = null

        for(const camera of [ this.camera, this.defaultCamera, this.freeCamera ])
        {
            camera.aspect = this.game.viewport.width / this.game.viewport.height
            camera.fov = fov
            camera.updateProjectionMatrix()
        }
        this.optimalArea.needsUpdate = true
    }

    throttleResize()
    {
        this.optimalArea.update()
    }

    setMapControls()
    {
        this.game.inputs.addActions([
            { name: 'viewMapPointer', categories: [ 'intro', 'wandering' ], keys: [ 'Pointer.any' ] },
        ])

        this.game.inputs.events.on('viewMapPointer', (action) =>
        {
            if(this.mode === View.MODE_DEFAULT)
            {
                // Focus point
                if(action.active)
                {
                    // Yani : glisser à la souris fait tourner la caméra autour du joueur et l'incline.
                    // Au doigt, c'est sources/yani/Tactile.js qui s'en charge (moitié droite, pincement),
                    // en suivant chaque doigt : la moyenne des doigts mélangeait joystick et caméra.
                    if(this.game.inputs.pointer.mode === Pointer.MODE_MOUSE)
                    {
                        const smallestSide = Math.min(this.game.viewport.width, this.game.viewport.height)
                        this.tourner(- this.game.inputs.pointer.delta.x / smallestSide * 4.2)
                        this.incliner(- this.game.inputs.pointer.delta.y / smallestSide * 1.2)
                    }
                }
            }
        })
    }

    /**
     * Yani : la caméra tourne autour du joueur. On garde l'inclinaison et la distance de folio-2025
     * (l'herbe, l'eau, les ombres et le brouillard sont dimensionnés pour elles) ; seul l'angle change.
     */
    setOrbite()
    {
        if(this.orbite)
            return
        this.orbite = {
            dernierGeste: -Infinity,
            vitesse: 0
        }

        // Regard à la souris, sans cliquer : la souris vers un bord de l'écran tourne la vue de ce côté
        // (jusqu'à 40°), revenir au centre la ramène. Cliquer-glisser fait toujours le tour complet.
        this.regard = { cible: 0, valeur: 0 }
        const canvas = this.game.canvasElement
        if(canvas)
        {
            canvas.addEventListener('pointermove', (event) =>
            {
                if(event.pointerType !== 'mouse' || event.buttons !== 0)
                    return
                const r = canvas.getBoundingClientRect()
                const nx = ((event.clientX - r.left) / r.width - 0.5) * 2
                const a = Math.max(0, Math.abs(nx) - 0.25) / 0.75
                this.regard.cible = Math.sign(nx) * Math.pow(a, 1.4) * 0.7
            })
            canvas.addEventListener('pointerleave', () => { this.regard.cible = 0 })
        }
        window.addEventListener('blur', () => { this.regard.cible = 0 })

        // un peu d'avance dans le sens du déplacement : on voit où l'on va
        this.avance = new THREE.Vector3()
    }

    /** applique le regard souris (lissé) à l'angle de la caméra */
    regarder()
    {
        const game = this.game
        // en troisième personne, la vue ne tourne qu'à la souris (glisser ou pointeur verrouillé), jamais seule
        const libre = this.mode === View.MODE_DEFAULT && !this.cinematic.active && game.inputs.filters.has('wandering') && game.inputs.mode !== Inputs.MODE_TOUCH && !this.basseVoulue()
        const cible = libre ? this.regard.cible : 0
        const valeur = this.regard.valeur + (cible - this.regard.valeur) * (1 - Math.exp(- 3.5 * game.ticker.delta))
        // regarder à droite : l'angle diminue
        const pas = - (valeur - this.regard.valeur)
        this.regard.valeur = valeur
        if(Math.abs(pas) > 1e-6)
        {
            this.spherical.theta += pas
            this.optimalArea.needsUpdate = true
        }
    }

    /** avance de la cible de la caméra dans le sens du déplacement */
    anticiper()
    {
        const game = this.game
        const cible = this.avanceCible ?? (this.avanceCible = new THREE.Vector3())
        cible.set(0, 0, 0)
        if(this.mode === View.MODE_DEFAULT && !this.cinematic.active && this.focusPoint.isTracking)
        {
            const pieton = game.pieton
            if(pieton?.actif)
            {
                // on voit un peu plus loin devant soi, davantage en patins
                const salle = game.salle?.batiment
                const max = salle ? 0.6 : pieton.patins ? 3.5 : 2.4
                cible.set(pieton.vitesse.x, 0, pieton.vitesse.z).multiplyScalar(0.5)
                if(cible.length() > max)
                    cible.setLength(max)
                // dans une salle, la caméra vise entre le personnage et le milieu de la pièce :
                // l'écran du cinéma, au fond, restait coupé en haut de l'image
                if(salle?.interieur)
                {
                    cible.x += (salle.interieur.centre.x - pieton.position.x) * 0.7
                    cible.z += (salle.interieur.centre.z - pieton.position.z) * 0.7
                }
            }
            else if(game.physicalVehicle?.velocity)
            {
                const v = game.physicalVehicle
                if(v.xzSpeed > 1)
                {
                    cible.set(v.direction.x, 0, v.direction.z).normalize().multiplyScalar(Math.min(4, v.xzSpeed * 0.22))
                }
            }
        }
        this.avance.lerp(cible, 1 - Math.exp(- 2.2 * game.ticker.delta))
    }

    tourner(angle)
    {
        this.setOrbite()
        this.spherical.theta += angle
        this.orbite.dernierGeste = this.game.ticker.elapsed
        this.optimalArea.needsUpdate = true
    }

    /** derrière la voiture ou le personnage quand on avance, sauf juste après un geste de l'utilisateur */
    suivre()
    {
        this.setOrbite()
        const game = this.game
        if(this.mode !== View.MODE_DEFAULT || this.cinematic.active || !game.player)
            return
        if(game.ticker.elapsed - this.orbite.dernierGeste < 1.2)
            return

        // Yani : vue de poursuite, la caméra revient derrière la voiture avec un léger retard (aussi en marche
        // arrière : on garde la voiture de dos), plus vite quand elle roule
        if(this.poursuiteVoulue())
        {
            const v = game.physicalVehicle
            if(!v?.forward)
                return
            const capVoiture = Math.atan2(v.forward.x, v.forward.z)
            const forceVoiture = (v.xzSpeed ?? 0) > 2 ? 3.2 : 1.3
            let ecart = capVoiture + Math.PI - this.spherical.theta
            ecart = Math.atan2(Math.sin(ecart), Math.cos(ecart))
            const pasVoiture = ecart * (1 - Math.exp(- forceVoiture * game.ticker.delta))
            if(Math.abs(pasVoiture) > 1e-5)
            {
                this.spherical.theta += pasVoiture
                this.optimalArea.needsUpdate = true
            }
            return
        }

        let cap = null
        let force = 0
        const pieton = game.pieton
        // troisième personne : comme dans Minecraft, la caméra ne bouge qu'à la souris, à la manette ou au
        // doigt ; avancer en diagonale va tout droit (elle tournait avec le personnage, qui finissait en rond)
        if(pieton?.actif && this.tpsVoulu())
            return
        else if(pieton?.actif)
        {
            const v = Math.hypot(pieton.vitesse.x, pieton.vitesse.z)
            if(v > 0.6)
            {
                // seule la part « vers l'avant » de la marche entraîne la caméra : marcher de côté ou vers
                // la caméra ne la fait pas tourner (les touches suivent la caméra, sinon on tournerait en rond)
                const avantX = - Math.sin(this.spherical.theta)
                const avantZ = - Math.cos(this.spherical.theta)
                const aligne = (pieton.vitesse.x * avantX + pieton.vitesse.z * avantZ) / v
                if(aligne > 0)
                {
                    cap = Math.atan2(pieton.vitesse.x, pieton.vitesse.z)
                    force = 2.2 * Math.min(1, v / 3) * Math.min(1, aligne * 1.4)
                }
            }
        }
        else if(game.physicalVehicle)
        {
            const voiture = game.physicalVehicle
            if(voiture.goingForward && voiture.xzSpeed > 1.5)
            {
                cap = Math.atan2(voiture.forward.x, voiture.forward.z)
                force = 2.6 * Math.min(1, voiture.xzSpeed / 9)
            }
        }
        if(cap === null)
            return

        // la caméra se place à l'opposé du cap (décalée du regard souris)
        const cible = cap + Math.PI - this.regard.valeur
        let delta = cible - this.spherical.theta
        delta = Math.atan2(Math.sin(delta), Math.cos(delta))
        const pas = delta * (1 - Math.exp(- force * game.ticker.delta))
        if(Math.abs(pas) > 1e-5)
        {
            this.spherical.theta += pas
            this.optimalArea.needsUpdate = true
        }
    }

    /**
     * Yani : à pied, caméra à la troisième personne, derrière le personnage, à la façon des jeux d'aventure
     * (Minecraft en vue arrière). Souris (glisser, ou pointeur verrouillé après un clic, Échap pour le
     * libérer), joystick droit de la manette et glisser à droite de l'écran tactile la font tourner ; la
     * molette la rapproche. V revient à la vue du dessus d'origine, et le choix est retenu.
     * Elle partage l'angle horizontal (spherical.theta) avec la vue du dessus : les touches restent
     * relatives à la caméra et le passage voiture ↔ à pied garde la même orientation.
     */
    setTroisieme()
    {
        // Yani (sprint 6) : « la vue derrière le personnage, vue par défaut ». Un visiteur qui avait gardé la vue
        // du dessus repasse une fois derrière le personnage (version 2 des réglages de vue), puis son choix compte.
        let choix = 'tps'
        let choixVoiture = 'iso'
        try
        {
            if(localStorage.getItem('yaniVueVersion') !== '2')
            {
                localStorage.removeItem('yaniVuePieton')
                localStorage.setItem('yaniVueVersion', '2')
            }
            if(localStorage.getItem('yaniVuePieton') === 'iso')
                choix = 'iso'
            // en voiture, la vue du dessus reste celle du départ ; V passe à la vue de poursuite (retenue à part)
            if(localStorage.getItem('yaniVueVoiture') === 'tps')
                choixVoiture = 'tps'
        }
        catch(e) {}

        this.tps = {
            choix,
            choixVoiture,
            progres: 0,
            force: 0,
            // angle depuis la verticale : 1,2 rad, la caméra est 21° au-dessus de l'horizon
            phi: 1.2,
            phiMin: 0.5,
            phiMax: 1.92,
            distance: 4.6,
            min: 2,
            max: 9,
            libre: 4.6,
            pivot: new THREE.Vector3(),
            pivotPret: false,
            position: new THREE.Vector3(),
            quaternion: new THREE.Quaternion(),
            fov: 55,
            fovAppliquee: null,
            // une caméra : lookAt oriente alors -Z vers la cible (un Object3D tournerait le dos)
            dummy: new THREE.PerspectiveCamera(),
            vise: new THREE.Vector3(),
            dernierGeste: -Infinity,
            verrou: false,
            libereA: -Infinity,
            flouBase: null,
            flouForce: -1,
            // pied ou voiture : réglages de la caméra basse en cours (voir troisiemePersonne)
            sujet: null,
            lissage: 0,
            // vue de poursuite en voiture : plus haute et plus loin qu'à pied, recule avec la vitesse
            voiture: { phi: 1.2, phiMin: 0.75, phiMax: 1.62, distance: 6.4, min: 4, max: 13, fov: 58 },
            // voir loin depuis une colline : jusqu'où la molette recule quand la caméra est haute
            maxLoin: 22,
        }

        this.game.inputs.addActions([
            { name: 'vuePieton', categories: [ 'wandering' ], keys: [ 'Keyboard.KeyV', 'Gamepad.l1' ] },
        ])
        this.game.inputs.events.on('vuePieton', (action) =>
        {
            if(!action.active)
                return
            if(this.game.pieton?.actif)
                this.changerVuePieton()
            // en voiture, L1 de la manette lève déjà la suspension gauche : seuls V et le bouton Vue changent la vue
            else if(this.peutPoursuivre() && !action.activeKeys?.has('Gamepad.l1'))
                this.changerVueVoiture()
        })

        // pointeur verrouillé : un clic simple sur le jeu (sans glisser) le verrouille, la souris tourne
        // alors la caméra sans bouton enfoncé ; Échap le libère (le navigateur s'en charge)
        const canvas = this.game.canvasElement
        if(!canvas)
            return
        let appui = null
        canvas.addEventListener('mousedown', (event) =>
        {
            appui = event.button === 0 ? { x: event.clientX, y: event.clientY, t: performance.now() } : null
        })
        canvas.addEventListener('mouseup', (event) =>
        {
            const a = appui
            appui = null
            if(!a || this.tps.verrou || !this.tpsVoulu() || !this.game.inputs.filters.has('wandering'))
                return
            if(Math.hypot(event.clientX - a.x, event.clientY - a.y) > 6 || performance.now() - a.t > 350)
                return
            try
            {
                const promesse = canvas.requestPointerLock?.()
                promesse?.catch?.(() => {})
            }
            catch(e) {}
        })
        document.addEventListener('pointerlockchange', () =>
        {
            const verrou = document.pointerLockElement === canvas
            if(this.tps.verrou && !verrou)
                this.tps.libereA = performance.now()
            this.tps.verrou = verrou
            if(verrou)
                this.game.pieton?.montrerIndice?.(t({ fr: 'Souris verrouillée : Échap pour la libérer', en: 'Mouse locked: Esc to release it' }), 2.5)
        })
        document.addEventListener('mousemove', (event) =>
        {
            if(!this.tps.verrou)
                return
            const smallestSide = Math.min(this.game.viewport.width, this.game.viewport.height)
            this.tourner(- event.movementX / smallestSide * 3.2)
            this.incliner(- event.movementY / smallestSide * 1.2)
        })
    }

    /** à pied et en troisième personne (le choix de la vue), hors caméra libre de mise au point */
    tpsVoulu()
    {
        return this.tps?.choix === 'tps' && this.mode === View.MODE_DEFAULT && !!this.game.pieton?.actif
    }

    /** au volant, hors salle, hors pilote auto et visite express (ils gardent la vue du dessus, plus lisible) */
    /** la commande de vue à nommer dans les indications : la touche V, ou le bouton « Vue » au doigt */
    toucheVue(langue)
    {
        const tactile = this.game.inputs?.mode === this.game.inputs?.constructor.MODE_TOUCH
        if(!tactile)
            return 'V'
        return langue === 'en' ? '“View”' : '« Vue »'
    }

    peutPoursuivre()
    {
        const g = this.game
        return this.mode === View.MODE_DEFAULT && !!g.player && !g.pieton?.actif && g.player.state === 1 && !g.salle?.batiment && !g.autopilote?.actif && !g.visite?.actif
    }

    /** vue de poursuite derrière la voiture (choix de la vue en voiture), une fois la vue de départ finie */
    poursuiteVoulue()
    {
        return this.tps?.choixVoiture === 'tps' && !!this.depart?.fini && this.peutPoursuivre()
    }

    /** caméra basse : derrière le personnage ou derrière la voiture */
    basseVoulue()
    {
        return this.tpsVoulu() || this.poursuiteVoulue()
    }

    /** V en voiture : vue du dessus ↔ vue de poursuite, choix retenu à part de celui à pied */
    changerVueVoiture(choix = this.tps.choixVoiture === 'tps' ? 'iso' : 'tps')
    {
        this.tps.choixVoiture = choix
        try
        {
            localStorage.setItem('yaniVueVoiture', choix)
        }
        catch(e) {}
        // V vaut un geste : la vue de départ s'arrête
        this.finirDepart?.()
        if(choix === 'tps')
            this.recalerVoiture()
        this.game.pieton?.montrerIndice?.(choix === 'tps'
            ? t({ fr: `Vue de poursuite (${this.toucheVue('fr')} pour la vue du dessus)`, en: `Chase view (${this.toucheVue('en')} for the top view)` })
            : t({ fr: `Vue du dessus (${this.toucheVue('fr')} pour la vue de poursuite)`, en: `Top view (${this.toucheVue('en')} for the chase view)` }), 2.5)
    }

    /** la caméra se place derrière la voiture */
    recalerVoiture()
    {
        const v = this.game.physicalVehicle
        if(!v?.forward)
            return
        this.spherical.theta = Math.atan2(v.forward.x, v.forward.z) + Math.PI
        this.regard.valeur = 0
        this.regard.cible = 0
        this.optimalArea.needsUpdate = true
    }

    /** V : troisième personne ↔ vue du dessus d'origine, choix retenu */
    changerVuePieton(choix = this.tps.choix === 'tps' ? 'iso' : 'tps')
    {
        this.tps.choix = choix
        try
        {
            localStorage.setItem('yaniVuePieton', choix)
        }
        catch(e) {}
        if(choix === 'iso')
            this.libererPointeur()
        // on repart de la caméra derrière le personnage
        if(choix === 'tps' && this.game.pieton?.actif)
            this.recalerDerriere()
        this.game.pieton?.montrerIndice?.(choix === 'tps'
            ? t({ fr: `Vue derrière le personnage (${this.toucheVue('fr')} pour la vue du dessus)`, en: `Behind-the-character view (${this.toucheVue('en')} for the top view)` })
            : t({ fr: `Vue du dessus (${this.toucheVue('fr')} pour revenir derrière le personnage)`, en: `Top view (${this.toucheVue('en')} to go back behind the character)` }), 2.5)
    }

    libererPointeur()
    {
        if(this.tps?.verrou && document.exitPointerLock)
            document.exitPointerLock()
    }

    /** la caméra se place dans le dos du personnage (en descendant de voiture, en changeant de vue) */
    recalerDerriere()
    {
        const pieton = this.game.pieton
        if(!pieton)
            return
        this.spherical.theta = pieton.cap + Math.PI
        this.regard.valeur = 0
        this.regard.cible = 0
        this.tps.libre = this.tps.distance
        this.optimalArea.needsUpdate = true
    }

    /** filtre des rayons de la caméra : seulement ce qui arrête le personnage, et rien qui se pousse */
    filtreCamera()
    {
        if(!this.tps.filtre)
        {
            const pieton = this.game.pieton
            this.tps.filtre = {
                groupes: this.game.physics.categories.object,
                capteurs: this.game.RAPIER.QueryFilterFlags.EXCLUDE_SENSORS,
                fixe: (collider) =>
                {
                    const corps = collider.parent()
                    return !corps || corps.isFixed() || corps.isKinematic()
                },
                exclu: () => pieton.actif ? pieton.collider : undefined,
                // derrière la voiture : on ne bute pas sur sa propre caisse
                corps: () => pieton.actif ? pieton.corps : this.game.physicalVehicle?.chassis?.physical?.body,
            }
        }
        return this.tps.filtre
    }

    troisiemePersonne()
    {
        const tps = this.tps
        const game = this.game
        const pieton = game.pieton
        const dt = Math.min(game.ticker.delta, 1 / 20)

        // passage en douceur (0,9 s) entre la vue du dessus et la caméra basse (à pied ou derrière la voiture)
        const aPied = this.tpsVoulu()
        const voulu = aPied || this.poursuiteVoulue()
        const avant = tps.progres
        tps.progres = clamp(tps.progres + (voulu ? dt : - dt) / 0.9, 0, 1)
        tps.force = tps.progres * tps.progres * (3 - 2 * tps.progres)
        // en descendant de voiture, la caméra garde son angle (elle était derrière la voiture)
        if(voulu && avant === 0 && tps.progres > 0)
        {
            tps.pivotPret = false
            tps.libre = aPied ? tps.distance : tps.voiture.distance
        }
        if(!aPied)
            this.libererPointeur()
        // panneau, carte, menu : on rend la souris
        if(tps.verrou && !game.inputs.filters.has('wandering'))
            this.libererPointeur()

        this.flouTroisieme()

        if(tps.force <= 0 || !pieton)
        {
            tps.sujet = null
            return
        }

        // sujet suivi : le personnage à pied, sinon la voiture (aussi pendant le retour à la vue du dessus)
        const sujet = pieton.actif ? 'pied' : 'voiture'
        if(tps.sujet && tps.sujet !== sujet)
            tps.lissage = 1
        tps.sujet = sujet
        tps.lissage = Math.max(0, tps.lissage - dt / 0.5)

        // pivot à hauteur d'épaule : collé au personnage à l'horizontale, lissé à la verticale (marches, sauts) ;
        // derrière la voiture, un peu en retard sur elle (la caméra « suit » au lieu d'être vissée au toit)
        const p = pieton.actif ? pieton.position : game.player.position
        const hautVoulu = p.y + (pieton.actif ? 1.45 : 1.25)
        if(!tps.pivotPret || tps.pivot.distanceToSquared(p) > 100)
        {
            tps.pivot.set(p.x, hautVoulu, p.z)
            tps.pivotPret = true
        }
        if(pieton.actif && tps.lissage <= 0)
        {
            tps.pivot.x = p.x
            tps.pivot.z = p.z
        }
        else
        {
            const k = 1 - Math.exp(- (pieton.actif ? 10 : 14) * dt)
            tps.pivot.x += (p.x - tps.pivot.x) * k
            tps.pivot.z += (p.z - tps.pivot.z) * k
        }
        tps.pivot.y += (hautVoulu - tps.pivot.y) * (1 - Math.exp(- (pieton.auSol || !pieton.actif ? (pieton.actif ? 14 : 6) : 7) * dt))
        tps.pivot.y = clamp(tps.pivot.y, hautVoulu - 0.6, hautVoulu + 0.6)

        // réglages du sujet : à pied (molette 2 à 9 m, plus loin en hauteur), ou derrière la voiture (recule avec
        // la vitesse, jusqu'à 3 m de plus)
        let distance
        let phi
        if(pieton.actif)
        {
            // dans une salle, la caméra se rapproche (les pièces sont petites)
            const max = lerp(tps.max, tps.maxLoin, this.loin ?? 0)
            if(tps.distance > max)
                tps.distance += (max - tps.distance) * (1 - Math.exp(- 2 * dt))
            distance = game.salle?.batiment ? Math.min(tps.distance, 3.6) : tps.distance
            phi = tps.phi
        }
        else
        {
            const v = tps.voiture
            const vitesse = game.physicalVehicle?.xzSpeed ?? 0
            distance = v.distance + Math.min(3, vitesse * 0.11)
            phi = v.phi
        }
        tps.phiCourant = tps.phiCourant === undefined ? phi : tps.phiCourant + (phi - tps.phiCourant) * (1 - Math.exp(- 10 * dt))
        const direction = this.tps.vise.setFromSphericalCoords(1, tps.phiCourant, this.spherical.theta)

        // un mur, un arbre ou le sol entre le sujet et la caméra : elle s'approche (aussitôt), puis
        // recule en douceur une fois le passage dégagé
        let libre = distance
        if(game.physics?.world && game.RAPIER)
        {
            const f = this.filtreCamera()
            const RAPIER = game.RAPIER
            const rayon = this.tps.rayon ?? (this.tps.rayon = new RAPIER.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: 1, z: 0 }))
            rayon.origin.x = tps.pivot.x
            rayon.origin.y = tps.pivot.y
            rayon.origin.z = tps.pivot.z
            rayon.dir.x = direction.x
            rayon.dir.y = direction.y
            rayon.dir.z = direction.z
            const touche = game.physics.world.castRay(rayon, distance + 0.3, true, f.capteurs, f.groupes, f.exclu(), f.corps(), f.fixe)
            if(touche)
                libre = Math.max(0.5, touche.timeOfImpact - 0.3)
        }
        // un obstacle rapproche aussitôt ; sinon (molette, vitesse, passage pied ↔ voiture) la distance glisse
        if(libre < tps.libre && libre < distance - 0.05)
            tps.libre = libre
        else
            tps.libre += (libre - tps.libre) * (1 - Math.exp(- (libre < tps.libre ? 8 : 3) * dt))

        tps.position.copy(tps.pivot).addScaledVector(direction, tps.libre)
        // on vise un peu au-dessus de la tête (ou du toit) : le sujet est sous le centre, on voit loin devant
        tps.dummy.position.copy(tps.position)
        tps.dummy.lookAt(tps.pivot.x, tps.pivot.y + (pieton.actif ? 0.35 : 0.55), tps.pivot.z)
        tps.quaternion.copy(tps.dummy.quaternion)

        // trop près (dos au mur) : le personnage cacherait tout l'écran
        if(pieton.actif)
            pieton.model.visible = tps.libre > 0.75 || tps.force < 0.5

        // champ de vue : plus large sur un écran en hauteur
        const ratio = game.viewport.width / game.viewport.height
        const base = pieton.actif ? 55 : tps.voiture.fov
        tps.fov = ratio >= 1 ? base : Math.min(84, base + (1 - ratio) * 55)

        // feuillages tournés vers la vraie caméra
        if(tps.force > 0.5)
            this.spherical.offset.copy(tps.position).sub(tps.pivot)
    }

    majLoin()
    {
        const dt = Math.min(this.game.ticker.delta, 1 / 20)
        const basse = Math.max(this.tps.force, this.cinematic.progress)
        let hauteur = 0
        if(this.tps.force > 0)
            hauteur = this.tps.pivot.y - 1.45
        if(this.cinematic.progress > 0)
            hauteur = Math.max(hauteur, this.cinematic.position.y - 1.6)
        const voulu = basse > 0 ? smoothstep(hauteur, 2.5, 5) * basse : 0
        this.loin = (this.loin ?? 0) + (voulu - (this.loin ?? 0)) * (1 - Math.exp(- 2.5 * dt))
        if(this.loin < 0.002 && voulu === 0)
            this.loin = 0
        // qualité basse (téléphones) : la brume se ferme vers 180 m (Fog.js)
        const far = Math.round(lerp(200, this.game.quality.level === 0 ? 340 : 220, this.loin))
        if(this.camera.far !== far)
        {
            this.camera.far = far
            this.camera.updateProjectionMatrix()
        }
    }

    /** quad2 (le champ au sol testé par les zones) : de 8 m derrière le personnage jusqu'au brouillard */
    champTroisieme()
    {
        const tps = this.tps
        const avantX = - Math.sin(this.spherical.theta)
        const avantZ = - Math.cos(this.spherical.theta)
        const droiteX = - avantZ
        const droiteZ = avantX
        const loin = (this.game.fog?.far?.value ?? this.optimalArea.radius) + 6
        const demiLoin = loin * Math.tan(THREE.MathUtils.degToRad(tps.fov) * 0.5) * this.camera.aspect + 6
        const pres = 8
        const x = tps.pivot.x
        const z = tps.pivot.z
        const q = this.optimalArea.quad2
        q[0].offseted.set(x - avantX * pres + droiteX * pres, z - avantZ * pres + droiteZ * pres)
        q[1].offseted.set(x + avantX * loin + droiteX * demiLoin, z + avantZ * loin + droiteZ * demiLoin)
        q[2].offseted.set(x + avantX * loin - droiteX * demiLoin, z + avantZ * loin - droiteZ * demiLoin)
        q[3].offseted.set(x - avantX * pres - droiteX * pres, z - avantZ * pres - droiteZ * pres)
    }

    /** le flou en haut et en bas de l'image (vue du dessus) gênerait à hauteur d'homme : on l'ouvre */
    flouTroisieme()
    {
        const flou = this.game.rendering?.cheapDOFPass
        if(!flou?.start || !flou?.end)
            return
        const tps = this.tps
        if(tps.flouForce === tps.force)
            return
        if(!tps.flouBase)
            tps.flouBase = { start: flou.start.value, end: flou.end.value }
        tps.flouForce = tps.force
        // dans une salle, Salle.js a déjà ouvert le flou : on ne le referme pas
        const base = this.game.salle?.batiment ? { start: 0.6, end: 0.7 } : tps.flouBase
        flou.start.value = lerp(base.start, 0.6, tps.force)
        flou.end.value = lerp(base.end, 0.7, tps.force)
    }

    update()
    {
        // Gamepad Joystick map controls
        if(this.mode === View.MODE_DEFAULT && this.game.inputs.gamepad.joysticks.right.active && !this.cinematic.active)
        {
            this.tourner(- this.game.inputs.gamepad.joysticks.right.x * 2.4 * this.game.ticker.delta)
            this.incliner(- this.game.inputs.gamepad.joysticks.right.safeY * 0.6 * this.game.ticker.delta)
        }

        this.setOrbite()
        this.suivre()
        this.regarder()
        this.anticiper()
        
        // Focus point
        if(this.focusPoint.isTracking)
        {
            this.focusPoint.position.x = this.focusPoint.trackedPosition.x + this.avance.x
            this.focusPoint.position.z = this.focusPoint.trackedPosition.z + this.avance.z
        }

        if(this.focusPoint.magnet.active)
        {
            const magnetDelta = { x: this.focusPoint.trackedPosition.x - this.focusPoint.position.x, z: this.focusPoint.trackedPosition.z - this.focusPoint.position.z }
            const distanceToMagnet = Math.hypot(magnetDelta.x, magnetDelta.z)
            const magnetStrength = distanceToMagnet * this.focusPoint.magnet.multiplier
            this.focusPoint.position.x += magnetStrength * magnetDelta.x * this.game.ticker.delta
            this.focusPoint.position.z += magnetStrength * magnetDelta.z * this.game.ticker.delta
            // console.log(magnetStrength)
            

            // console.log('---')
            // console.log(distanceToMagnet)
            // console.log(magnetStrength)

        }

        const easing = remap(this.focusPoint.easing, 0, 1, 1, this.game.ticker.delta * 10)
        
        const newSmoothFocusPoint = this.focusPoint.smoothedPosition.clone().lerp(this.focusPoint.position, easing)

        // if(this.game.inputs.mode === Inputs.MODE_TOUCH && this.focusPoint.isTracking)
        // {
        //     if(this.focusPoint.isEased)
        //     {
        //         this.focusPoint.isEased = false
        //         gsap.to(this.focusPoint, { overwrite: true, easing: 0, duration: 1.5, ease: 'power4.out' })
        //     }
        // }
        // else
        // {
        //     if(!this.focusPoint.isEased)
        //     {
        //         this.focusPoint.isEased = true
        //         gsap.to(this.focusPoint, { overwrite: true, easing: 1, duration: 1.5, ease: 'power4.out' })
        //     }
        // }

        const smoothFocusPointDelta = newSmoothFocusPoint.clone().sub(this.focusPoint.smoothedPosition)
        const focusPointSpeed = Math.hypot(smoothFocusPointDelta.x, smoothFocusPointDelta.z) / this.game.ticker.delta
        this.focusPoint.smoothedPosition.copy(newSmoothFocusPoint)

        if(this.focusPoint.helper.visible)
            this.focusPoint.helper.position.copy(newSmoothFocusPoint)
        
        // Default mode
        if(this.mode === View.MODE_DEFAULT)
        {
            // Zoom
            if(this.zoom.toggle !== 0)
            {
                this.zoom.baseRatio += this.zoom.toggle * 0.01
                this.zoom.baseRatio = clamp(this.zoom.baseRatio, 0, 1)
            }

            const zoomSpeedRatio = smoothstep(focusPointSpeed, this.zoom.speedEdge.min, this.zoom.speedEdge.max)
            this.zoom.ratio = this.zoom.baseRatio

            if(this.focusPoint.isTracking && this.game.quality.level === 0)
                this.zoom.ratio += this.zoom.speedAmplitude * zoomSpeedRatio

            // Yani : dans une salle, la pièce tient dans l'écran : la caméra s'approche
            if(this.game.salle?.batiment)
                this.zoom.ratio = Math.max(this.zoom.ratio, 0.55)

            // Yani : en patins, la caméra recule avec la vitesse (à pied le zoom de base reste au-dessus de 0,3)
            const pieton = this.game.pieton
            if(this.focusPoint.isTracking && pieton?.actif && pieton.patins)
                this.zoom.ratio -= 0.3 * smoothstep(focusPointSpeed, 7, 14)

            this.zoom.smoothedRatio = lerp(this.zoom.smoothedRatio, this.zoom.ratio, this.game.ticker.delta * 10)
        }

        // Radius
        this.spherical.radius.edges = this.choisirDistance()
        const radiusMax = this.spherical.radius.edges.max + this.ratioOverflow * this.spherical.radius.nonIdealRatioOffset
        this.spherical.radius.current = lerp(this.spherical.radius.edges.min, radiusMax, 1 - this.zoom.smoothedRatio)
        // Yani : vue de départ, lancée à l'arrivée sur l'île (fin de l'intro)
        if(!this.depart.lance && !this.depart.fini && this.game.inputs.filters.has('wandering'))
        {
            this.depart.lance = true
            gsap.to(this.depart, { force: 1, duration: 1.75, ease: 'power2.inOut', overwrite: true })
        }
        // la voiture roule (clavier, manette, joystick), on descend : fin de la vue de départ
        if(this.depart.lance && !this.depart.fini && (this.game.pieton?.actif || this.game.physicalVehicle?.xzSpeed > 2))
            this.finirDepart()
        if(this.depart.force > 0)
            this.spherical.radius.current = lerp(this.spherical.radius.current, this.rayonDepart(), this.depart.force)
        this.spherical.offset.setFromSphericalCoords(this.spherical.radius.current, this.spherical.phi, this.spherical.theta)

        // Position
        this.position.copy(this.focusPoint.smoothedPosition).add(this.spherical.offset)

        // Default camera position
        this.delta = this.position.clone().sub(this.defaultCamera.position)
        this.defaultCamera.position.copy(this.position)

        // Default camera look at and roll
        this.defaultCamera.rotation.set(0, 0, 0)
        this.defaultCamera.lookAt(this.focusPoint.smoothedPosition)

        this.roll.velocity = - this.roll.value * this.roll.pullStrength * this.game.ticker.deltaScaled
        this.roll.speed += this.roll.velocity
        this.roll.value += this.roll.speed * this.game.ticker.deltaScaled
        this.roll.speed *= 1 - this.roll.damping * this.game.ticker.deltaScaled
        this.defaultCamera.rotation.z += this.roll.value

        // Yani : à pied, caméra à la troisième personne derrière le personnage (mélangée à la vue du dessus
        // pendant le passage voiture ↔ à pied)
        this.troisiemePersonne()

        // Cinematic
        if(this.cinematic.progress > 0)
        {
            this.cinematic.dummy.position.copy(this.cinematic.position)
            this.cinematic.dummy.lookAt(this.cinematic.target)
            this.defaultCamera.position.lerp(this.cinematic.dummy.position, this.cinematic.progress)
            this.defaultCamera.quaternion.slerp(this.cinematic.dummy.quaternion, this.cinematic.progress)
        }

        // Apply to final camera
        if(this.mode === View.MODE_DEFAULT)
        {
            this.camera.position.copy(this.defaultCamera.position)
            this.camera.quaternion.copy(this.defaultCamera.quaternion)
            // la vue de la troisième personne est mélangée à la vue du dessus : defaultCamera garde la pose
            // du dessus (la zone utile, l'herbe et les ombres se calculent dessus)
            // une cinématique (jumelles du belvédère) reprend la main sur les deux
            const force = this.tps.force * (1 - this.cinematic.progress)
            if(force > 0)
            {
                this.camera.position.lerp(this.tps.position, force)
                this.camera.quaternion.slerp(this.tps.quaternion, force)
            }
            const fov = lerp(this.fovIso, this.tps.fov, force)
            if(this.tps.fovAppliquee !== fov)
            {
                this.tps.fovAppliquee = fov
                this.camera.fov = fov
                this.camera.updateProjectionMatrix()
            }
        }
        else if(this.mode === View.MODE_FREE)
        {
            this.freeMode.update(this.game.ticker.delta)
            this.camera.position.copy(this.freeCamera.position)
            this.camera.quaternion.copy(this.freeCamera.quaternion)
        }

        // Yani (sprint 6) : voir loin quand la caméra basse est en hauteur (sommet du belvédère, butte de l'arbre,
        // campus, galerie du phare, jumelles) : 0 au ras du sol, 1 dès 5 m au-dessus des routes. Le brouillard (Fog.js), la distance
        // de rendu et le lointain (sources/yani/Lointain.js) suivent ; la molette recule aussi plus loin.
        this.majLoin()
        this.transparence.update(this)

        // Cameras matrices
        this.camera.updateMatrixWorld()
        this.defaultCamera.updateMatrixWorld()
        this.freeCamera.updateMatrixWorld()
        
        // Optimal area
        if(this.optimalArea.needsUpdate)
            this.optimalArea.update()
        
        this.optimalArea.position
            .copy(this.optimalArea.basePosition)
            .add(new THREE.Vector3(this.focusPoint.smoothedPosition.x, 0, this.focusPoint.smoothedPosition.z))

        for(const point of this.optimalArea.quad2)
        {
            point.offseted.x = point.base.x + this.focusPoint.position.x
            point.offseted.y = point.base.y + this.focusPoint.position.z
        }

        // Yani : en troisième personne, le champ au sol n'est plus celui de la vue du dessus : un trapèze
        // du personnage jusqu'au brouillard. Les zones (bâtiments, décor) s'affichent d'après lui, sinon
        // elles apparaissaient à 25 m devant soi.
        if(this.tps.force > 0.5)
            this.champTroisieme()

        // Helper
        if(this.optimalArea.quad2Helper && this.optimalArea.quad2Helper.visible)
        {
            const geometry = new LineGeometry()
            geometry.setPositions([
                this.optimalArea.quad2[0].offseted.x, 0.5, this.optimalArea.quad2[0].offseted.y,
                this.optimalArea.quad2[1].offseted.x, 0.5, this.optimalArea.quad2[1].offseted.y,
                this.optimalArea.quad2[2].offseted.x, 0.5, this.optimalArea.quad2[2].offseted.y,
                this.optimalArea.quad2[3].offseted.x, 0.5, this.optimalArea.quad2[3].offseted.y,
                this.optimalArea.quad2[0].offseted.x, 0.5, this.optimalArea.quad2[0].offseted.y,
            ])

            this.optimalArea.quad2Helper.geometry = geometry
        }

        // Speed lines
        this.speedLines.clipSpaceTarget.value.copy(this.speedLines.worldTarget)
        this.speedLines.clipSpaceTarget.value.project(this.camera)

        this.speedLines.smoothedStrength.value = lerp(this.speedLines.smoothedStrength.value, this.speedLines.strength, this.game.ticker.delta * 2)
    }
}