import * as THREE from 'three/webgpu'
import { Game } from '../Game.js'
import { Events } from '../Events.js'
import { lerp, remap, remapClamp, smallestAngle } from '../utilities/maths.js'

export class PhysicsVehicle
{
    constructor()
    {
        this.game = Game.getInstance()

        this.events = new Events()

        this.steeringAmplitude = 0.5
        this.engineForceAmplitude = 300
        // Yani : turbo moins brutal, force ×2 au lieu de ×3, et plafonné : environ 1,45 fois la
        // vitesse normale (28 u/s à l'écran contre 20), au lieu de 35 à 40 sans vrai plafond
        this.boostMultiplier = 1
        this.topSpeed = 5
        this.topSpeedBoost = 8
        this.brakeAmplitude = 35
        this.idleBrake = 0.06
        this.reverseBrake = 0.4
        // Yani : aides à la tenue dans les reliefs (limiteTurbo, stabiliser) ; false pour comparer en test
        this.aides = true

        this.sideward = new THREE.Vector3(0, 0, 1)
        this.upward = new THREE.Vector3(0, 1, 0)
        this.forward = new THREE.Vector3(1, 0, 0)
        this.position = new THREE.Vector3(0, 4, 0)
        this.quaternion = new THREE.Quaternion()
        this.velocity = new THREE.Vector3()
        this.direction = this.forward.clone()
        this.speed = 0
        this.suspensionsHeights = {
            low: 0.88,
            mid: 1.23,
            high: 1.63
        }
        this.suspensionsStiffness = {
            low: 20,
            mid: 30,
            high: 40
        }

        // Debug
        if(this.game.debug.active)
        {
            this.debugPanel = this.game.physics.debugPanel.addFolder({
                title: 'Vehicle',
                expanded: true,
            })

            this.debugPanel.addBinding(this, 'steeringAmplitude', { min: 0, max: Math.PI * 0.5, step: 0.01 })
            this.debugPanel.addBinding(this, 'engineForceAmplitude', { min: 1, max: 20, step: 1 })
            this.debugPanel.addBinding(this, 'boostMultiplier', { min: 1, max: 5, step: 0.01 })
            this.debugPanel.addBinding(this, 'topSpeed', { min: 0, max: 20, step: 0.1 })
            this.debugPanel.addBinding(this, 'topSpeedBoost', { min: 0, max: 20, step: 0.1 })
            this.debugPanel.addBinding(this, 'brakeAmplitude', { min: 0, max: 200, step: 0.01 })
            this.debugPanel.addBinding(this, 'idleBrake', { min: 0, max: 1, step: 0.001 })
            this.debugPanel.addBinding(this, 'reverseBrake', { min: 0, max: 1, step: 0.001 })

            this.debugPanel.addBinding(this.suspensionsHeights, 'low', { min: 0, max: 2, step: 0.01 })
            this.debugPanel.addBinding(this.suspensionsHeights, 'mid', { min: 0, max: 2, step: 0.01 })
            this.debugPanel.addBinding(this.suspensionsHeights, 'high', { min: 0, max: 2, step: 0.01 })

            this.debugPanel.addBinding(this.suspensionsStiffness, 'low', { min: 0, max: 100, step: 0.1 })
            this.debugPanel.addBinding(this.suspensionsStiffness, 'mid', { min: 0, max: 100, step: 0.1 })
            this.debugPanel.addBinding(this.suspensionsStiffness, 'high', { min: 0, max: 100, step: 0.1 })
        }

        this.setChassis()
        this.controller = this.game.physics.world.createVehicleController(this.chassis.physical.body)
        this.setWheels()
        this.setStop()
        this.setUpsideDown()
        this.setStuck()
        // this.setBackWheel()
        this.setFlip()

        this.game.ticker.events.on('tick', () =>
        {
            this.updatePrePhysics()
        }, 2)
        this.game.ticker.events.on('tick', () =>
        {
            this.updatePostPhysics()
        }, 5)
    }

    setChassis()
    {
        this.chassis = {}
        const object = this.game.objects.add(null, {
            type: 'dynamic',
            position: this.position,
            friction: 0.4,
            rotation: new THREE.Quaternion().setFromAxisAngle(new THREE.Euler(0, 1, 0), Math.PI * 0),
            colliders: [
                { shape: 'cuboid', mass: 2.5, parameters: [ 1.3, 0.4, 0.85 ], position: { x: 0, y: -0.1, z: 0 }, centerOfMass: { x: 0, y: -0.5, z: 0 } }, // Main
                { shape: 'cuboid', mass: 0, parameters: [ 0.5, 0.15, 0.65 ], position: { x: 0, y: 0.4, z: 0 } }, // Top
                { shape: 'cuboid', mass: 0, parameters: [ 1.5, 0.5, 0.9 ], position: { x: 0.1, y: -0.2, z: 0 }, category: 'bumper' }, // Bumper
            ],
            canSleep: false,
            waterGravityMultiplier: 0,
            onCollision: (force, position) =>
            {
                this.game.audio.groups.get('hitDefault').playRandomNext(force, position)
            }
        })
        this.chassis.physical = object.physical
        this.chassis.mass = this.chassis.physical.body.mass()
    }

    setWheels()
    {
        // Setup
        this.wheels = {}
        this.wheels.inContactCount = 0
        this.wheels.justTouchedCount = 0
        this.wheels.items = []

        // Create wheels
        for(let i = 0; i < 4; i++)
        {
            const wheel = {}

            wheel.inContact = false
            wheel.contactPoint = null
            wheel.suspensionLength = null
            wheel.suspensionState = 'low'
            wheel.lastTouchTime = this.game.ticker.elapsed

            // Default wheel with random parameters
            this.controller.addWheel(new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(), 1, 1)

            // Base position
            wheel.basePosition = new THREE.Vector3()

            this.wheels.items.push(wheel)
        }

        // Settings
        this.wheels.settings = {
            offset: { x: 0.90, y: 0, z: 0.75 },
            radius: 0.4,
            directionCs: { x: 0, y: -1, z: 0 },
            axleCs: { x: 0, y: 0, z: 1 },
            frictionSlip: 0.9,
            // Yani : adhérence des roues arrière relative aux roues avant, en long et de côté (coupé drift < 1)
            adherenceArriere: 1,
            maxSuspensionForce: 150,
            maxSuspensionTravel: 2,
            sideFrictionStiffness: 3,
            suspensionCompression: 10,
            suspensionRelaxation: 2.7,
            suspensionStiffness: 25,
        }

        this.wheels.updateSettings = () =>
        {
            this.wheels.perimeter = this.wheels.settings.radius * Math.PI * 2

            const wheelsPositions = [
                new THREE.Vector3(  this.wheels.settings.offset.x, this.wheels.settings.offset.y,   this.wheels.settings.offset.z),
                new THREE.Vector3(  this.wheels.settings.offset.x, this.wheels.settings.offset.y, - this.wheels.settings.offset.z),
                new THREE.Vector3(- this.wheels.settings.offset.x, this.wheels.settings.offset.y,   this.wheels.settings.offset.z),
                new THREE.Vector3(- this.wheels.settings.offset.x, this.wheels.settings.offset.y, - this.wheels.settings.offset.z),
            ]
            
            let i = 0
            for(const wheel of this.wheels.items)
            {
                wheel.basePosition.copy(wheelsPositions[i])
                
                this.controller.setWheelDirectionCs(i, this.wheels.settings.directionCs)
                this.controller.setWheelAxleCs(i, this.wheels.settings.axleCs)
                this.controller.setWheelRadius(i, this.wheels.settings.radius)
                this.controller.setWheelChassisConnectionPointCs(i, wheel.basePosition)
                this.controller.setWheelFrictionSlip(i, this.adherence(i))
                this.controller.setWheelMaxSuspensionForce(i, this.wheels.settings.maxSuspensionForce)
                this.controller.setWheelMaxSuspensionTravel(i, this.wheels.settings.maxSuspensionTravel)
                // Yani : l'arrière du coupé tient aussi moins de côté (adherenceArriere < 1)
                this.controller.setWheelSideFrictionStiffness(i, this.wheels.settings.sideFrictionStiffness * (i >= 2 ? this.wheels.settings.adherenceArriere : 1))
                this.controller.setWheelSuspensionCompression(i, this.wheels.settings.suspensionCompression)
                this.controller.setWheelSuspensionRelaxation(i, this.wheels.settings.suspensionRelaxation)

                i++
            }
        }

        this.wheels.updateSettings()

        // Debug
        if(this.game.debug.active)
        {
            this.debugPanel.addBlade({ view: 'separator' })
            this.debugPanel.addBinding(this.wheels.settings, 'offset', { min: -1, max: 2, step: 0.01 }).on('change', this.wheels.updateSettings)
            this.debugPanel.addBinding(this.wheels.settings, 'radius', { min: 0, max: 1, step: 0.01 }).on('change', this.wheels.updateSettings)
            this.debugPanel.addBinding(this.wheels.settings, 'frictionSlip', { min: 0, max: 1, step: 0.01 }).on('change', this.wheels.updateSettings)
            this.debugPanel.addBinding(this.wheels.settings, 'maxSuspensionForce', { min: 0, max: 1000, step: 1 }).on('change', this.wheels.updateSettings)
            this.debugPanel.addBinding(this.wheels.settings, 'maxSuspensionTravel', { min: 0, max: 2, step: 0.01 }).on('change', this.wheels.updateSettings)
            this.debugPanel.addBinding(this.wheels.settings, 'sideFrictionStiffness', { min: 0, max: 10, step: 0.01 }).on('change', this.wheels.updateSettings)
            this.debugPanel.addBinding(this.wheels.settings, 'suspensionCompression', { min: 0, max: 30, step: 0.01 }).on('change', this.wheels.updateSettings)
            this.debugPanel.addBinding(this.wheels.settings, 'suspensionRelaxation', { min: 0, max: 10, step: 0.01 }).on('change', this.wheels.updateSettings)
            this.debugPanel.addBinding(this.wheels.settings, 'suspensionStiffness', { min: 0, max: 100, step: 0.1 }).on('change', this.wheels.updateSettings)
        }
    }

    setStop()
    {
        this.stop = {}
        this.stop.active = true
        this.stop.lowThreshold = 0.04
        this.stop.highThreshold = 0.7

        this.stop.test = () =>
        {

            if(this.speed < this.stop.lowThreshold)
            {
                if(!this.stop.active)
                {
                    this.stop.active = true
                    this.events.trigger('stop')
                }
            }
            else if(this.speed > this.stop.highThreshold)
            {
                if(this.stop.active)
                {
                    this.stop.active = false
                    this.events.trigger('start')
                }
            }
        }
    }

    setUpsideDown()
    {
        this.upsideDown = {}
        this.upsideDown.active = false
        this.upsideDown.ratio = 0
        this.upsideDown.threshold = 0.3

        this.upsideDown.test = () =>
        {
            this.upsideDown.ratio = this.upward.dot(new THREE.Vector3(0, - 1, 0)) * 0.5 + 0.5

            if(this.upsideDown.ratio > this.upsideDown.threshold)
            {
                if(!this.upsideDown.active)
                {
                    this.upsideDown.active = true
                    this.events.trigger('upsideDown', [ this.upsideDown.ratio ])
                }
            }
            else
            {
                if(this.upsideDown.active)
                {
                    this.upsideDown.active = false
                    this.events.trigger('rightSideUp')
                }
            }
        }
    }

    setStuck()
    {
        this.stuck = {}
        this.stuck.durationTest = 3
        this.stuck.durationSaved = 0
        this.stuck.savedItems = []
        this.stuck.distance = 0
        this.stuck.distanceThreshold = 0.5
        this.stuck.active = false

        this.stuck.accumulate = (traveled, time) =>
        {
            this.stuck.savedItems.unshift([traveled, time])
            this.stuck.distance = 0
            this.stuck.durationSaved = 0

            for(let i = 0; i < this.stuck.savedItems.length; i++)
            {
                const item = this.stuck.savedItems[i]

                if(this.stuck.durationSaved >= this.stuck.durationTest)
                {
                    this.stuck.savedItems.splice(i)
                    break
                }
                else
                {
                    this.stuck.distance += item[0]
                    this.stuck.durationSaved += item[1]
                }
            }
        }

        this.stuck.test = () =>
        {
            if(this.stuck.durationSaved >= this.stuck.durationTest && this.stuck.distance < this.stuck.distanceThreshold)
            {
                if(!this.stuck.active)
                {
                    this.stuck.active = true
                    this.events.trigger('stuck')
                }
            }
            else
            {
                if(this.stuck.active)
                {
                    this.stuck.active = false
                    this.events.trigger('unstuck')
                }
            }
        }
    }

    // setBackWheel()
    // {
    //     this.backWheel = {}
    //     this.backWheel.active = false
    //     this.backWheel.test = () =>
    //     {
    //         if(
    //             this.zRotation > 1 && this.zRotation < 1.7 &&
    //             this.wheels.items[2].inContact && this.wheels.items[3].inContact
    //         )
    //         {
    //             if(!this.backWheel.active)
    //             {
    //                 this.backWheel.active = true
    //                 this.events.trigger('backWheel', [ this.backWheel.active ])
    //             }
    //         }
    //         else
    //         {
    //             if(this.backWheel.active)
    //             {
    //                 this.backWheel.active = false
    //                 this.events.trigger('backWheel', [ this.backWheel.active ])
    //             }
    //         }
    //     }
    // }

    setFlip()
    {
        this.flip = {}
        this.flip.force = 5
        let inAir = false
        
        let previousXAngle = 0
        let accumulatedXAngle = 0

        let previousZAngle = 0
        let accumulatedZAngle = 0

        this.flip.test = () =>
        {
            // Every wheel stop touching
            if(this.wheels.inContactCount === 0)
            {
                // Wasn't in the air => Start
                if(!inAir)
                {
                    inAir = true
                    
                    previousXAngle = this.xRotation
                    accumulatedXAngle = 0
                    
                    previousZAngle = this.zRotation
                    accumulatedZAngle = 0
                }
            }

            // 4 wheels are touching
            if(this.wheels.inContactCount >= 4)
            {
                // Was in the air => stop
                if(inAir)
                {
                    inAir = false

                    if(
                        Math.abs(accumulatedXAngle) < 1 &&
                        Math.abs(accumulatedZAngle) > 5
                    )
                    {
                        this.events.trigger('flip', [ Math.sign(accumulatedZAngle) ])
                    }
                }
            }
            else
            {
                if(inAir)
                {
                    accumulatedXAngle += smallestAngle(previousXAngle, this.xRotation)
                    previousXAngle = this.xRotation

                    accumulatedZAngle += smallestAngle(previousZAngle, this.zRotation)
                    previousZAngle = this.zRotation
                }
            }
        }

        this.flip.jump = () =>
        {
            accumulatedXAngle = 0
            accumulatedZAngle = 0

            const up = new THREE.Vector3(0, 1, 0)
            const sidewardDot = up.dot(this.sideward)
            const forwardDot = up.dot(this.forward)
            const upwarddDot = up.dot(this.upward)
            
            const sidewardAbsolute = Math.abs(sidewardDot)
            const forwardAbsolute = Math.abs(forwardDot)
            const upwarddAbsolute = Math.abs(upwarddDot)

            const impulse = new THREE.Vector3(0, 1, 0).multiplyScalar(this.flip.force * this.chassis.mass)
            this.chassis.physical.body.applyImpulse(impulse)

            // Upside down
            if(upwarddAbsolute > sidewardAbsolute && upwarddAbsolute > forwardAbsolute)
            {
                const torqueX = 0.8 * this.chassis.mass
                const torque = new THREE.Vector3(torqueX, 0, 0)
                torque.applyQuaternion(this.chassis.physical.body.rotation())
                this.chassis.physical.body.applyTorqueImpulse(torque)
            }
            // On the side
            else
            {
                const torqueX = sidewardDot * 0.4 * this.chassis.mass
                const torqueZ = - forwardDot * 0.8 * this.chassis.mass
                const torque = new THREE.Vector3(torqueX, 0, torqueZ)
                torque.applyQuaternion(this.chassis.physical.body.rotation())
                this.chassis.physical.body.applyTorqueImpulse(torque)
            }
        }

        if(this.game.debug.active)
        {
            this.debugPanel.addBinding(this.flip, 'force', { label: 'flipForce', min: 0, max: 10, step: 0.01 })
        }
    }

    /** Yani : adhérence de la roue i (0 et 1 à l'avant, 2 et 3 à l'arrière) */
    adherence(i)
    {
        const r = this.wheels.settings
        return i >= 2 ? r.frictionSlip * r.adherenceArriere : r.frictionSlip
    }

    /**
     * Yani : caractère de la voiture active (sources/yani/Garage.js). Chaque appel repart des réglages
     * d'origine (ceux du 4×4), puis applique les écarts donnés : { steeringAmplitude, engineForceAmplitude,
     * topSpeed, topSpeedBoost, brakeAmplitude, roues: { frictionSlip, adherenceArriere, ... }, toit }.
     * toit = false coupe la boîte de collision du toit (voitures basses).
     */
    regler(reglages = {})
    {
        const cles = [ 'steeringAmplitude', 'engineForceAmplitude', 'topSpeed', 'topSpeedBoost', 'brakeAmplitude' ]
        if(!this.reglagesBase)
        {
            this.reglagesBase = { roues: { ...this.wheels.settings } }
            for(const cle of cles)
                this.reglagesBase[cle] = this[cle]
        }
        const base = this.reglagesBase
        for(const cle of cles)
            this[cle] = reglages[cle] ?? base[cle]
        Object.assign(this.wheels.settings, base.roues, reglages.roues)
        this.wheels.updateSettings()

        // boîtes de collision du châssis : 0 = caisse, 1 = toit, 2 = pare-chocs (setChassis)
        this.chassis.physical.body.collider(1)?.setEnabled(reglages.toit !== false)
    }

    moveTo(position, rotation = 0)
    {
        const quaternion = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), rotation)
        this.chassis.physical.body.setTranslation(position)
        this.chassis.physical.body.setRotation(quaternion)
        this.chassis.physical.body.setLinvel({ x: 0, y: 0, z: 0 })
        this.chassis.physical.body.setAngvel({ x: 0, y: 0, z: 0 })

        this.position.copy(position)
    }

    updatePrePhysics()
    {
        // Engine force
        // Yani : turbo bridé en l'air et dans les fortes montées (la F1 décollait au sommet du belvédère)
        const boosting = this.game.player.boosting * this.limiteTurbo()
        const topSpeed = lerp(this.topSpeed, this.topSpeedBoost, boosting)
        const overflowSpeed = Math.max(0, this.speed - topSpeed)
        let engineForce = (this.game.player.accelerating * (1 + boosting * this.boostMultiplier)) * this.engineForceAmplitude / (1 + overflowSpeed) * this.game.ticker.deltaScaled

        // Brake
        let brake = this.game.player.braking

        if(!this.game.player.braking && Math.abs(this.game.player.accelerating) < 0.1)
            brake = this.idleBrake
    
        if(
            this.speed > 0.5 &&
            (
                (this.game.player.accelerating > 0 && !this.goingForward) ||
                (this.game.player.accelerating < 0 && this.goingForward)
            )
        )
        {
            brake = this.reverseBrake
            engineForce = 0
        }

        brake *= this.brakeAmplitude * this.game.ticker.deltaScaled

        // Steer
        const steer = this.game.player.steering * this.steeringAmplitude

        // Update wheels
        this.controller.setWheelSteering(0, steer)
        this.controller.setWheelSteering(1, steer)

        for(let i = 0; i < 4; i++)
        {
            this.controller.setWheelBrake(i, brake)
            this.controller.setWheelEngineForce(i, engineForce)
            this.controller.setWheelSuspensionRestLength(i, this.suspensionsHeights[this.game.player.suspensions[i]])
            this.controller.setWheelSuspensionStiffness(i, this.suspensionsStiffness[this.game.player.suspensions[i]])

            // Ice slip
            const groundObject = this.controller.wheelGroundObject(i)
            // Yani : drift (sources/yani/Conduite.js) : l'arrière perd de l'adhérence, en long et de côté
            const derive = i >= 2 ? (this.derive ?? 0) : 0
            const adherence = this.adherence(i) * (1 - derive * 0.5)

            if(groundObject && this.game.world.waterSurface)
            {
                const onIce = groundObject.parent() === this.game.world.waterSurface.ice.physical.body
                const iceFriction = lerp(adherence, 0.04, this.game.world.waterSurface.iceRatio.value)

                this.controller.setWheelFrictionSlip(i, onIce ? iceFriction : adherence)
            }
            else if(i >= 2)
                this.controller.setWheelFrictionSlip(i, adherence)

            if(i >= 2 && derive !== this.deriveAppliquee)
                this.controller.setWheelSideFrictionStiffness(i, this.wheels.settings.sideFrictionStiffness * this.wheels.settings.adherenceArriere * (1 - derive * 0.55))
        }

        this.deriveAppliquee = this.derive ?? 0

        // Update controller
        const delta = this.game.quality.level === 1 ? 1/60 : Math.min(1/60, this.game.ticker.deltaAverage)
        // Yani : les roues ne voient que ce que la caisse touche (groupes « objet ») : les parois invisibles du
        // Car-Foot, réservées au ballon, faisaient buter les roues dans les entrées du stade. Elles ne montent pas
        // non plus sur les petits objets qu'on renverse (cônes, caisses : 0,1 kg ou moins) : la caisse les pousse,
        // mais une roue posée sur un cône couché soulevait la voiture et la laissait coincée
        if(!this.filtreRoues)
            this.filtreRoues = (collider) =>
            {
                const corps = collider.parent()
                return !(corps && corps.isDynamic() && corps.mass() < 0.5)
            }
        this.controller.updateVehicle(delta, undefined, this.game.physics.categories.object, this.filtreRoues)

        this.stabiliser()
    }

    /**
     * Yani : part du turbo permise, de 0 à 1. Rien en l'air ni sur deux roues ; dans une montée, le turbo
     * s'efface entre 7° et 15° de pente : en haut d'une rampe raide (belvédère, 25°), la voiture arrivait trop
     * vite sur un sommet de 2,6 m de rayon et partait dans le vide.
     */
    limiteTurbo()
    {
        if(!this.aides)
            return 1
        if(this.wheels.inContactCount < 3)
            return 0
        const montee = this.goingForward ? this.forward.y : - this.forward.y
        return 1 - remapClamp(montee, 0.12, 0.26, 0, 1)
    }

    /**
     * Yani : tenue de caisse dans les reliefs. Trois aides discrètes, en vitesse angulaire (indépendantes de la
     * masse) :
     * - en l'air depuis plus de 0,15 s : le roulis et le tangage s'amortissent et la caisse revient doucement à
     *   plat (le buggy décollait à la crête de la dune et retombait sur le toit) ;
     * - sur une ou trois roues avec plus de 20° de roulis : anti-roulis, la bascule sur le côté est freinée ;
     * - couchée sur le flanc (35° à 125°), presque à l'arrêt, depuis 0,6 s : elle roule doucement sur ses roues,
     *   sans attendre le saut de Player (unstuck, 3 s), qui reste pour la voiture sur le toit.
     */
    stabiliser()
    {
        const corps = this.chassis.physical.body
        if(!this.aides || !corps.isEnabled() || !this.forward)
            return
        const dt = Math.min(1 / 20, this.game.ticker.deltaScaled || 1 / 60)
        const maintenant = this.game.ticker.elapsed
        const contact = this.wheels.inContactCount
        if(contact > 0)
            this.dernierContact = maintenant
        const enLair = contact === 0 && maintenant - (this.dernierContact ?? maintenant) > 0.08

        const w = corps.angvel()
        const W = this.stabW ?? (this.stabW = new THREE.Vector3())
        W.set(w.x, w.y, w.z)
        const roulisV = W.dot(this.forward)
        const tangageV = W.dot(this.sideward)
        const roulis = Math.asin(Math.max(-1, Math.min(1, this.sideward.y)))
        let change = false

        // sprint 6 : en l'air, le roulis est toujours amorti et ramené à plat (un salto se fait en tangage, et
        // une voiture qui retombe penchée sur deux roues finit sur le flanc). Le tangage n'est touché que si la
        // voiture va retomber sur le toit ou sur le nez : un salto qui finit sur les roues (saut de rampe, touche
        // de saut) reste possible et compte pour le succès.
        if(enLair)
        {
            const axe = this.stabAxe ?? (this.stabAxe = new THREE.Vector3())
            axe.crossVectors(this.upward, this.upwardMonde ?? (this.upwardMonde = new THREE.Vector3(0, 1, 0)))
            const s = axe.length()
            const axeRoulis = axe.dot(this.forward)
            W.addScaledVector(this.forward, - roulisV * (1 - Math.exp(- 3 * dt)))
            if(s > 0.25)
                W.addScaledVector(this.forward, 8 * dt * axeRoulis / s * Math.min(1, s))
            if(this.retombeMal(W))
            {
                W.addScaledVector(this.sideward, - tangageV * (1 - Math.exp(- 2.5 * dt)))
                const axeTangage = axe.dot(this.sideward)
                if(s > 0.25)
                    W.addScaledVector(this.sideward, 8 * dt * axeTangage / s * Math.min(1, s))
            }
            change = true
        }
        else if(contact > 0 && contact < 4)
        {
            // roulis > 0 = côté droit levé ; une rotation positive autour de l'avant le rabaisse. On freine
            // donc seulement la rotation qui l'aggrave (vitesse de roulis de signe opposé au roulis).
            if(Math.abs(roulis) > 0.35 && Math.sign(roulisV) === - Math.sign(roulis))
            {
                W.addScaledVector(this.forward, - roulisV * (1 - Math.exp(- 8 * dt)))
                change = true
            }
            // sprint 6 : au-delà de 35° sur deux roues (F1 en dévers au turbo, est des cerisiers : 69°), on la
            // ramène sur ses quatre roues à 1,5 rad/s
            if(Math.abs(roulis) > 0.6)
            {
                const cible = Math.sign(roulis) * 1.5
                if((cible - roulisV) * Math.sign(roulis) > 0)
                {
                    W.addScaledVector(this.forward, (cible - roulisV) * Math.min(1, dt * 6))
                    change = true
                }
            }
            // au bord d'une falaise ou d'une crête, l'avant dans le vide : la voiture piquait du nez et
            // retombait sur le toit. Même frein sur le tangage qui aggrave (positif = le nez monte).
            const tangage = Math.asin(Math.max(-1, Math.min(1, this.forward.y)))
            if(Math.abs(tangage) > 0.3 && Math.sign(tangageV) === Math.sign(tangage))
            {
                W.addScaledVector(this.sideward, - tangageV * (1 - Math.exp(- 6 * dt)))
                change = true
            }
        }

        // couchée sur le flanc, à l'arrêt : redressement doux
        const flanc = Math.abs(roulis) > 0.6 && this.upward.y > - 0.55 && contact <= 2 && this.speed < 1.5
        if(flanc)
        {
            this.flancDepuis ??= maintenant
            if(maintenant - this.flancDepuis > 0.6)
            {
                const cible = Math.sign(roulis) * 2.2
                W.addScaledVector(this.forward, (cible - roulisV) * Math.min(1, dt * 6))
                change = true
            }
        }
        else
            this.flancDepuis = null

        if(change)
            corps.setAngvel(W, true)
    }

    /**
     * Yani (sprint 6) : la voiture, en l'air, va-t-elle retomber mal ? On mesure la hauteur au-dessus du sol (rayon
     * vers le bas), on en tire le temps de chute, et on fait tourner le haut de la caisse à sa vitesse angulaire
     * actuelle (constante en vol, aucune force ne la change) jusqu'à ce moment. Vrai si, à l'atterrissage, le haut
     * de la caisse penche de plus de 63° : toit ou flanc. Un salto complet arrive à l'endroit et passe.
     */
    retombeMal(W)
    {
        const corps = this.chassis.physical.body
        const R = this.game.RAPIER
        const p = corps.translation()
        const v = corps.linvel()
        if(!this.rayonSol)
            this.rayonSol = new R.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: - 1, z: 0 })
        this.rayonSol.origin = { x: p.x, y: p.y, z: p.z }
        const touche = this.game.physics.world.castRay(this.rayonSol, 40, true, R.QueryFilterFlags.EXCLUDE_SENSORS, undefined, undefined, corps)
        // le centre de la caisse est à ~0,9 m du sol quand la voiture est sur ses roues
        const chute = Math.max(0, (touche ? touche.timeOfImpact : 40) - 0.9)
        const g = 9.81
        const t = (v.y + Math.sqrt(v.y * v.y + 2 * g * chute)) / g
        const w = W.length()
        if(w * t < 0.05)
            return this.upward.y < 0.45
        const haut = this.hautPrevu ?? (this.hautPrevu = new THREE.Vector3())
        const axe = this.axePrevu ?? (this.axePrevu = new THREE.Vector3())
        axe.copy(W).divideScalar(w)
        haut.copy(this.upward).applyAxisAngle(axe, w * t)
        return haut.y < 0.45
    }

    updatePostPhysics()
    {
        // Various measures
        const newPosition = new THREE.Vector3().copy(this.chassis.physical.body.translation())
        this.velocity = newPosition.clone().sub(this.position)
        this.direction = this.velocity.clone().normalize()
        this.position.copy(newPosition)
        this.quaternion.copy(this.chassis.physical.body.rotation())
        this.sideward.set(0, 0, 1).applyQuaternion(this.quaternion)
        this.upward.set(0, 1, 0).applyQuaternion(this.quaternion)
        this.forward.set(1, 0, 0).applyQuaternion(this.quaternion)
        // this.speed = this.controller.currentVehicleSpeed()
        this.speed = this.velocity.length() / this.game.ticker.deltaScaled
        this.xzSpeed = Math.hypot(this.velocity.x, this.velocity.z) / this.game.ticker.deltaScaled
        this.forwardRatio = this.direction.dot(this.forward)
        this.goingForward = this.forwardRatio > 0.5
        this.forwardSpeed = this.speed * this.forwardRatio

        this.xRotation = new THREE.Euler().setFromQuaternion(this.quaternion, 'XYZ').x
        this.yRotation = new THREE.Euler().setFromQuaternion(this.quaternion, 'YXZ').y
        this.zRotation = new THREE.Euler().setFromQuaternion(this.quaternion, 'ZYX').z

        if(Math.abs(this.game.player.accelerating) > 0.5)
            this.stuck.accumulate(this.velocity.length(), this.game.ticker.deltaScaled)

        let inContactCount = 0
        for(let i = 0; i < 4; i++)
        {
            const wheel = this.wheels.items[i]

            const inContact = this.controller.wheelIsInContact(i)

            if(inContact && !wheel.inContact)
            {
                wheel.lastTouchTime = this.game.ticker.elapsed
            }

            wheel.inContact = inContact
            wheel.contactPoint = this.controller.wheelContactPoint(i)
            wheel.suspensionLength = this.controller.wheelSuspensionLength(i)

            if(wheel.inContact)
                inContactCount++
        }

        let justTouchedCount = 0
        if(inContactCount > this.wheels.inContactCount)
        {
            for(const wheel of this.wheels.items)
            {
                if(wheel.lastTouchTime > this.game.ticker.elapsed - 0.2)
                    justTouchedCount++
            }
        }

        this.wheels.inContactCount = inContactCount
        this.wheels.justTouchedCount = justTouchedCount

        this.stop.test()
        this.upsideDown.test()
        this.stuck.test()
        // this.backWheel.test()
        this.flip.test()
    }

    activate()
    {
        this.chassis.physical.body.setLinvel({ x: 0, y: 0, z: 0 })
        this.chassis.physical.body.setAngvel({ x: 0, y: 0, z: 0 })
        this.chassis.physical.body.setEnabled(true)
    }

    deactivate()
    {
        this.chassis.physical.body.setEnabled(false)
    }
}