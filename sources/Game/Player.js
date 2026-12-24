import { Game } from './Game.js'
import gsap from 'gsap'
import { remapClamp, smallestAngle } from './utilities/maths.js'
import * as THREE from 'three/webgpu'
import { Inputs } from './Inputs/Inputs.js'
import { clamp } from 'three/src/math/MathUtils.js'
import { t } from '../yani/langue.js'
import { rayonRivage } from '../yani/rivage.js'

export class Player
{
    static STATE_DEFAULT = 1
    static STATE_LOCKED = 2

    constructor()
    {
        this.game = Game.getInstance()
        
        this.state = Player.STATE_DEFAULT
        this.accelerating = 0
        this.steering = 0
        this.boosting = 0
        this.braking = 0
        this.suspensions = ['low', 'low', 'low', 'low']

        const respawn = this.game.respawns.getDefault()

        this.position = respawn.position.clone()
        this.basePosition = this.position.clone()
        this.position2 = new THREE.Vector2(this.position.x, this.position.z)
        this.rotationY = 0

        this.setSounds()
        this.setInputs()
        this.setDistanceDriven()
        this.setUnstuck()
        // this.setBackWheel()
        this.setFlip()
        this.setTimePlayed()

        this.game.physicalVehicle.chassis.physical.initialState.position.x = respawn.position.x
        this.game.physicalVehicle.chassis.physical.initialState.position.y = respawn.position.y
        this.game.physicalVehicle.chassis.physical.initialState.position.z = respawn.position.z
        this.game.physicalVehicle.moveTo(respawn.position, respawn.rotation)

        this.game.ticker.events.on('tick', () =>
        {
            this.updatePrePhysics()
        }, 1)

        this.game.ticker.events.on('tick', () =>
        {
            this.updatePostPhysics()
        }, 6)
    }

    setSounds()
    {
        this.sounds = {}
        this.sounds.suspensions = this.game.audio.register({
            path: 'sounds/vehicle/suspensions/Robotic_Lifeforms_2_-_Air_Source_-_Piston_Studio_Chair_07.mp3',
            autoplay: false,
            loop: false,
            volume: 0.4,
            antiSpam: 0.1,
            onPlay: (item, count) =>
            {
                item.volume = 0.3 + count * 0.08
                item.rate = 0.9 + Math.random() * 0.2
            }
        })
        this.sounds.honk = this.game.audio.register(
        {
            path: 'sounds/vehicle/honk/Car Horn Long 4.mp3',
            autoplay: true,
            loop: true,
            volume: 0.4,
            antiSpam: 0.1,
            onPlaying: (item) =>
            {
                item.volume = this.game.inputs.actions.get('honk').active ? 0.5 : 0
            }
        })
        this.sounds.spring1 = this.game.audio.register({
            path: 'sounds/vehicle/springs/HandleSqueak_BW.60329.mp3',
            autoplay: false,
            loop: false,
            volume: 0.4,
            antiSpam: 1,
            onPlay: (item, count) =>
            {
                item.volume = 0.05 + count * 0.02
                item.rate = 1 + Math.random() * 0.1
            }
        })
        this.sounds.spring2 = this.game.audio.register({
            path: 'sounds/vehicle/springs/SpringMetalMovements_1u54Y_01.mp3',
            autoplay: false,
            loop: false,
            volume: 0.4,
            antiSpam: 0.2,
            onPlay: (item, count) =>
            {
                item.volume = 0.05 + count * 0.1
                item.rate = 0.9 + Math.random() * 0.4
            }
        })

        // Wheels on floor
        {
            // Default pebbles
            this.game.audio.register({
                group: 'wheelsOnFloor',
                path: 'sounds/vehicle/floor/wheels-on-pebbles-road.mp3',
                autoplay: true,
                loop: true,
                volume: 0,
                onPlaying: (item) =>
                {
                    const defaultElevation = 1.08
                    const inAirEffect = remapClamp(Math.abs(this.game.physicalVehicle.position.y - defaultElevation), 0, 2, 1, 0)
                    const speedEffect = Math.min(1, this.game.physicalVehicle.xzSpeed * 0.1)
                    item.volume = inAirEffect * speedEffect * 0.25
                }
            })

            // Brake pebbles
            this.game.audio.register({
                group: 'wheelsOnFloor',
                path: 'sounds/vehicle/floor/Source Stone Loop Small Rubbing Pebbles On Concrete 02.mp3',
                autoplay: true,
                loop: true,
                volume: 0,
                onPlaying: (item) =>
                {
                    const directionRatio = (1 - Math.abs(this.game.physicalVehicle.forwardRatio)) * 0.6
                    
                    let brakeEffect = Math.max(directionRatio, this.game.player.braking) * this.game.physicalVehicle.xzSpeed * 0.15 * this.game.physicalVehicle.wheels.inContactCount / 4
                    brakeEffect = clamp(brakeEffect, 0, 1)

                    const volume = brakeEffect * 0.4
                    const delta = volume - item.volume

                    if(delta > 0)
                        item.volume += delta * this.game.ticker.deltaScaled * 20
                    else
                        item.volume += delta * this.game.ticker.deltaScaled * 5
                    
                    item.rate = 0.8
                }
            })
        }

        // Engine and speed
        {
            // Engine
            this.game.audio.register({
                path: 'sounds/vehicle/engine/muscle car engine loop idle.mp3',
                autoplay: true,
                loop: true,
                volume: 0,
                onPlaying: (item) =>
                {
                    const accelerating = Math.abs(this.game.player.accelerating) * 0.5
                    const boosting = this.game.player.boosting + 1
                    const volume = Math.max(0.05, accelerating * boosting * 0.8)
                    const delta = volume - item.volume
                    const easing = delta > 0 ? 10 : 2.5
                    
                    item.volume += delta * this.game.ticker.deltaScaled * easing

                    const rate = remapClamp(accelerating * boosting, 0, 1, 0.6, 1.1)
                    item.rate += (rate - item.rate) * this.game.ticker.deltaScaled * 5
                }
            })

            // Spin and wind
            this.game.audio.register({
                path: 'sounds/vehicle/spin/41051 Glass stone turning loop 09-full.mp3',
                autoplay: true,
                loop: true,
                volume: 0,
                onPlaying: (item) =>
                {
                    const speedEffect = clamp(this.game.physicalVehicle.xzSpeed * 0.1, 0, 1)
                    const volume = speedEffect * 0.3
                    const delta = volume - item.volume
                    const easing = delta > 0 ? 10 : 2.5
                    
                    item.volume += delta * this.game.ticker.deltaScaled * easing

                    const rate = remapClamp(speedEffect, 0, 1, 1, 2)
                    item.rate += (rate - item.rate) * this.game.ticker.deltaScaled * 5
                }
            })
        }

        // Boost
        this.game.audio.register({
            path: 'sounds/vehicle/energy/Energy_-_force_field_8_loop.mp3',
            autoplay: true,
            loop: true,
            volume: 0,
            onPlaying: (item) =>
            {
                const accelerating = 0.5 + Math.abs(this.game.player.accelerating) * 0.5
                const boosting = this.game.player.boosting
                const volume = accelerating * boosting * 0.3
                const delta = volume - item.volume
                const easing = delta > 0 ? 10 : 1
                
                item.volume += delta * this.game.ticker.deltaScaled * easing

                const rate = 0.95 + Math.abs(this.game.player.accelerating) * 2
                item.rate += (rate - item.rate) * this.game.ticker.deltaScaled * 5
            }
        })
    }

    setInputs()
    {
        this.game.inputs.addActions([
            { name: 'forward',               categories: [ 'wandering', 'racing', 'cinematic' ], keys: [ 'Keyboard.ArrowUp', 'Keyboard.KeyW', 'Gamepad.up', 'Gamepad.r2' ] },
            { name: 'right',                 categories: [ 'wandering', 'racing', 'cinematic' ], keys: [ 'Keyboard.ArrowRight', 'Keyboard.KeyD', 'Gamepad.right' ] },
            { name: 'backward',              categories: [ 'wandering', 'racing', 'cinematic' ], keys: [ 'Keyboard.ArrowDown', 'Keyboard.KeyS', 'Gamepad.down', 'Gamepad.l2' ] },
            { name: 'left',                  categories: [ 'wandering', 'racing', 'cinematic' ], keys: [ 'Keyboard.ArrowLeft', 'Keyboard.KeyA', 'Gamepad.left' ] },
            { name: 'boost',                 categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.ShiftLeft', 'Keyboard.ShiftRight', 'Gamepad.circle' ] },
            { name: 'brake',                 categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.KeyB', 'Keyboard.ControlLeft', 'Gamepad.square' ] },
            { name: 'respawn',               categories: [ 'wandering',                       ], keys: [ 'Keyboard.KeyR', 'Gamepad.select' ] },
            { name: 'suspensions',           categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.Numpad5', 'Keyboard.Space', 'Gamepad.triangle' ] },
            { name: 'suspensionsFront',      categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.Numpad8' ] },
            { name: 'suspensionsBack',       categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.Numpad2' ] },
            { name: 'suspensionsRight',      categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.Numpad6', 'Gamepad.r1' ] },
            { name: 'suspensionsLeft',       categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.Numpad4', 'Gamepad.l1' ] },
            { name: 'suspensionsFrontLeft',  categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.Numpad7', 'Keyboard.Digit2' ] },
            { name: 'suspensionsFrontRight', categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.Numpad9', 'Keyboard.Digit3' ] },
            { name: 'suspensionsBackRight',  categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.Numpad3', 'Keyboard.Digit4' ] },
            { name: 'suspensionsBackLeft',   categories: [ 'wandering', 'racing'              ], keys: [ 'Keyboard.Numpad1', 'Keyboard.Digit1' ] },
            { name: 'interact',              categories: [ 'wandering', 'racing', 'cinematic' ], keys: [ 'Keyboard.Enter', 'Keyboard.KeyE', 'Gamepad.cross' ] },
            { name: 'honk',                  categories: [ 'wandering', 'racing', 'cinematic' ], keys: [ 'Keyboard.KeyH', 'Gamepad.l3' ] },
        ])

        // Respawn
        this.game.inputs.events.on('respawn', (action) =>
        {
            if(this.state !== Player.STATE_DEFAULT)
                return

            if(action.active)
            {
                this.respawn()
            }
        })

        // Honk
        this.game.inputs.events.on('honk', (action) =>
        {
            if(action.active)
                this.honk()
        })

        // Suspensions
        const suspensionsUpdate = () =>
        {
            if(this.state !== Player.STATE_DEFAULT || this.game.pieton?.actif)
                return

            const activeSuspensions = [
                this.game.inputs.actions.get('suspensions').active || this.game.inputs.actions.get('suspensionsFront').active || this.game.inputs.actions.get('suspensionsRight').active || this.game.inputs.actions.get('suspensionsFrontRight').active, // front right
                this.game.inputs.actions.get('suspensions').active || this.game.inputs.actions.get('suspensionsFront').active || this.game.inputs.actions.get('suspensionsLeft').active || this.game.inputs.actions.get('suspensionsFrontLeft').active, // front left
                this.game.inputs.actions.get('suspensions').active || this.game.inputs.actions.get('suspensionsBack').active || this.game.inputs.actions.get('suspensionsRight').active || this.game.inputs.actions.get('suspensionsBackRight').active, // back right
                this.game.inputs.actions.get('suspensions').active || this.game.inputs.actions.get('suspensionsBack').active || this.game.inputs.actions.get('suspensionsLeft').active || this.game.inputs.actions.get('suspensionsBackLeft').active, // back left
            ]

            const activeState = this.game.inputs.actions.get('suspensions').active ? 'high' : 'mid' // high = jump, mid = lowride

            for(let i = 0; i < 4; i++)
                this.suspensions[i] = activeSuspensions[i] ? activeState : 'low'

            const activeCount = activeSuspensions[0] + activeSuspensions[1] + activeSuspensions[2] + activeSuspensions[3]
            

            if(activeCount)
            {
                // Sound
                this.sounds.suspensions.play(activeCount)

                // Not a jump => Achievement
                if(!this.game.inputs.actions.get('suspensions').active)
                    this.game.achievements.addProgress('suspensions')
            }
                
        }

        this.game.inputs.events.on('suspensions', suspensionsUpdate)
        this.game.inputs.events.on('suspensionsFront', suspensionsUpdate)
        this.game.inputs.events.on('suspensionsBack', suspensionsUpdate)
        this.game.inputs.events.on('suspensionsRight', suspensionsUpdate)
        this.game.inputs.events.on('suspensionsLeft', suspensionsUpdate)
        this.game.inputs.events.on('suspensionsFrontLeft', suspensionsUpdate)
        this.game.inputs.events.on('suspensionsFrontRight', suspensionsUpdate)
        this.game.inputs.events.on('suspensionsBackRight', suspensionsUpdate)
        this.game.inputs.events.on('suspensionsBackLeft', suspensionsUpdate)

        // Yani : au tactile, le bouton « Sauter » passe par l'action « suspensions » (sources/yani/Tactile.js) ;
        // l'ancien « toucher la voiture pour sauter » est retiré
    }

    setDistanceDriven()
    {
        this.distanceDriven = {}

        const localDistanceDriven = localStorage.getItem('distanceDriven')
        this.distanceDriven.value = localDistanceDriven ? parseInt(localDistanceDriven) : 0
        this.distanceDriven.floored = Math.floor(this.distanceDriven.value)
        this.distanceDriven.reset = () =>
        {
            localStorage.removeItem('distanceDriven')
            this.distanceDriven.value = 0
            this.distanceDriven.floored = 0
        }
        
    }

    setUnstuck()
    {
        this.unstuck = {}
        this.unstuck.duration = 3
        this.unstuck.delay = null

        this.game.physicalVehicle.events.on('rightSideUp', () =>
        {
            // Reset delay
            if(this.unstuck.delay)
                this.unstuck.delay.kill()
        })

        const waitAndTest = () =>
        {
            this.unstuck.delay = gsap.delayedCall(this.unstuck.duration, () =>
            {
                this.unstuck.delay = null

                if(this.state !== Player.STATE_DEFAULT)
                    return

                // Still upside down => Flip back
                if(this.game.physicalVehicle.upsideDown.active)
                {
                    this.game.physicalVehicle.flip.jump()
                    
                    // Sound
                    this.sounds.suspensions.play(4)

                    // Achievement
                    if(this.game.physicalVehicle.upsideDown.ratio > 0.75)
                        this.game.achievements.setProgress('upsideDown', 1)

                    // Again in case it didn't work
                    waitAndTest()
                }
            })
        }

        this.game.physicalVehicle.events.on('upsideDown', (ratio) =>
        {
            // Reset delay
            if(this.unstuck.delay)
                this.unstuck.delay.kill()

            // Wait a moment
            waitAndTest()
        })

        this.game.physicalVehicle.events.on('stuck', () =>
        {
            this.game.inputs.interactiveButtons.addItems(['unstuck'])
        })

        this.game.physicalVehicle.events.on('unstuck', () =>
        {
            this.game.inputs.interactiveButtons.removeItems(['unstuck'])
        })

        this.game.inputs.interactiveButtons.events.on('unstuck', () =>
        {
            this.game.inputs.interactiveButtons.removeItems(['unstuck'])
            this.respawn()
        })
    }

    // setBackWheel()
    // {
    //     let delay = null
    //     let startTime = null

    //     this.game.physicalVehicle.events.on('backWheel', (_active) =>
    //     {
    //         if(_active)
    //         {
    //             startTime = this.game.ticker.elapsed

    //             if(delay)
    //             {
    //                 delay.kill()
    //                 delay = null
    //             }
    //         }
    //         else
    //         {
    //             delay = gsap.delayedCall(0.1, () =>
    //             {
    //                 delay = null

    //                 const duration = this.game.ticker.elapsed - startTime

    //                 if(duration > 5)
    //                     this.game.achievements.setProgress('backWheel', 1)
    //             })
    //         }
    //     })
    // }

    setFlip()
    {
        this.game.physicalVehicle.events.on('flip', (direction) =>
        {
            if(direction > 0)
                this.game.achievements.setProgress('frontFlip', 1)
            else
                this.game.achievements.setProgress('backFlip', 1)
        })
    }

    setTimePlayed()
    {
        const localTimePlayed = localStorage.getItem('timePlayed')
        this.timePlayed = {}
        this.timePlayed.all = localTimePlayed ? parseFloat(localTimePlayed) : 0
        this.timePlayed.session = 0
        this.timePlayed.achieved = false

        setInterval(() =>
        {
            localStorage.setItem('timePlayed', this.timePlayed.all)
        }, 1000)
    }

    respawn(respawnName = null, callback = null)
    {
        this.game.overlay.show(() =>
        {
            if(typeof callback === 'function')
                callback()

            // Find respawn
            let respawn = respawnName ? this.game.respawns.getByName(respawnName) : this.game.respawns.getClosest(this.position)

            // Yani : une place libre près du point (pas sur une voiture garée du paddock)
            const position = this.game.map?.arrivees?.degager(respawn.position, respawn.rotation) ?? respawn.position

            // Update physical vehicle
            this.game.physicalVehicle.moveTo(
                position,
                respawn.rotation
            )
            this.game.pieton?.teleporter(position, respawn.rotation)
            
            this.state = Player.STATE_DEFAULT
            this.game.overlay.hide()
        })
    }

    /**
     * Yani : à l'arrivée sur l'île, la caméra cadre aussi le livre du CV (avant : le panneau) (audit du 19/12, priorité 2 : il était
     * coupé dans le coin de l'écran). Le point visé glisse de la voiture vers le panneau quand on clique sur
     * « Jouer », puis revient sur la voiture à mesure qu'elle s'éloigne du départ (10 m) ou qu'on descend.
     */
    cadrerDepart()
    {
        const g = this.game
        if(this.cadrage === null)
            return
        if(this.cadrage === undefined)
        {
            const depart = g.respawns?.getByName('landing')
            const cv = g.world?.batiments?.items.get('cv')
            if(!depart || !cv)
                return
            // seulement au premier départ, voiture sur sa place (pas après un changement de langue, par exemple)
            if(Math.hypot(this.position.x - depart.position.x, this.position.z - depart.position.z) > 3)
            {
                this.cadrage = null
                return
            }
            this.cadrage = { origine: this.position.clone(), cible: cv.centre.clone(), force: 0, part: 0.55 }
        }
        const c = this.cadrage
        // l'intro passée (Reveal, étape 1 et plus), le cadrage monte en 1,5 s
        const parti = (g.reveal?.step ?? 0) >= 1
        const eloigne = Math.hypot(this.position.x - c.origine.x, this.position.z - c.origine.z)
        const voulu = parti && !g.pieton?.actif ? THREE.MathUtils.clamp(1 - eloigne / 10, 0, 1) : 0
        c.force += (voulu - c.force) * Math.min(1, g.ticker.delta * (voulu > c.force ? 1.8 : 4))
        if(parti && voulu === 0 && c.force < 0.01)
        {
            this.cadrage = null
            return
        }
        const k = c.force * c.part
        g.view.focusPoint.trackedPosition.x += (c.cible.x - c.origine.x) * k
        g.view.focusPoint.trackedPosition.z += (c.cible.z - c.origine.z) * k
    }

    /**
     * Yani : tout droit depuis le départ, on finissait à l'arrêt contre un rocher du chenal nord, sans savoir
     * si on était coincé (audit du 19/12, bug 1). Sur toute l'île : une voiture à l'arrêt (ou qui patine) dans
     * l'eau plus de 1,2 s revient, après un fondu comme la téléportation, sur la rive la plus proche, le
     * nez vers la terre. Le pilote auto a son propre dégagement : on le laisse faire.
     */
    surveillerEau()
    {
        const g = this.game
        const eau = this.eau ??= { depuis: 0, occupe: false, compte: 0 }
        const voiture = g.physicalVehicle
        const libre = this.state === Player.STATE_DEFAULT && !g.pieton?.actif && !g.salle?.batiment
            && !g.autopilote?.actif && !this.retourDuLarge && !eau.occupe && g.inputs.filters.has('wandering')
        if(!libre || !g.RAPIER || !g.water)
        {
            eau.depuis = 0
            return
        }
        // le sol sous la voiture, une image sur quatre
        if(eau.compte++ % 4 === 0)
        {
            // roues sous la surface (la voiture posée sur un sol à 0 a son centre à 1,09 m), ou sol noyé sous
            // la voiture (le rayon peut toucher le haut d'un rocher : d'où le premier test)
            const sol = this.solSous(voiture.position.x, voiture.position.z)
            eau.dedans = voiture.position.y < g.water.surfaceElevation + 1.05
                || (sol !== null && sol < g.water.surfaceElevation - 0.12)
        }
        if(!eau.dedans || voiture.xzSpeed > 1.2)
        {
            eau.depuis = 0
            return
        }
        eau.depuis += g.ticker.delta
        if(eau.depuis < 1.2)
            return

        const arrivee = this.riveProche(voiture.position)
        eau.depuis = 0
        if(!arrivee)
            return
        eau.occupe = true
        g.pieton?.montrerIndice(t({ fr: 'Dans l\'eau : retour sur la terre ferme', en: 'In the water: back on dry land' }), 2.5)
        g.overlay.show(() =>
        {
            voiture.moveTo(arrivee.position, arrivee.rotation)
            this.state = Player.STATE_DEFAULT
            g.overlay.hide()
            setTimeout(() => { eau.occupe = false }, 1500)
        })
    }

    /** hauteur du sol fixe (terrain, ponts, dalles) sous (x, z), ou null */
    solSous(x, z)
    {
        const g = this.game
        const RAPIER = g.RAPIER
        const corps = g.physicalVehicle.chassis?.physical?.body
        const fixe = (collider) => !!collider.parent()?.isFixed()
        const touche = g.physics.world.castRay(new RAPIER.Ray({ x, y: 40, z }, { x: 0, y: - 1, z: 0 }), 80, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, g.physics.categories.object, undefined, corps, fixe)
        return touche ? 40 - touche.timeOfImpact : null
    }

    /** la place de terre ferme la plus proche, dégagée pour la voiture, tournée vers l'intérieur des terres */
    riveProche(depart)
    {
        const g = this.game
        const RAPIER = g.RAPIER
        const monde = g.physics.world
        const niveau = g.water.surfaceElevation + 0.3
        const corps = g.physicalVehicle.chassis?.physical?.body
        const fixe = (collider) => !!collider.parent()?.isFixed()
        const boule = new RAPIER.Ball(1.5)
        const libre = (x, y, z) => !monde.intersectionWithShape({ x, y: y + 1.75, z }, { x: 0, y: 0, z: 0, w: 1 }, boule, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, g.physics.categories.object, undefined, corps, fixe)
        for(let r = 3; r <= 45; r += 2)
        {
            const n = Math.max(12, Math.round(r * 2.2))
            let meilleur = null
            for(let k = 0; k < n; k++)
            {
                const a = k / n * Math.PI * 2
                const dx = Math.cos(a), dz = Math.sin(a)
                const x = depart.x + dx * r, z = depart.z + dz * r
                const sol = this.solSous(x, z)
                if(sol === null || sol < niveau)
                    continue
                // 2,5 m plus loin, toujours sur la terre : on ne se pose pas au ras de l'eau
                const x2 = x + dx * 2.5, z2 = z + dz * 2.5
                const sol2 = this.solSous(x2, z2)
                if(sol2 === null || sol2 < niveau || Math.abs(sol2 - sol) > 1.2)
                    continue
                if(!libre(x2, sol2, z2))
                    continue
                // à distance égale, on garde la direction la plus proche du cap de la voiture
                const avant = g.physicalVehicle.forward
                const score = dx * avant.x + dz * avant.z
                if(!meilleur || score > meilleur.score)
                    meilleur = { score, position: new THREE.Vector3(x2, sol2 + 1.0, z2), rotation: Math.atan2(- dz, dx) }
            }
            if(meilleur)
                return meilleur
        }
        return null
    }

    die()
    {
        this.state = Player.STATE_LOCKED
        
        gsap.delayedCall(2, () =>
        {
            this.respawn(null, () =>
            {
                this.state = Player.STATE_DEFAULT
            })
        })
    }

    honk()
    {
        // à pied, L3 sert aux patins : la voiture ne klaxonne pas toute seule
        if(this.game.pieton?.actif)
            return

        // Suspensions
        const randomWheelIndex = Math.floor(Math.random() * 4)
        const previousState = this.suspensions[randomWheelIndex]
        this.suspensions[ randomWheelIndex ] = 'mid'

        gsap.delayedCall(0.15, () =>
        {
            if(this.suspensions[ randomWheelIndex ] === 'mid')
            {
                this.suspensions[ randomWheelIndex ] = previousState
            }
        })

        // Achievement
        this.game.achievements.addProgress('honk')
    }

    updatePrePhysics()
    {
        this.accelerating = 0
        this.steering = 0
        this.boosting = 0
        this.braking = 0

        // à pied : la voiture reste à l'arrêt, le piéton prend les commandes
        if(this.game.pieton?.actif)
        {
            this.game.pieton.updatePrePhysics()
            return
        }

        if(this.state !== Player.STATE_DEFAULT)
            return

        /**
         * Accelerating
         */
        if(this.game.inputs.actions.get('forward').active)
            this.accelerating += this.game.inputs.actions.get('forward').value

        if(this.game.inputs.actions.get('backward').active)
            this.accelerating -= this.game.inputs.actions.get('backward').value

        // Yani : joystick tactile, le haut accélère, le bas freine puis recule
        const tactile = this.game.inputs.tactile
        const joystick = tactile?.actif ? tactile.sortieCarree() : null
        if(joystick && this.accelerating === 0)
            this.accelerating = joystick.y

        /**
         * Boosting
         */
        if(this.game.inputs.actions.get('boost').active)
            this.boosting = 1

        /**
         * Braking
         */
        if(this.game.inputs.actions.get('brake').active)
        {
            this.accelerating = 0
            this.braking = 1
        }

        /**
         * Steering
         */
        // Left / right actions
        if(this.game.inputs.actions.get('right').active)
            this.steering -= 1
        if(this.game.inputs.actions.get('left').active)
            this.steering += 1

        // Gamepad joystick
        if(this.steering === 0 && this.game.inputs.gamepad.joysticks.left.active)
            this.steering = - this.game.inputs.gamepad.joysticks.left.safeX

        // Yani : joystick tactile, gauche et droite tournent
        if(this.steering === 0 && joystick)
            this.steering = - joystick.x
    }

    updatePostPhysics()
    {
        // Position (le piéton quand on est à pied)
        this.game.pieton?.updatePostPhysics()
        this.position.copy(this.game.pieton?.actif ? this.game.pieton.position : this.game.physicalVehicle.position)
        this.position2.set(this.position.x, this.position.z)
        
        // View > Focus point
        this.game.view.focusPoint.trackedPosition.copy(this.position)
        this.cadrerDepart()

        // View > Speed lines
        const pieton = this.game.pieton
        // Yani : « Mouvements réduits » du menu coupe aussi les traits de vitesse (Conduite.reduits)
        if(this.game.conduite?.reduits)
            this.game.view.speedLines.strength = 0
        else if(this.boosting && this.accelerating && this.game.physicalVehicle.speed > 12)
            this.game.view.speedLines.strength = 1
        // Yani : en patins aussi, au-delà de la course à pied (vitesse interne : la moitié de la vitesse à l'écran)
        else if(pieton?.actif && pieton.patins && pieton.auSol)
            this.game.view.speedLines.strength = Math.min(0.75, Math.max(0, (Math.hypot(pieton.vitesse.x, pieton.vitesse.z) - 5.4) / 2.5))
        else
            this.game.view.speedLines.strength = 0

        this.game.view.speedLines.worldTarget.copy(this.position)

        // Tracks > Focus point
        this.game.tracks.focusPoint.set(this.position.x, this.position.z)

        // Inputs touch joystick
        this.rotationY = Math.atan2(this.game.physicalVehicle.forward.z, this.game.physicalVehicle.forward.x)
        this.game.inputs.nipple.setCoordinates(this.position.x, this.position.y, this.position.z, this.rotationY)

        // Sound
        if(this.game.physicalVehicle.wheels.justTouchedCount > 1)
        {
            this.sounds.spring1.play(this.game.physicalVehicle.wheels.justTouchedCount)
            this.sounds.spring2.play(this.game.physicalVehicle.wheels.justTouchedCount)
        }

        // Time played
        this.timePlayed.all += this.game.ticker.delta
        this.timePlayed.session += this.game.ticker.delta

        if(!this.timePlayed.achieved && this.timePlayed.session > this.game.dayCycles.duration)
        {
            this.timePlayed.achieved = true
            this.game.achievements.setProgress('fullDay', 1)
        }

        // Yani : distance au rivage, en « rayons d'île » (superellipse de blender/layout.json : 1 = le bord)
        // (les îlots de l'archipel comptent comme l'île : sources/yani/rivage.js)
        const rayonIle = rayonRivage(this.position.x, this.position.z)

        // Sea achievement (« en voiture », dit le succès)
        if(rayonIle > 1.2 && !this.game.pieton?.actif)
            this.game.achievements.setProgress('sea', 1)

        // Yani : pas de bord du monde, on roulait sur le fond de la mer sans fin. Au-delà d'environ
        // 35 m du rivage, fondu et retour au point de réapparition le plus proche, avec un mot.
        if(rayonIle > 1.42 && !this.retourDuLarge && this.state === Player.STATE_DEFAULT)
        {
            this.retourDuLarge = true
            this.game.pieton?.montrerIndice(t({ fr: 'Trop loin en mer : retour sur l\'île', en: 'Too far out at sea: back to the island' }), 3)
            this.respawn(null, () => { this.retourDuLarge = false })
        }

        // Yani : voiture arrêtée dans l'eau (chenal, étang, bord de mer) : retour sur la terre ferme
        this.surveillerEau()

        // Go high achievements
        const elevation = Math.floor(this.position.y)
        if(this.game.achievements.groups.get('goHigh') && elevation > this.game.achievements.groups.get('goHigh').progress)
            this.game.achievements.setProgress('goHigh', elevation)

        // // Speed achievement
        // const speedKmPerHour = Math.floor(this.game.physicalVehicle.xzSpeed / 1000 * 3600)

        // if(this.game.achievements.groups.get('speed') && speedKmPerHour > this.game.achievements.groups.get('speed').progress)
        //     this.game.achievements.setProgress('speed', speedKmPerHour)

        // Distance driven
        this.distanceDriven.value += this.game.physicalVehicle.xzSpeed * this.game.ticker.deltaScaled
        const flooredDistanceDriven = Math.floor(this.distanceDriven.value)

        if(flooredDistanceDriven !== this.distanceDriven.floored)
        {
            localStorage.setItem('distanceDriven', flooredDistanceDriven)
            this.distanceDriven.floored = flooredDistanceDriven
        }
        
        // Achievement
        const distanceDrivenKm = Math.floor(this.distanceDriven.value / 1000)

        if(this.game.achievements.groups.get('distanceDriven') && distanceDrivenKm > this.game.achievements.groups.get('distanceDriven').progress)
        {
            this.game.achievements.setProgress('distanceDriven', distanceDrivenKm)

        }
    }
}