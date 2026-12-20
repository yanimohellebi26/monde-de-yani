import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { Player } from '../Game/Player.js'
import layout from '../../blender/layout.json'
import { t } from './langue.js'
import { fusionnerParMateriau } from './Fusion.js'

/**
 * Les quatre voitures du paddock (plan directeur, page 5) : le 4×4, la monoplace F1, le coupé drift et le
 * buggy IA. Une seule est active : c'est toujours game.physicalVehicle (un seul contrôleur Rapier) et
 * game.world.visualVehicle, qui changent de réglages et de modèle quand on prend une autre voiture.
 * Les autres sont garées : un corps dynamique endormi (il se réveille si on le pousse) et une copie fixe du
 * modèle. La voiture qu'on quitte reste où on l'a laissée.
 *
 * À pied ou en patins, à moins de RAYON mètres d'une voiture : « F Conduire — <nom> » (Pieton.js).
 * G, ou « Voitures : rappeler » dans le menu, ramène les quatre voitures au paddock (R sert déjà à
 * revenir sur la route).
 *
 * Places : layout.json → paddock.places [{ x, z, angle }] (angle en degrés, sens horaire, 0 = nord, comme
 * le reste de layout.json : la direction du capot). Sans cette clé, des places de repli au bord nord de la
 * place centrale.
 */

export const RAYON = 3.5

// Au repos sur sol plat, le centre des roues est 0,686 m sous l'origine du châssis et le sol 1,086 m
// (mesuré sur le 4×4 ; mêmes ressorts et mêmes roues pour toutes les voitures).
const ROUE_Y = -0.686
const SOL_Y = -1.086
// où l'on range le corps de la voiture conduite (sa copie garée cachée), loin de tout
const CACHETTE_Y = -400

const PLACES_REPLI = [
    { x: -2, z: -4, angle: 0 },
    { x: 1, z: -4, angle: 0 },
    { x: 7.5, z: -4, angle: 0 },
    { x: 10.5, z: -4, angle: 0 },
]

// Caméras en voiture (View.js, sprint 7), dans le repère du châssis (mètres, au-dessus de son centre) :
// haut : point visé par la poursuite ; recul : distance de poursuite (×) ; capot : [avant, haut] de la vue capot.
// Mesures des gabarits : toit du 4×4 à 1,77, capot 1,1 ; F1 −0,27 (nez −0,84) ; coupé −0,04, capot −0,42 ; buggy 0,3.
const VOITURES = [
    {
        id: '4x4',
        nom: { fr: '4×4', en: '4×4' },
        // le 4×4 garde la conduite d'origine
        reglages: {},
        camera: { haut: 1.5, recul: 1.05, capot: [ 0.1, 1.28 ] },
    },
    {
        id: 'f1',
        fichier: 'voiture-f1',
        nom: { fr: 'Monoplace F1', en: 'F1 car' },
        // plus rapide, plus nerveuse, accroche plus
        reglages: { topSpeed: 6.2, topSpeedBoost: 9.6, engineForceAmplitude: 360, steeringAmplitude: 0.48, roues: { frictionSlip: 1.0 }, toit: false },
        trainees: [ -1.62, -0.55, 0.42 ],
        // basse : la poursuite s'abaisse et se rapproche
        camera: { haut: 0.35, recul: 0.92, capot: [ 0.35, 0.02 ] },
    },
    {
        id: 'coupe',
        fichier: 'voiture-coupe',
        nom: { fr: 'Coupé drift', en: 'Drift coupé' },
        // l'arrière décroche plus tôt
        reglages: { topSpeed: 5.4, topSpeedBoost: 8.4, engineForceAmplitude: 320, steeringAmplitude: 0.55, roues: { adherenceArriere: 0.7 }, toit: false },
        trainees: [ -1.56, -0.8, 0.45 ],
        camera: { haut: 0.6, recul: 0.95, capot: [ 0.5, -0.15 ] },
    },
    {
        id: 'buggy',
        fichier: 'voiture-buggy',
        nom: { fr: 'Buggy IA', en: 'AI buggy' },
        // vif et agile, braque plus
        reglages: { topSpeed: 5.2, topSpeedBoost: 8.2, engineForceAmplitude: 345, steeringAmplitude: 0.62, toit: false },
        trainees: [ -1.52, -0.62, 0.5 ],
        camera: { haut: 0.85, recul: 0.95, capot: [ 0.55, 0.1 ] },
    },
]

const TMP = new THREE.Vector3()
const EULER = new THREE.Euler()

export class Garage
{
    constructor()
    {
        this.game = Game.getInstance()
        this.fiches = VOITURES.map((v, index) => ({ ...v, index, objet: null, modele: null, lidars: [] }))
        this.active = this.fiches[0]
        this.proche = { fiche: null, distance: Infinity }

        const places = layout.paddock?.places
        this.places = (Array.isArray(places) && places.length >= 4 ? places : PLACES_REPLI).slice(0, 4)

        this.setEntrees()
        this.charger()
    }

    // ------------------------------------------------------------------ modèles

    async charger()
    {
        const vv = this.game.world.visualVehicle
        const quatre = this.fiches[0]
        quatre.modele = vv.model
        quatre.gabarit = this.gabarit(vv.parts.chassis, vv.model.getObjectByName('wheelContainer'), true)

        const cb = `?cb=${__EMPREINTE__}`
        const fichiers = this.fiches.filter((f) => f.fichier).map((f) => [ f.id, `yani/${f.fichier}-draco.glb${cb}`, 'gltf' ])
        const charges = await this.game.resourcesLoader.load(fichiers)
        for(const fiche of this.fiches)
        {
            if(!fiche.fichier)
                continue
            fiche.modele = charges[fiche.id].scene
            fiche.gabarit = this.gabarit(fiche.modele.getObjectByName('chassis'), fiche.modele.getObjectByName('wheelContainer'), false)
        }

        for(const fiche of this.fiches)
            this.creerGaree(fiche)

        this.pret = true
        this.game.ticker.events.on('tick', () => this.update(), 9)
    }

    /** copie fixe d'une voiture : caisse sans feux allumés, quatre roues posées au repos */
    gabarit(chassis, roue, peindre)
    {
        const groupe = new THREE.Group()
        const caisse = chassis.clone(true)
        caisse.position.set(0, 0, 0)
        caisse.quaternion.identity()
        caisse.rotation.set(0, 0, 0)
        for(const enfant of [ ...caisse.children ])
        {
            if(/^wheelContainer/.test(enfant.name) || (!enfant.name && !enfant.isMesh))
                enfant.removeFromParent()
        }
        caisse.traverse((o) =>
        {
            if(/^(blinkerLeft|blinkerRight|stopLights|backLights|headlights)/.test(o.name))
                o.visible = false
        })
        groupe.add(caisse)

        // 4×4 : l'hélice au bout de l'antenne, posée une fois
        const vv = this.game.world.visualVehicle
        const reference = caisse.getObjectByName('antennaHeadReference')
        if(reference && vv.antenna?.head)
        {
            const helice = vv.antenna.head.clone(true)
            helice.position.set(0, 0, 0)
            helice.quaternion.identity()
            reference.add(helice)
        }

        const peinture = peindre ? vv.paints.choices[vv.paints.actuelle ?? 'bleu'] : null
        const positions = [ [ 0.9, 0.75 ], [ 0.9, -0.75 ], [ -0.9, 0.75 ], [ -0.9, -0.75 ] ]
        for(const [ x, z ] of positions)
        {
            const r = roue.clone(true)
            r.position.set(x, ROUE_Y, z)
            r.rotation.set(0, z > 0 ? Math.PI : 0, 0)
            r.traverse((o) =>
            {
                if(/^wheelSuspension/.test(o.name))
                    o.scale.y = Math.abs(ROUE_Y) - 0.5
            })
            groupe.add(r)
        }
        // matériaux du jeu sur la copie seulement : VisualVehicle convertit l'original quand on le conduit
        if(!peindre)
            this.game.materials.updateObject(groupe)
        groupe.traverse((o) =>
        {
            if(o.isMesh)
            {
                o.castShadow = true
                o.receiveShadow = true
                if(peinture && /^(bodyPainted|wheelPainted)/.test(o.name))
                    o.material = peinture
            }
        })
        return groupe
    }

    // ------------------------------------------------------------------ voitures garées

    /** pose au sol (x, z) d'une place : y de l'origine du châssis, lacet pour moveTo */
    pose(place)
    {
        const RAPIER = this.game.RAPIER
        const rayon = new RAPIER.Ray({ x: place.x, y: 12, z: place.z }, { x: 0, y: -1, z: 0 })
        const sol = this.game.physics.world.castRay(rayon, 30, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, this.game.physics.categories.object, undefined, undefined, (c) => !c.parent() || c.parent().isFixed())
        const y = (sol ? 12 - sol.timeOfImpact : 0) - SOL_Y + 0.02
        return { position: new THREE.Vector3(place.x, y, place.z), lacet: Math.PI / 2 - THREE.MathUtils.degToRad(place.angle ?? 0) }
    }

    creerGaree(fiche)
    {
        const { position, lacet } = this.pose(this.places[fiche.index])
        const visuel = fiche.gabarit
        // copie garée : un appel de dessin par matériau (le dôme du LiDAR tourne, il reste à part)
        fusionnerParMateriau(visuel, (o) => o.name === 'lidar')
        fiche.lidars = []
        visuel.traverse((o) =>
        {
            if(o.name === 'lidar')
                fiche.lidars.push(o)
        })

        fiche.objet = this.game.objects.add(
            { model: visuel, updateMaterials: false },
            {
                type: 'dynamic',
                position,
                rotation: new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), lacet),
                friction: 0.7,
                linearDamping: 0.6,
                angularDamping: 1.2,
                canSleep: true,
                sleeping: true,
                colliders: [
                    // mêmes boîtes que la voiture active (PhysicsVehicle.setChassis), plus un bloc sous la caisse
                    // qui tient la place des roues jusqu'au sol
                    { shape: 'cuboid', mass: 5, parameters: [ 1.3, 0.4, 0.85 ], position: { x: 0, y: -0.1, z: 0 }, centerOfMass: { x: 0, y: -0.5, z: 0 } },
                    ...(fiche.reglages.toit === false ? [] : [ { shape: 'cuboid', mass: 0, parameters: [ 0.5, 0.15, 0.65 ], position: { x: 0, y: 0.4, z: 0 } } ]),
                    { shape: 'cuboid', mass: 0, parameters: [ 1.25, (-0.5 - SOL_Y) / 2, 0.9 ], position: { x: 0, y: (-0.5 + SOL_Y) / 2, z: 0 } },
                ],
            }
        )

        if(fiche === this.active)
            this.ranger(fiche, true)
    }

    /**
     * cache ou montre la copie garée d'une voiture. Pas objects.disable / enable : « Tout remettre »
     * (objects.resetAll) raccroche les visuels à la scène et ferait réapparaître la copie de la voiture conduite.
     */
    ranger(fiche, cachee)
    {
        const corps = fiche.objet.physical.body
        if(cachee)
        {
            corps.setLinvel({ x: 0, y: 0, z: 0 }, false)
            corps.setAngvel({ x: 0, y: 0, z: 0 }, false)
            // un corps désactivé reste visible des rayons de Rapier : les roues de la voiture conduite, posée
            // juste à sa place, le touchaient et la voiture était projetée à 6 m de haut. On le range sous l'île.
            corps.setTranslation({ x: 0, y: CACHETTE_Y, z: 0 }, false)
        }
        corps.setEnabled(!cachee)
        fiche.objet.visual.object3D.visible = !cachee
    }

    // ------------------------------------------------------------------ changer de voiture

    /** la voiture la plus proche de `position` (active comprise) : { fiche, distance }, objet réutilisé */
    plusProche(position)
    {
        let meilleure = null
        let distance = Infinity
        for(const fiche of this.fiches)
        {
            if(fiche === this.active)
                TMP.copy(this.game.physicalVehicle.position)
            else if(fiche.objet)
                TMP.copy(fiche.objet.physical.body.translation())
            else
                continue
            const d = TMP.distanceTo(position)
            if(d < distance)
            {
                distance = d
                meilleure = fiche
            }
        }
        this.proche.fiche = meilleure
        this.proche.distance = distance
        return this.proche
    }

    nom(fiche = this.active)
    {
        return t(fiche.nom)
    }

    /** la voiture garée `fiche` devient la voiture active ; l'ancienne se gare là où elle est */
    prendre(fiche)
    {
        if(!this.pret || fiche === this.active || !fiche.objet)
            return false

        const vehicule = this.game.physicalVehicle
        const ancienne = this.active

        // la voiture qu'on prend : sa pose, puis elle disparaît du monde des garées
        const corps = fiche.objet.physical.body
        const position = new THREE.Vector3().copy(corps.translation())
        EULER.setFromQuaternion(new THREE.Quaternion().copy(corps.rotation()), 'YXZ')
        const lacet = EULER.y
        this.ranger(fiche, true)

        // l'ancienne se gare à la place de la voiture active
        const garee = ancienne.objet.physical.body
        const vitesse = vehicule.chassis.physical.body.linvel()
        garee.setTranslation(vehicule.position, false)
        garee.setRotation(vehicule.quaternion, false)
        garee.setLinvel({ x: vitesse.x * 0.5, y: Math.min(0, vitesse.y), z: vitesse.z * 0.5 }, false)
        garee.setAngvel({ x: 0, y: 0, z: 0 }, false)
        this.ranger(ancienne, false)
        garee.wakeUp()
        ancienne.objet.needsUpdate = true

        // la voiture prise devient la voiture conduite
        vehicule.moveTo(position, lacet)
        vehicule.regler(fiche.reglages)
        this.game.world.visualVehicle.changerModele(fiche.modele, fiche.trainees)
        this.active = fiche
        this.lidarActif = this.game.world.visualVehicle.parts.chassis.getObjectByName('lidar')
        this.game.world.visualVehicle.update()
        return true
    }

    // ------------------------------------------------------------------ rappel au paddock

    setEntrees()
    {
        this.game.inputs.addActions([
            { name: 'paddock', categories: [ 'wandering' ], keys: [ 'Keyboard.KeyG' ] },
        ])
        this.game.inputs.events.on('paddock', (action) =>
        {
            if(action.active && this.game.player.state === Player.STATE_DEFAULT)
                this.rappeler()
        })

        // entrée du menu (sources/index.html)
        const bouton = document.querySelector('.js-paddock')
        bouton?.addEventListener('click', () =>
        {
            this.rappeler()
            this.game.menu.close()
        })
    }

    rappeler()
    {
        if(!this.pret || this.rappel)
            return
        this.rappel = true

        this.game.overlay.show(() =>
        {
            for(const fiche of this.fiches)
            {
                const { position, lacet } = this.pose(this.places[fiche.index])
                if(fiche === this.active)
                {
                    this.game.physicalVehicle.moveTo(position, lacet)
                    continue
                }
                const corps = fiche.objet.physical.body
                corps.setTranslation(position, false)
                corps.setRotation(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), lacet), false)
                corps.setLinvel({ x: 0, y: 0, z: 0 }, false)
                corps.setAngvel({ x: 0, y: 0, z: 0 }, false)
                corps.sleep()
                fiche.objet.needsUpdate = true
            }
            // le conducteur suit sa voiture ; à pied, on reste où l'on est
            this.game.overlay.hide()
            this.rappel = false
            this.game.pieton?.montrerIndice?.(t({ fr: 'Les quatre voitures sont au paddock', en: 'All four cars are back in the paddock' }), 2.5)
        })
    }

    // ------------------------------------------------------------------ chaque image

    update()
    {
        // dôme LiDAR du buggy : il tourne, garé ou conduit
        const dt = this.game.ticker.deltaScaled
        const buggy = this.fiches[3]
        for(const lidar of buggy.lidars)
            lidar.rotation.y += dt * 2.4
        if(this.active === buggy && this.lidarActif)
            this.lidarActif.rotation.y += dt * 4.8
    }
}
