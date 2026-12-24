import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { Player } from '../Game/Player.js'
import { t } from './langue.js'
import { RAYON } from './Garage.js'

/**
 * Yani à pied, en patins ou à la nage.
 *
 * Physique : corps cinématique + capsule, piloté par le contrôleur de personnage de Rapier
 * (marches, pentes, collage au sol, poussée des objets dynamiques).
 * Sensations : accélération et freinage progressifs, saut à hauteur variable, « coyote time »
 * (on peut encore sauter juste après avoir quitté un bord), saut mémorisé juste avant
 * l'atterrissage, glisse et dérapage en patins, nage quand l'eau est profonde.
 * Animation : procédurale, pilotée par la vitesse réelle et l'état (pas de clips).
 *
 * Touches : flèches / ZQSD, Maj pour courir, Espace pour sauter, F pour la voiture, P pour les patins.
 */

// Vitesses en unités de simulation : le moteur tourne à 2× (ticker.scale), la vitesse réelle à
// l'écran est donc le double. Voiture sans turbo : environ 8 à 9, d'où des patins plafonnés en dessous.
const REGLAGES = {
    marche: 2.6,
    course: 4.6,
    patins: 6.0,
    patinsPoussee: 8.2,
    freinPatins: 10,
    nage: 2.6,
    // départ et arrêt nets : la vitesse de marche est atteinte en un dixième de seconde réelle, et l'arrêt
    // est encore plus court, sans glisse
    accelSol: 26,
    freinSol: 40,
    accelAir: 12,
    accelPatins: 6,
    frottementPatins: 1.4,
    viragePatins: 5,
    // saut franc : 1,3 m, un peu moins d'une demi-seconde en l'air ; la chute est plus rapide que la montée
    gravite: 10,
    graviteChute: 1.5,
    graviteRelache: 2.3,
    hauteurSaut: 1.3,
    hauteurSautPatins: 1.05,
    coyote: 0.2,
    memoireSaut: 0.24,
    vitesseMaxChute: 30,
}

const ECHELLE = 1.2 // la figurine Blender fait 1,36 m ; un peu plus grande à l'écran
const JAMBE = 0.403 // de la hanche au pied posé, à l'écran (réglé pour que le pied d'appui ne glisse pas)
const ECART_BRAS = 0.2 // le sweat est large : les bras pendent un peu écartés du corps
const TMP = new THREE.Vector3()
const TMP2 = new THREE.Vector3()
// textes relus à chaque image : un seul objet chacun
const TXT_DESCENDRE = { fr: 'Descendre', en: 'Get out' }
const TXT_MONTER = { fr: 'Monter', en: 'Get in' }
const TXT_CONDUIRE = { fr: 'F Conduire — ', en: 'F Drive — ' }
const ENTREE = new THREE.Vector3()
const NUL = new THREE.Vector3()

function amortir(actuel, cible, vitesse, dt)
{
    return actuel + (cible - actuel) * (1 - Math.exp(- vitesse * dt))
}

function angleVers(actuel, cible, vitesse, dt)
{
    let delta = cible - actuel
    delta = Math.atan2(Math.sin(delta), Math.cos(delta))
    return actuel + delta * (1 - Math.exp(- vitesse * dt))
}

/** vers l'angle cible, lissé, et pas plus vite que `max` radians par seconde */
function tourner(actuel, cible, vitesse, max, dt)
{
    let delta = cible - actuel
    delta = Math.atan2(Math.sin(delta), Math.cos(delta))
    let pas = delta * (1 - Math.exp(- vitesse * dt))
    const plafond = max * dt
    if(pas > plafond) pas = plafond
    else if(pas < - plafond) pas = - plafond
    return actuel + pas
}

export class Pieton
{
    constructor()
    {
        this.game = Game.getInstance()

        this.actif = false
        this.patins = false
        this.nage = false
        this.auSol = false
        // suivi de la caméra à pied (voir reperer et View.suivrePieton)
        this.repere = { cle: null, source: null, fixe: false, depuis: 0 }
        this.decalageSuivi = 0
        this.position = new THREE.Vector3(0, -50, 0)
        this.vitesse = new THREE.Vector3()
        this.cap = 0
        this.tempsEnLAir = 0
        this.sautTampon = 0
        this.sautEnCours = false
        this.hisse = 0
        this.hisseTotal = 0
        this.bloque = false
        this.phase = 0
        this.ecrasement = 0
        this.ecrasementVitesse = 0
        this.inclinaison = 0
        this.elan = 0
        this.vhPrecedente = 0
        this.capPrecedent = 0
        this.vitesseChute = 0

        this.setModel()
        this.setPhysique()
        this.setEntrees()
        this.setIndice()

        // après la physique (6) : on lit la position et on anime
        this.game.ticker.events.on('tick', () =>
        {
            this.updateVisuel()
        }, 7)
    }

    // ------------------------------------------------------------------ modèle

    setModel()
    {
        this.model = this.game.resources.yaniPerso.scene
        this.game.materials.updateObject(this.model)
        this.p = {}
        this.model.traverse((child) =>
        {
            this.p[child.name] = child
            if(child.isMesh)
            {
                child.castShadow = true
                child.receiveShadow = true
            }
        })
        this.p.patinG.visible = false
        this.p.patinD.visible = false
        // deux tenues sur le même squelette : blender/perso.py pose « tenue » (1 ou 2) sur chaque vêtement
        this.vetements = []
        this.model.traverse((child) =>
        {
            if(child.userData.tenue)
                this.vetements.push(child)
        })
        this.changerTenue(Number(new URLSearchParams(window.location.search).get('tenue')) || 1)
        this.repos = {}
        for(const nom of [ 'bassin', 'torse', 'tete', 'sac' ])
            this.repos[nom] = this.p[nom].position.clone()
        this.model.visible = false
        this.game.scene.add(this.model)
    }

    /** tenue 1 : sweat bleu roi et jogger ; tenue 2 : polo crème et pantalon de lin */
    changerTenue(numero)
    {
        this.tenue = this.vetements.some((vetement) => vetement.userData.tenue === numero) ? numero : 1
        for(const vetement of this.vetements)
            vetement.visible = vetement.userData.tenue === this.tenue
    }

    // ------------------------------------------------------------------ physique

    setPhysique()
    {
        const RAPIER = this.game.RAPIER
        const monde = this.game.physics.world

        this.rayon = 0.27
        this.demiHauteur = 0.52

        this.corps = monde.createRigidBody(RAPIER.RigidBodyDesc.kinematicPositionBased().setTranslation(0, -50, 0))
        const description = RAPIER.ColliderDesc.capsule(this.demiHauteur, this.rayon)
            .setTranslation(0, this.demiHauteur + this.rayon, 0)
            .setFriction(0.3)
            .setCollisionGroups(this.game.physics.categories.object)
        this.collider = monde.createCollider(description, this.corps)
        this.collider.setEnabled(false)

        this.controleur = monde.createCharacterController(0.03)
        this.controleur.setUp({ x: 0, y: 1, z: 0 })
        this.controleur.enableAutostep(0.4, 0.12, false)
        this.controleur.enableSnapToGround(0.35)
        this.controleur.setMaxSlopeClimbAngle(THREE.MathUtils.degToRad(52))
        this.controleur.setMinSlopeSlideAngle(THREE.MathUtils.degToRad(42))
        this.controleur.setApplyImpulsesToDynamicBodies(true)
        this.controleur.setCharacterMass(4)
        this.filtre = RAPIER.QueryFilterFlags.EXCLUDE_SENSORS
    }

    placer(position)
    {
        this.position.copy(position)
        this.corps.setTranslation(position, true)
        this.corps.setNextKinematicTranslation(position)
        this.vitesse.set(0, 0, 0)
    }

    // ------------------------------------------------------------------ entrées

    setEntrees()
    {
        this.game.inputs.addActions([
            { name: 'vehicule', categories: [ 'wandering', 'racing' ], keys: [ 'Keyboard.KeyF', 'Gamepad.r3' ] },
            { name: 'patins',   categories: [ 'wandering', 'racing' ], keys: [ 'Keyboard.KeyP', 'Gamepad.l3' ] },
        ])

        const basculer = () =>
        {
            if(this.game.player.state !== Player.STATE_DEFAULT)
                return
            if(this.actif)
                this.monter()
            else
                this.descendre()
        }
        this.game.inputs.events.on('vehicule', (action) =>
        {
            if(action.active)
                basculer()
        })
        // sur écran tactile, pas de touche F : un bouton « Descendre » / « Monter »
        this.game.inputs.interactiveButtons.events.on('voiture', basculer)

        this.game.inputs.events.on('patins', (action) =>
        {
            if(!action.active || !this.actif || this.nage)
                return
            // pas de patins dans les salles (audit, chapitre 13, § 1.4) : on les retire à l'entrée
            if(!this.patins && this.game.salle?.batiment)
            {
                this.montrerIndice(t({ fr: 'Pas de patins à l\'intérieur', en: 'No skates indoors' }), 2)
                return
            }
            this.patins = !this.patins
            this.p.patinG.visible = this.patins
            this.p.patinD.visible = this.patins
            this.ecrasementVitesse -= 3
            if(this.patins)
                this.game.achievements.setProgress('patins', 1)
            const tactile = this.tactile()
            this.montrerIndice(this.patins
                ? (tactile ? t({ fr: 'En patins : « Pousser » pour accélérer, « Freiner » pour t\'arrêter', en: 'On skates: "Push" to speed up, "Brake" to stop' })
                    : t({ fr: 'En patins : Maj pour pousser, B pour freiner, P pour les enlever', en: 'On skates: Shift to push, B to brake, P to take them off' }))
                : (tactile ? t({ fr: 'À pied : joystick tout en haut pour courir sans le tenir', en: 'On foot: push the stick all the way up to keep running' })
                    : t({ fr: 'À pied : Maj pour courir', en: 'On foot: Shift to run' })), 3)
        })

        this.game.inputs.events.on('suspensions', (action) =>
        {
            if(action.active && this.actif)
                this.sautTampon = REGLAGES.memoireSaut
        })
    }

    direction()
    {
        // directions relatives à la caméra (on pousse « vers le haut de l'écran »)
        const actions = this.game.inputs.actions
        let x = 0
        let y = 0
        if(actions.get('forward').active) y += 1
        if(actions.get('backward').active) y -= 1
        if(actions.get('right').active) x += 1
        if(actions.get('left').active) x -= 1

        const clavier = x !== 0 || y !== 0

        const joystick = this.game.inputs.gamepad?.joysticks?.left
        if(x === 0 && y === 0 && joystick?.active)
        {
            x = joystick.safeX
            y = - joystick.safeY
        }

        // joystick tactile (Tactile.js) : x à droite, y vers le haut de l'écran, comme les touches.
        // L'ancien code lisait nipple.angle, le cap de la voiture garée : on partait toujours du même côté.
        const tactile = this.game.inputs.tactile
        if(x === 0 && y === 0 && tactile?.actif)
        {
            const s = tactile.sortie()
            x = s.x
            y = s.y
        }

        this.reperer(clavier ? 'touches' : x !== 0 || y !== 0 ? 'stick' : null, x, y)

        // l'avant est l'angle horizontal de la caméra (le même en troisième personne et vue du dessus) :
        // plus robuste que la direction de l'objet caméra, mélangée pendant les transitions. On en retire ce
        // dont la caméra a tourné seule depuis l'appui : la touche garde son cap (View.suivrePieton)
        const theta = this.game.view.spherical.theta - this.decalageSuivi
        const avant = TMP.set(- Math.sin(theta), 0, - Math.cos(theta))
        const droite = TMP2.set(- avant.z, 0, avant.x)
        // vecteur partagé, relu dans la même image seulement
        const d = ENTREE.set(0, 0, 0).addScaledVector(avant, y).addScaledVector(droite, x)
        if(d.lengthSq() > 1)
            d.normalize()
        return d
    }

    /** repère de marche : un nouvel appui (autre touche, stick relâché) repart de la vue du moment */
    reperer(source, x, y)
    {
        const r = this.repere
        let cle = source
        if(source === 'touches')
            cle = `${x},${y}`
        else if(source === 'stick')
        {
            // stick tiré vers soi : même traitement qu'une touche, la caméra fait le tour du personnage
            const angle = Math.abs(Math.atan2(x, y))
            cle = angle > (r.cle === 'arriere' ? 2.1 : 2.45) ? 'arriere' : 'stick'
        }
        if(cle === r.cle)
            return
        r.cle = cle
        r.source = source
        r.fixe = source === 'touches' || cle === 'arriere'
        r.depuis = this.game.ticker.elapsed
        this.decalageSuivi = 0
    }

    // ------------------------------------------------------------------ voiture

    /** filtres des requêtes de place : seuls comptent le décor fixe et la voiture (caisses, quilles, bancs se poussent) */
    filtresPlace()
    {
        if(!this.place)
        {
            const RAPIER = this.game.RAPIER
            const chassis = this.game.physicalVehicle.chassis.physical.body
            const obstacle = (collider) =>
            {
                const corps = collider.parent()
                return !corps || corps === chassis || !corps.isDynamic()
            }
            this.place = {
                chassis,
                obstacle,
                fixe: (collider) => collider.parent() !== chassis && obstacle(collider),
                capteurs: RAPIER.QueryFilterFlags.EXCLUDE_SENSORS,
                forme: new RAPIER.Capsule(this.demiHauteur, this.rayon),
                rotation: { x: 0, y: 0, z: 0, w: 1 },
            }
        }
        return this.place
    }

    /**
     * Pieds posés au sol en (x, z), en cherchant le sol sous `haut`. Null si le sol est plus haut
     * que `solMax` ou si la capsule du personnage n'y tient pas.
     */
    poserSur(x, z, haut, solMax = Infinity)
    {
        const RAPIER = this.game.RAPIER
        const monde = this.game.physics.world
        const f = this.filtresPlace()
        const bas = monde.castRay(new RAPIER.Ray({ x, y: haut, z }, { x: 0, y: -1, z: 0 }), 10, true, f.capteurs, undefined, this.collider, f.chassis, f.fixe)
        if(!bas)
            return null
        const sol = haut - bas.timeOfImpact
        if(sol > solMax)
            return null
        const pos = { x, y: sol + 0.08 + this.demiHauteur + this.rayon, z }
        if(monde.intersectionWithShape(pos, f.rotation, f.forme, f.capteurs, undefined, this.collider, undefined, f.obstacle))
            return null
        return new THREE.Vector3(x, sol + 0.05, z)
    }

    /**
     * Une place libre à côté de la voiture : à gauche, à droite, derrière, devant. Chaque essai vérifie
     * qu'aucun mur ne sépare la voiture de la place (sinon on se retrouvait dans la pièce voisine) et
     * que la capsule du personnage y tient. Renvoie { position (pieds au sol), direction } ou null.
     */
    placeLibre(centre, avant)
    {
        const RAPIER = this.game.RAPIER
        const monde = this.game.physics.world
        const f = this.filtresPlace()

        const a = TMP.set(avant.x, 0, avant.z)
        if(a.lengthSq() < 1e-6)
            a.set(1, 0, 0)
        a.normalize()
        const gauche = new THREE.Vector3(a.z, 0, - a.x)
        const essais = [
            [ gauche, 1.9 ], [ gauche.clone().negate(), 1.9 ], [ a.clone().negate(), 2.8 ], [ a.clone(), 3 ],
            [ gauche, 2.7 ], [ gauche.clone().negate(), 2.7 ], [ a.clone().negate(), 3.8 ],
        ]
        const hauteur = centre.y + 0.1
        for(const [ direction, distance ] of essais)
        {
            // pas de mur entre la voiture et la place (rayon à mi-hauteur, puis plus bas)
            let bloque = false
            for(const dy of [ 0, -0.55 ])
            {
                const rayon = new RAPIER.Ray({ x: centre.x, y: hauteur + dy, z: centre.z }, { x: direction.x, y: 0, z: direction.z })
                if(monde.castRay(rayon, distance + this.rayon + 0.1, true, f.capteurs, undefined, this.collider, f.chassis, f.fixe))
                    bloque = true
            }
            if(bloque)
                continue

            const position = this.poserSur(centre.x + direction.x * distance, centre.z + direction.z * distance, hauteur + 1.6, centre.y + 0.6)
            if(position)
                return { position, direction: direction.clone() }
        }
        return null
    }

    descendre(force = false)
    {
        const voiture = this.game.physicalVehicle
        if(!force && voiture.xzSpeed > 3)
        {
            this.montrerIndice(t({ fr: 'Ralentis pour descendre', en: 'Slow down to get out' }), 1.5)
            return
        }
        const place = this.placeLibre(voiture.position, voiture.forward)
        if(!place && !force)
        {
            this.montrerIndice(t({ fr: 'Pas la place de descendre ici', en: 'No room to get out here' }), 1.8)
            return
        }
        // « Entrer » ou « Pêcher » depuis la voiture : on la laisse à l'arrêt, sans conducteur
        if(force)
        {
            const corps = voiture.chassis.physical.body
            corps.setLinvel({ x: 0, y: Math.min(0, corps.linvel().y), z: 0 }, true)
            corps.setAngvel({ x: 0, y: 0, z: 0 }, true)
        }
        const cote = place ? place.direction : new THREE.Vector3(0, 0, 1)
        const depart = place ? place.position : voiture.position.clone().setY(voiture.position.y + 1.2)

        this.actif = true
        this.collider.setEnabled(true)
        this.placer(depart)
        this.cap = Math.atan2(cote.x, cote.z)
        this.vitesse.copy(cote).multiplyScalar(1.5)
        this.vitesse.y = 3
        this.model.visible = true
        // à pied, la caméra se rapproche un peu (moins sur téléphone, où l'écran est étroit)
        this.zoomVoiture = this.game.view.zoom.baseRatio
        this.game.view.zoom.baseRatio = Math.max(this.zoomVoiture, this.tactile() ? 0.3 : 0.45)
        const derriere = this.game.view.tps?.choix === 'tps'
        this.montrerIndice(this.tactile()
            ? (derriere ? t({ fr: 'Glisse à droite pour tourner la vue, « Monter » pour reprendre la voiture', en: 'Slide on the right to turn the view, "Get in" to drive again' })
                : t({ fr: '« Monter » pour reprendre la voiture', en: '"Get in" takes you back to the car' }))
            : (derriere ? t({ fr: 'La souris tourne la vue (clic : souris verrouillée). F remonte en voiture.', en: 'The mouse turns the view (click to lock it). F gets back in the car.' })
                : t({ fr: 'F pour remonter dans la voiture, P pour les patins', en: 'F to get back in the car, P for skates' })), 3.5)
        this.game.achievements.setProgress('pieton', 1)
    }

    monter()
    {
        const voiture = this.game.physicalVehicle
        // la voiture garée de l'autre côté du mur : on ne monte pas à travers
        if(this.game.salle?.batiment)
        {
            this.montrerIndice(t({ fr: 'Sors d\'abord du bâtiment', en: 'Leave the building first' }), 1.5)
            return
        }
        // Yani : une voiture garée plus proche que la voiture active ? On la prend (sources/yani/Garage.js)
        const garage = this.game.garage
        const proche = this.voitureProche()
        if(garage && proche.fiche && proche.fiche !== garage.active && proche.distance <= RAYON)
            garage.prendre(proche.fiche)
        if(this.position.distanceTo(voiture.position) > RAYON)
        {
            this.montrerIndice(t({ fr: 'Rapproche-toi de la voiture', en: 'Get closer to the car' }), 1.5)
            return
        }
        this.actif = false
        this.nage = false
        this.collider.setEnabled(false)
        this.model.visible = false
        this.placer(new THREE.Vector3(0, -50, 0))
        if(typeof this.zoomVoiture === 'number')
            this.game.view.zoom.baseRatio = this.zoomVoiture
        this.cacherIndice()
        this.indiceVoiture = false
    }

    /** téléportation (carte, R) : la voiture est posée au point, le piéton à côté, jamais sur le toit */
    teleporter(position, rotation = 0)
    {
        if(!this.actif)
            return
        const avant = new THREE.Vector3(Math.cos(rotation), 0, - Math.sin(rotation))
        const sol = new THREE.Vector3(position.x, 1.1, position.z)
        const place = this.placeLibre(sol, avant)
        const cible = place ? place.position : sol.addScaledVector(new THREE.Vector3(avant.z, 0, - avant.x), 2.2)
        this.placer(cible)
        if(place)
            this.cap = Math.atan2(- place.direction.x, - place.direction.z)
    }

    // ------------------------------------------------------------------ physique, avant le pas de Rapier

    updatePrePhysics()
    {
        if(!this.actif)
            return

        const R = REGLAGES
        // même pas de temps que Rapier (ticker.deltaScaled, déjà plafonné par le ticker) : un plafond
        // plus bas ici ralentissait le personnage sous 40 images par seconde
        const dt = this.game.ticker.deltaScaled
        const t = this.game.ticker.elapsed
        const libre = this.game.player.state === Player.STATE_DEFAULT
        const entree = libre ? this.direction() : NUL.set(0, 0, 0)
        const course = libre && (this.game.inputs.actions.get('boost').active || !!this.game.inputs.tactile?.verrou)
        const niveauEau = this.game.water.surfaceElevation

        // nage : l'eau monte au-dessus de la taille
        const profondeur = niveauEau - this.position.y
        if(!this.nage && profondeur > 0.9)
        {
            this.nage = true
            this.patins = false
            this.p.patinG.visible = this.p.patinD.visible = false
            this.game.achievements.setProgress('nage', 1)
        }
        else if(this.nage && profondeur < 0.75 && this.auSol)
            this.nage = false

        // se hisser : en nageant contre un bord, on monte le long de la paroi et on passe par-dessus.
        // On continue tant qu'on pousse contre le bord (1 s au plus) et on ne sort de l'eau qu'une fois
        // posé dessus : avant, la nage s'arrêtait sous la margelle et on retombait (yo-yo côté nord).
        const pousse = entree.lengthSq() > 0.01
        if((this.nage || this.hisse > 0) && this.bloque && pousse && this.hisseTotal < 1)
            this.hisse = Math.max(this.hisse, 0.3)
        if(this.hisse > 0)
        {
            this.hisse -= dt
            this.hisseTotal += dt
            if(!pousse)
                this.hisse = 0
            // tant que les pieds ne dépassent pas la margelle, on continue de monter : là où le sol
            // du terrain fait une pente au bord du bassin, on n'est plus « bloqué » et on retombait
            else if(this.position.y < niveauEau + 0.45 && this.hisseTotal < 1)
                this.hisse = Math.max(this.hisse, dt * 2)
        }
        else if(this.auSol || !this.nage)
            this.hisseTotal = 0

        // --- horizontal
        const vh = TMP.set(this.vitesse.x, 0, this.vitesse.z)
        if(this.nage)
        {
            const cible = entree.clone().multiplyScalar(R.nage)
            vh.lerp(cible, 1 - Math.exp(- 3 * dt))
        }
        else if(this.patins)
        {
            const max = course ? R.patinsPoussee : R.patins
            const v = vh.length()
            // freiner : la touche de frein, ou tirer à l'opposé de la glisse (arrêt en chasse-neige)
            const oppose = v > 1 && entree.lengthSq() > 0.25 && (entree.x * vh.x + entree.z * vh.z) / (v * entree.length()) < -0.55
            const frein = libre && (this.game.inputs.actions.get('brake').active || oppose)
            this.freinePatins = frein && v > 0.5
            if(frein && this.auSol)
            {
                vh.setLength(Math.max(0, v - R.freinPatins * dt))
            }
            else if(entree.lengthSq() > 0.01)
            {
                // on tourne la glisse vers l'entrée, à vitesse angulaire limitée (dérapage)
                const capVoulu = Math.atan2(entree.x, entree.z)
                const capActuel = v > 0.3 ? Math.atan2(vh.x, vh.z) : capVoulu
                const nouveau = angleVers(capActuel, capVoulu, this.auSol ? R.viragePatins : 1.2, dt)
                const vitesseCible = Math.min(max, v + R.accelPatins * entree.length() * dt * (course ? 1.6 : 1))
                // l'élan se perd doucement, au même rythme quelle que soit la cadence d'image
                vh.set(Math.sin(nouveau), 0, Math.cos(nouveau)).multiplyScalar(Math.max(vitesseCible, v * Math.exp(- 0.15 * dt)))
                if(vh.length() > max)
                    vh.setLength(amortir(vh.length(), max, 2, dt))
            }
            else if(this.auSol)
            {
                // roue libre
                vh.setLength(Math.max(0, v - R.frottementPatins * dt))
            }
        }
        else
        {
            const max = course ? R.course : R.marche
            const cible = entree.clone().multiplyScalar(max)
            const accel = this.auSol ? (cible.lengthSq() > vh.lengthSq() ? R.accelSol : R.freinSol) : R.accelAir
            const ecart = cible.sub(vh)
            const pas = accel * dt
            if(ecart.length() <= pas)
                vh.add(ecart)
            else
                vh.addScaledVector(ecart.normalize(), pas)
        }

        // --- vertical
        if(this.auSol)
            this.tempsEnLAir = 0
        else
            this.tempsEnLAir += dt

        // saut mémorisé en temps de simulation : il tient au moins trois images, même à 20 i/s
        const sautMemorise = this.sautTampon > 0
        this.sautTampon -= dt
        const peutSauter = (this.auSol || this.tempsEnLAir < R.coyote) && !this.sautEnCours
        if(this.hisse > 0)
        {
            this.vitesse.y = 3.6
            vh.copy(entree).multiplyScalar(1.6)
        }
        else if(this.nage)
        {
            const cibleY = niveauEau - 0.98 + Math.sin(t * 2.4) * 0.03
            this.vitesse.y = amortir(this.vitesse.y, (cibleY - this.position.y) * 5, 8, dt)
            if(sautMemorise && profondeur < 1.2)
            {
                this.vitesse.y = 5.5
                this.sautTampon = 0
            }
        }
        else if(sautMemorise && peutSauter)
        {
            const h = this.patins ? R.hauteurSautPatins : R.hauteurSaut
            this.vitesse.y = Math.sqrt(2 * R.gravite * h)
            this.sautTampon = 0
            this.sautEnCours = true
            this.auSol = false
            this.tempsEnLAir = R.coyote
            this.ecrasementVitesse += 4
        }
        else
        {
            let g = R.gravite
            if(this.vitesse.y < 0)
                g *= R.graviteChute
            else if(!this.game.inputs.actions.get('suspensions').active && !this.sautAuto)
                g *= R.graviteRelache
            this.vitesse.y = Math.max(- R.vitesseMaxChute, this.vitesse.y - g * dt)
            if(this.auSol && this.vitesse.y < 0)
                this.vitesse.y = -1
        }

        this.vitesse.x = vh.x
        this.vitesse.z = vh.z

        // --- déplacement avec collisions
        const voulu = { x: this.vitesse.x * dt, y: this.vitesse.y * dt, z: this.vitesse.z * dt }
        this.controleur.computeColliderMovement(this.collider, voulu, this.filtre)
        const m = this.controleur.computedMovement()
        const etaitAuSol = this.auSol
        this.auSol = this.controleur.computedGrounded()
        const vouluH = Math.hypot(voulu.x, voulu.z)
        this.bloque = vouluH > 0.002 && Math.hypot(m.x, m.z) < vouluH * 0.4

        // coincé en descendant une falaise de relief, entre deux rochers (campus, côté sud) : on ne pouvait
        // plus ni descendre ni remonter sans penser à sauter. Après une demi-seconde à pousser sans avancer,
        // si le sol est nettement plus bas un peu plus loin, le personnage saute tout seul
        if(this.auSol && pousse && this.bloque && !this.nage && !this.patins)
            this.coince = (this.coince ?? 0) + dt
        else
            this.coince = 0
        if(this.coince > 0.5)
        {
            this.coince = 0
            if(this.videDevant(entree))
            {
                // saut entier, comme touche tenue
                this.sautTampon = 0.15
                this.sautAuto = true
            }
        }

        // on garde la vitesse réellement obtenue : contre un mur, Rapier fait glisser le long de la paroi et
        // on garde ce glissement (la part qui entre dans le mur est perdue, pas celle qui le longe) ; un
        // plafond coupe le saut. Avant, chaque axe était coupé à part : contre un mur en biais, on collait.
        if(dt > 0)
        {
            const obtenuH = Math.hypot(m.x, m.z)
            if(obtenuH < vouluH * 0.98)
            {
                this.vitesse.x = m.x / dt
                this.vitesse.z = m.z / dt
            }
            if(this.vitesse.y > 0 && m.y < voulu.y * 0.5)
                this.vitesse.y = 0
        }

        if(this.auSol && !etaitAuSol)
        {
            // atterrissage : l'écrasement dépend de la vitesse de chute
            const impact = Math.min(1, Math.max(0, - this.vitesseChute / 14))
            this.ecrasementVitesse -= 2 + impact * 9
            this.sautEnCours = false
            this.sautAuto = false
        }
        if(this.auSol)
            this.sautEnCours = this.vitesse.y > 0.5 && this.sautEnCours
        this.vitesseChute = this.vitesse.y

        const p = this.corps.translation()
        this.corps.setNextKinematicTranslation({ x: p.x + m.x, y: p.y + m.y, z: p.z + m.z })

        // chute hors du monde (une seule demande de retour, pas une par image)
        if(p.y < -20 && !this.retourEnCours)
        {
            this.retourEnCours = true
            this.game.player.respawn(null, () => { this.retourEnCours = false })
        }
    }

    updatePostPhysics()
    {
        if(!this.actif)
            return
        const p = this.corps.translation()
        this.position.set(p.x, p.y, p.z)
    }

    // ------------------------------------------------------------------ animation

    updateVisuel()
    {
        if(!this.actif)
            return

        const dt = Math.min(this.game.ticker.delta, 1 / 20)
        const t = this.game.ticker.elapsed
        const p = this.p
        const vh = Math.hypot(this.vitesse.x, this.vitesse.z)

        // orientation : on regarde là où on va, en tournant vite mais sans à-coup (vitesse angulaire
        // plafonnée : un demi-tour prend un quart de seconde, un pas de côté moins)
        if(vh > 0.4)
            this.cap = tourner(this.cap, Math.atan2(this.vitesse.x, this.vitesse.z), this.patins ? 9 : 16, this.patins ? 8 : 13, dt)
        const acceleration = dt > 0 ? (vh - this.vhPrecedente) / dt : 0
        this.vhPrecedente = vh
        this.elan = amortir(this.elan, THREE.MathUtils.clamp(acceleration * 0.03, -0.3, 0.3), 6, dt)
        const vitesseCap = Math.atan2(Math.sin(this.cap - this.capPrecedent), Math.cos(this.cap - this.capPrecedent)) / Math.max(dt, 1e-4)
        this.capPrecedent = this.cap
        this.inclinaison = amortir(this.inclinaison, THREE.MathUtils.clamp(- vitesseCap * vh * 0.025, -0.45, 0.45), 8, dt)

        // ressort d'écrasement (atterrissage, saut)
        this.ecrasementVitesse += (- this.ecrasement * 260 - this.ecrasementVitesse * 16) * dt
        this.ecrasement += this.ecrasementVitesse * dt
        const s = THREE.MathUtils.clamp(this.ecrasement, -0.35, 0.3)

        const surelevation = this.patins ? 0.077 * ECHELLE : 0
        this.model.position.set(this.position.x, this.position.y + surelevation, this.position.z)
        this.model.rotation.set(0, this.cap, 0)
        this.model.scale.set(ECHELLE * (1 - s * 0.5), ECHELLE * (1 + s), ECHELLE * (1 - s * 0.5))

        // pose cible
        const c = {
            bassinY: 0, bassinX: 0, bassinZ: this.inclinaison, bassinRY: 0, torseX: 0, torseY: 0, teteX: 0, teteY: 0, sacX: 0,
            hancheGX: 0, hancheDX: 0, hancheGZ: 0, hancheDZ: 0, genouGX: 0, genouDX: 0, chevilleGX: 0, chevilleDX: 0,
            epauleGX: 0, epauleDX: 0, epauleGZ: 0.1, epauleDZ: -0.1, epauleGY: 0, epauleDY: 0, coudeGX: -0.15, coudeDX: -0.15,
        }

        if(this.nage)
        {
            // crawl
            this.phase += dt * (2.2 + vh * 1.4)
            const a = this.phase
            c.bassinX = 1.25
            c.bassinY = 0.15
            c.teteX = -0.9
            c.epauleGX = - a % (Math.PI * 2)
            c.epauleDX = - (a + Math.PI) % (Math.PI * 2)
            c.epauleGZ = 0.25
            c.epauleDZ = -0.25
            c.coudeGX = -0.3
            c.coudeDX = -0.3
            c.hancheGX = Math.sin(t * 11) * 0.3
            c.hancheDX = - Math.sin(t * 11) * 0.3
            c.genouGX = 0.15
            c.genouDX = 0.15
            c.chevilleGX = 0.6
            c.chevilleDX = 0.6
            this.poserDirect(c, 'epauleGX', 'epauleDX')
        }
        else if(!this.auSol && this.tempsEnLAir > 0.06)
        {
            // en l'air : jambes repliées à la montée, bras qui moulinent à la descente
            const monte = this.vitesse.y > 0
            c.hancheGX = monte ? -0.9 : -0.4
            c.genouGX = monte ? 1.3 : 0.5
            c.hancheDX = monte ? 0.25 : -0.1
            c.genouDX = monte ? 0.35 : 0.4
            c.epauleGZ = monte ? 0.5 : 1.1 + Math.sin(t * 16) * 0.35
            c.epauleDZ = monte ? -0.5 : -1.1 - Math.sin(t * 16 + 1) * 0.35
            c.epauleGX = monte ? -0.6 : -0.2
            c.epauleDX = monte ? 0.4 : -0.2
            c.coudeGX = -0.6
            c.coudeDX = -0.6
            c.torseX = monte ? 0.15 : -0.1
            c.teteX = monte ? -0.15 : 0.2
        }
        else if(this.patins)
        {
            // patinage : accroupi, poussées latérales alternées
            const pousse = vh > 1 && this.direction().lengthSq() > 0.01
            this.phase += vh * dt / 2.4 * Math.PI * 2 * (pousse ? 1 : 0.2)
            const a = this.phase
            const amp = pousse ? Math.min(1, vh / 6) : 0
            // La jambe d'appui pliée (hanche -0,45, genou 0,75) ne raccourcit que de 3,5 cm : en baissant le
            // bassin de 7 cm, les roues passaient de 4 à 6 cm sous le sol.
            c.bassinY = -0.033
            c.torseX = 0.35 + vh * 0.012
            c.hancheGX = -0.45 + Math.max(0, Math.sin(a)) * 0.5 * amp
            c.hancheDX = -0.45 + Math.max(0, - Math.sin(a)) * 0.5 * amp
            c.hancheGZ = 0.08 + Math.max(0, Math.sin(a)) * 0.45 * amp
            c.hancheDZ = -0.08 - Math.max(0, - Math.sin(a)) * 0.45 * amp
            c.genouGX = 0.75 - Math.max(0, Math.sin(a)) * 0.4 * amp
            c.genouDX = 0.75 - Math.max(0, - Math.sin(a)) * 0.4 * amp
            c.chevilleGX = -0.3
            c.chevilleDX = -0.3
            c.epauleGX = pousse ? Math.sin(a) * 0.7 : 0.5
            c.epauleDX = pousse ? - Math.sin(a) * 0.7 : 0.5
            c.epauleGZ = pousse ? 0.2 : 0.35
            c.epauleDZ = pousse ? -0.2 : -0.35
            c.coudeGX = -0.4
            c.coudeDX = -0.4
            c.teteX = -0.3
        }
        else
        {
            // marche / course / repos, sans glisse des pieds.
            // Chaque jambe a un appui (pied posé, qui recule sous le corps exactement à la vitesse du
            // corps) puis un retour en l'air. Le pied posé avance en ligne droite au sol (angle de hanche en
            // arc sinus) et le bassin suit l'arc de la jambe d'appui (pendule inversé) : le pied ne flotte
            // pas et ne s'enfonce pas. La longueur d'un cycle (deux pas) découle de la jambe (JAMBE), de
            // l'amplitude et de la part d'appui : en marchant l'appui dure 60 % du cycle, en courant 30 %
            // (les deux pieds quittent le sol). Avant, le pied posé suivait le corps à 85 % de sa vitesse.
            const vr = vh * this.game.ticker.scale
            const allure = THREE.MathUtils.smoothstep(vr, 1.2, 4.2)
            const sprint = THREE.MathUtils.smoothstep(vr, 5.8, 8.6)
            const amp = Math.min(1, vr / 0.8)
            const appui = THREE.MathUtils.lerp(THREE.MathUtils.lerp(0.6, 0.4, allure), 0.3, sprint)
            const A = THREE.MathUtils.lerp(THREE.MathUtils.lerp(0.42, 0.6, allure), 0.8, sprint) * amp
            const cycle = Math.max(0.25, 2 * JAMBE * Math.sin(A) / appui)
            this.pas = ((this.pas ?? 0) + vr * dt / cycle) % 1
            const genouVol = THREE.MathUtils.lerp(THREE.MathUtils.lerp(0.75, 1.25, allure), 1.8, sprint) * amp
            const genouAppui = 0.06 + allure * 0.12 * amp
            // vitesse angulaire de la hanche pendant l'appui, aux deux bouts (par unité de cycle)
            const vitesseAppui = - 2 * Math.tan(A) / appui
            const jambe = (u) =>
            {
                if(u < appui)
                {
                    const w = u / appui
                    // pied au sol qui recule en ligne droite : sin θ linéaire
                    const angle = Math.asin(Math.sin(A) * (1 - 2 * w))
                    return { angle, genou: genouAppui, cheville: (0.15 - 0.55 * w) * amp, sol: true }
                }
                // retour en l'air : courbe d'Hermite de - A à + A dont la vitesse angulaire, au départ comme à
                // la pose, est celle de l'appui. Le pied quitte le sol et s'y pose déjà à la vitesse du sol
                // (avant, il arrivait au ralenti puis le genou se dépliait d'un coup : en course, le pied
                // filait à deux fois la vitesse du corps au ras du sol, juste avant l'appui)
                const w = (u - appui) / (1 - appui)
                const w2 = w * w, w3 = w2 * w
                const pente = vitesseAppui * (1 - appui)
                const angle = (2 * w3 - 3 * w2 + 1) * (- A) + (w3 - 2 * w2 + w) * pente + (- 2 * w3 + 3 * w2) * A + (w3 - w2) * pente
                const pli = Math.sin(Math.PI * w)
                return { angle, genou: genouAppui + pli * pli * genouVol, cheville: (- 0.4 + 0.55 * w) * amp, sol: false, w }
            }
            const g = jambe(this.pas)
            const d = jambe((this.pas + 0.5) % 1)
            const avantG = A > 0 ? g.angle / Math.max(A, 1e-3) : 0

            c.hancheGX = - g.angle
            c.hancheDX = - d.angle
            c.genouGX = g.genou
            c.genouDX = d.genou
            c.chevilleGX = g.cheville
            c.chevilleDX = d.cheville

            // bassin : sur l'arc de la jambe d'appui (repère du modèle), petit bond pendant la phase en l'air
            const L = JAMBE / ECHELLE
            const hauteur = (j) => - L * (1 - Math.cos(j.angle)) - (j.genou - 0.06) * 0.05
            let bassin
            if(g.sol || d.sol)
                bassin = Math.max(g.sol ? hauteur(g) : - Infinity, d.sol ? hauteur(d) : - Infinity)
            else
            {
                // les deux pieds en l'air (course) : petit bond entre deux appuis
                const k = THREE.MathUtils.clamp(((this.pas % 0.5) - appui) / Math.max(0.5 - appui, 1e-3), 0, 1)
                bassin = - L * (1 - Math.cos(A)) + Math.sin(Math.PI * k) * 0.035 * allure
            }
            c.bassinY = bassin * amp

            // bras opposés aux jambes ; en course, coudes à angle droit
            const bras = THREE.MathUtils.lerp(0.9, 1.15, allure)
            c.epauleGX = g.angle * bras
            c.epauleDX = d.angle * bras
            c.epauleGZ = 0.12 + allure * 0.08
            c.epauleDZ = - 0.12 - allure * 0.08
            c.coudeGX = - (0.25 + Math.max(0, - g.angle) * 0.6 * (1 - allure) + allure * 1.0 + sprint * 0.3) * Math.max(amp, 0.4)
            c.coudeDX = - (0.25 + Math.max(0, - d.angle) * 0.6 * (1 - allure) + allure * 1.0 + sprint * 0.3) * Math.max(amp, 0.4)
            c.bassinZ += - avantG * 0.04 * amp
            c.bassinRY = - avantG * 0.1 * amp
            c.torseY = avantG * 0.14 * amp
            c.torseX = (THREE.MathUtils.lerp(0.04, 0.2, allure) + sprint * 0.12) * amp + this.elan
            c.teteX = - c.torseX * 0.6
            c.teteY = - avantG * 0.06 * amp
            c.sacX = Math.sin(this.pas * Math.PI * 4) * 0.05 * amp
            const repos = Math.max(0, 1 - vr / 0.8)
            this.locomotion = amp

            // au repos : respiration, poids qui passe d'une jambe à l'autre, coup d'œil de temps en temps
            const poids = Math.sin(t * 0.6)
            c.bassinY += Math.sin(t * 2.1) * 0.006 * repos
            c.bassinZ += poids * 0.035 * repos
            c.hancheGZ = Math.max(0, poids) * 0.06 * repos
            c.hancheDZ = - Math.max(0, - poids) * 0.06 * repos
            c.genouGX += Math.max(0, - poids) * 0.12 * repos
            c.genouDX += Math.max(0, poids) * 0.12 * repos
            c.torseX += Math.sin(t * 2.1) * 0.02 * repos
            c.epauleGZ += Math.sin(t * 2.1) * 0.03 * repos
            c.epauleDZ -= Math.sin(t * 2.1) * 0.03 * repos
            c.teteY += Math.sin(t * 0.37) * 0.3 * repos
        }

        // on lisse vers la pose cible ; en marchant, à peine (un lissage lent rabotait l'amplitude des pas
        // et faisait glisser les pieds)
        const k = this.nage || this.patins || !this.auSol ? 18 : 18 + 100 * (this.locomotion ?? 0)
        // En course, l'appui ne dure que 5 images : même un lissage court laissait le pied posé suivre le
        // corps (pied d'appui à 0,5 à 1,2 fois la vitesse du corps, sprint 4). Au sol et en mouvement, les
        // jambes et le bassin prennent la pose calculée telle quelle ; le lissage ne sert plus qu'aux
        // passages (atterrissage, arrêt, patins), par un fondu de 0,1 s vers la pose directe.
        const directVoulu = !this.nage && !this.patins && this.auSol && (this.locomotion ?? 0) > 0.05 ? 1 : 0
        this.direct = amortir(this.direct ?? 0, directVoulu, 30, dt)
        const direct = this.direct > 0.995 ? 1 : this.direct
        this.locomotion = 0
        const r = (nom, axe, valeur) =>
        {
            p[nom].rotation[axe] = amortir(p[nom].rotation[axe], valeur, k, dt)
        }
        // jambes et bassin : lissés, puis rapprochés de la pose exacte selon `direct`
        const j = (nom, axe, valeur) =>
        {
            const lisse = amortir(p[nom].rotation[axe], valeur, k, dt)
            p[nom].rotation[axe] = lisse + (valeur - lisse) * direct
        }
        const bassinCible = this.repos.bassin.y + c.bassinY
        const bassinLisse = amortir(p.bassin.position.y, bassinCible, k, dt)
        p.bassin.position.y = bassinLisse + (bassinCible - bassinLisse) * direct
        r('bassin', 'x', c.bassinX)
        r('bassin', 'y', c.bassinRY)
        r('bassin', 'z', c.bassinZ)
        r('torse', 'x', c.torseX)
        r('torse', 'y', c.torseY)
        r('tete', 'x', c.teteX)
        r('tete', 'y', c.teteY)
        r('sac', 'x', c.sacX)
        for(const cote of [ 'G', 'D' ])
        {
            if(!this.nage)
                r(`epaule${cote}`, 'x', c[`epaule${cote}X`])
            r(`epaule${cote}`, 'z', c[`epaule${cote}Z`] + (this.nage ? 0 : cote === 'G' ? ECART_BRAS : - ECART_BRAS))
            r(`coude${cote}`, 'x', c[`coude${cote}X`])
            j(`hanche${cote}`, 'x', c[`hanche${cote}X`])
            r(`hanche${cote}`, 'z', c[`hanche${cote}Z`])
            j(`genou${cote}`, 'x', c[`genou${cote}X`])
            j(`cheville${cote}`, 'x', c[`cheville${cote}X`])
        }
    }

    poserDirect(c, ...noms)
    {
        // rotations continues (crawl) : pas de lissage, sinon le bras repart en arrière
        for(const nom of noms)
            this.p[nom.slice(0, -1)].rotation.x = c[nom]
    }

    // ------------------------------------------------------------------ indices à l'écran

    setIndice()
    {
        this.indice = document.createElement('div')
        this.indice.className = 'yani-indice'
        this.indice.setAttribute('role', 'status')
        document.body.appendChild(this.indice)
        const style = document.createElement('style')
        style.textContent = `
            .yani-indice {
                position: fixed; left: 50%; bottom: 28px; transform: translate(-50%, 12px);
                padding: 10px 18px; border-radius: 14px;
                background: rgba(16, 22, 44, 0.86); color: #eef1ff;
                font: 600 15px/1.2 "Nunito", system-ui, sans-serif; letter-spacing: 0.01em;
                box-shadow: 0 6px 24px rgba(5, 8, 20, 0.45);
                opacity: 0; pointer-events: none;
                transition: opacity 0.25s ease-in, transform 0.25s ease-in;
                z-index: 20;
            }
            .yani-indice.visible { opacity: 1; transform: translate(-50%, 0); }
        `
        document.head.appendChild(style)

        // près de la voiture, on rappelle la touche
        const boutons = this.game.inputs.interactiveButtons
        const bouton = boutons.items.get('voiture')
        this.game.ticker.events.on('tick', () =>
        {
            const voiture = this.game.physicalVehicle

            // bouton tactile : « Descendre » à l'arrêt, « Monter » à côté de la voiture
            if(bouton)
            {
                const libre = this.game.player.state === Player.STATE_DEFAULT && this.game.inputs.filters.has('wandering')
                // dans une salle, la voiture est dehors, derrière le mur : pas de « Monter »
                const dedans = !!this.game.salle?.batiment
                const proche = this.actif && !dedans ? this.voitureProche() : null
                const texte = !this.actif && voiture.xzSpeed < 3 ? t(TXT_DESCENDRE)
                    : proche && proche.distance < RAYON ? (proche.fiche && this.game.garage.fiches.length > 1 ? `${t(TXT_MONTER)} · ${this.game.garage.nom(proche.fiche)}` : t(TXT_MONTER))
                    : null
                if(libre && texte)
                {
                    if(bouton.element.textContent !== texte)
                        bouton.element.textContent = texte
                    if(!boutons.list.has('voiture'))
                        boutons.addItems(['voiture'])
                }
                else if(boutons.list.has('voiture'))
                    boutons.removeItems(['voiture'])
            }

            if(this.actif)
            {
                const voisine = this.game.salle?.batiment ? null : this.voitureProche()
                const proche = !!voisine && voisine.distance < RAYON
                // « F Conduire — Monoplace F1 » : le nom suit la voiture la plus proche
                const texte = proche ? (voisine.fiche ? t(TXT_CONDUIRE) + this.game.garage.nom(voisine.fiche) : t({ fr: 'F pour monter dans la voiture', en: 'F to get in the car' })) : null
                // une indication passagère (patins, pêche…) passe devant ; l'indice F revient ensuite
                // (bug 22 de l'audit : il disparaissait pour de bon après une autre indication)
                const passagere = performance.now() < this.indicePassagereJusqua
                const affiche = this.indice.classList.contains('visible') && this.indice.textContent === texte
                const intro = this.game.inputs.filters.has('intro')
                if(proche && !passagere && !affiche && !intro && !this.tactile())
                {
                    this.montrerIndice(texte, 0)
                    this.indiceVoiture = texte
                }
                else if((!proche || intro) && this.indiceVoiture)
                {
                    if(this.indice.textContent === this.indiceVoiture)
                        this.cacherIndice()
                    this.indiceVoiture = false
                }
            }
        }, 8)
    }

    /** la voiture la plus proche (garée ou active) : { fiche, distance } ; fiche = null sans garage */
    voitureProche()
    {
        if(this.game.garage?.pret)
            return this.game.garage.plusProche(this.position)
        this.procheSeule ??= { fiche: null, distance: 0 }
        this.procheSeule.distance = this.position.distanceTo(this.game.physicalVehicle.position)
        return this.procheSeule
    }

    /** sur écran tactile, les indications au clavier n'ont pas de sens : les boutons sont à l'écran */
    tactile()
    {
        return document.documentElement.classList.contains('is-mode-touch')
    }

    montrerIndice(texte, duree = 2)
    {
        this.indice.textContent = texte
        this.indice.classList.add('visible')
        clearTimeout(this.minuteur)
        this.indicePassagereJusqua = duree > 0 ? performance.now() + duree * 1000 : 0
        if(duree > 0)
            this.minuteur = setTimeout(() => this.cacherIndice(), duree * 1000)
    }

    cacherIndice()
    {
        this.indice.classList.remove('visible')
        this.indicePassagereJusqua = 0
    }

    /** le sol 2,4 m devant (dans la direction voulue) est-il plus bas d'un mètre au moins, ou absent ?
     *  (2,4 m : au-delà du rocher qui bloque, au pied de la pente) */
    videDevant(entree)
    {
        const R = this.game.RAPIER
        const n = Math.hypot(entree.x, entree.z)
        if(!R || n < 0.01)
            return false
        const x = this.position.x + entree.x / n * 2.4
        const z = this.position.z + entree.z / n * 2.4
        const fixe = (collider) => !!collider.parent()?.isFixed()
        const hit = this.game.physics.world.castRay(new R.Ray({ x, y: this.position.y + 3, z }, { x: 0, y: - 1, z: 0 }), 40, true,
            R.QueryFilterFlags.EXCLUDE_SENSORS, undefined, this.collider, undefined, fixe)
        return !hit || 3 - hit.timeOfImpact < - 1
    }
}
