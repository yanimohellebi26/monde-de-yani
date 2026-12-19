import * as THREE from 'three/webgpu'
import { attribute } from 'three/tsl'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { Game } from '../Game/Game.js'
import { InstancedGroup } from '../Game/InstancedGroup.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'

/**
 * Objets dégommables : caisses, cônes, dominos, pneus, quilles, pop-corn, livres, vinyles, barils.
 *
 * Chaque agent pose les siens dans sources/yani/degommables/<agent>.json, lus tous ici :
 *
 *   [ { "type": "caisse", "x": 12, "z": -4, "rot": 30 }, … ]
 *
 *   type   l'un des types de TYPES ci-dessous (un type inconnu est signalé dans la console et ignoré)
 *   x, z   position au sol, en mètres, repère du jeu (comme blender/layout.json : nord = −z)
 *   rot    facultatif, degrés, sens horaire vu du dessus, 0 = nord (convention de layout.json).
 *          Pour domino, livre et vinyle, c'est la direction vers laquelle regarde leur face large :
 *          une rangée de dominos alignée dans la direction rot tombe en chaîne.
 *   y      facultatif, mètres au-dessus du sol trouvé (pour poser sur une table ou au 2e étage d'une pyramide)
 *   pile   facultatif, nombre d'objets empilés à cet endroit (murs de pneus, tours de caisses), 1 par défaut
 *   echelle facultatif, taille relative (0,5 à 2), 1 par défaut
 *   chaine facultatif, nom d'une chaîne de dominos : les objets qui portent le même nom, dans l'ordre du
 *          fichier, forment une file qui tombe en chaîne quand l'onde du klaxon la touche (au lieu de sauter)
 *
 * Le sol est trouvé par un rayon vertical vers les corps fixes (terrain, routes, décor). Un objet dont le sol
 * n'est pas encore chargé (îlot chargé à la demande) attend et réessaie à l'approche.
 *
 * Physique : un corps Rapier dynamique par objet, endormi tant que rien ne le touche. Rendu : un InstancedMesh
 * par type (un appel de dessin par type, quel que soit le nombre d'objets). Un objet déplacé revient seul à sa
 * place 15 s après son dernier mouvement (petite apparition), ou tout de suite avec R ou « Tout remettre ».
 *
 * API : game.degommables.onde(position, rayon, force) fait sauter ce qui est proche (klaxon) ;
 * .toutRemettre() ; .ajouter(liste, source) pour poser des objets en cours de partie.
 */

const RETOUR_APRES = 15
const ECHELLE_MIN = 0.5
const ECHELLE_MAX = 2

// --------------------------------------------------------------------- géométries

const C = new THREE.Color()

/** une pièce : géométrie sans index, normales plates, couleur par sommet */
function piece(geometrie, couleur, { x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0 } = {})
{
    let g = geometrie.index ? geometrie.toNonIndexed() : geometrie
    g.deleteAttribute('uv')
    g.deleteAttribute('normal')
    g.rotateX(rx)
    g.rotateY(ry)
    g.rotateZ(rz)
    g.translate(x, y, z)
    g.computeVertexNormals()
    C.set(couleur)
    const n = g.attributes.position.count
    const couleurs = new Float32Array(n * 3)
    for(let i = 0; i < n; i++)
    {
        couleurs[i * 3] = C.r
        couleurs[i * 3 + 1] = C.g
        couleurs[i * 3 + 2] = C.b
    }
    g.setAttribute('color', new THREE.BufferAttribute(couleurs, 3))
    return g
}

const boite = (sx, sy, sz) => new THREE.BoxGeometry(sx, sy, sz)

/**
 * Les types. hauteur = hauteur totale (l'origine du corps est au milieu) ; geometrie(variante) rend les pièces
 * centrées sur l'origine du corps ; colliders dans le même repère ; variantes = couleurs propres à chaque
 * objet (un InstancedMesh par variante).
 */
export const TYPES = {
    caisse: {
        hauteur: 0.9,
        masse: 0.14,
        geometrie()
        {
            const s = 0.9, b = 0.1, h = s / 2 - b / 2
            const pieces = [ piece(boite(s - 0.04, s - 0.04, s - 0.04), '#c98d4e') ]
            const bois = '#8b5a2b'
            for(const a of [ -h, h ])
                for(const c of [ -h, h ])
                {
                    pieces.push(piece(boite(s, b, b), bois, { y: a, z: c }))
                    pieces.push(piece(boite(b, s, b), bois, { x: a, z: c }))
                    pieces.push(piece(boite(b, b, s), bois, { x: a, y: c }))
                }
            // une planche en diagonale sur deux faces
            pieces.push(piece(boite(0.08, 1.05, 0.03), bois, { z: s / 2 - 0.005, rz: Math.PI / 4 }))
            pieces.push(piece(boite(0.08, 1.05, 0.03), bois, { z: -s / 2 + 0.005, rz: -Math.PI / 4 }))
            return pieces
        },
        colliders: [ { shape: 'cuboid', parameters: [ 0.45, 0.45, 0.45 ] } ],
    },

    cone: {
        hauteur: 0.75,
        masse: 0.05,
        geometrie()
        {
            return [
                piece(boite(0.52, 0.05, 0.52), '#d9531a', { y: -0.35 }),
                piece(new THREE.ConeGeometry(0.21, 0.7, 10, 1, true), '#ff7b22', { y: 0 }),
                piece(new THREE.CylinderGeometry(0.115, 0.15, 0.14, 10, 1, true), '#f6f3ea', { y: 0.02 }),
            ]
        },
        colliders: [
            { shape: 'cuboid', parameters: [ 0.26, 0.025, 0.26 ], position: { x: 0, y: -0.35, z: 0 }, mass: 0.03 },
            { shape: 'cylinder', parameters: [ 0.34, 0.15 ], position: { x: 0, y: 0.03, z: 0 }, mass: 0.02 },
        ],
    },

    domino: {
        hauteur: 1.5,
        masse: 0.1,
        geometrie()
        {
            const pieces = [ piece(boite(0.26, 1.5, 0.74), '#f3ead8') ]
            const noir = '#1f2233'
            const point = (y, z) =>
            {
                for(const x of [ -0.135, 0.135 ])
                    pieces.push(piece(boite(0.02, 0.11, 0.11), noir, { x, y, z }))
            }
            // trait du milieu, 3 points en haut, 5 en bas
            for(const x of [ -0.135, 0.135 ])
                pieces.push(piece(boite(0.02, 0.04, 0.6), noir, { x }))
            point(0.5, -0.2); point(0.35, 0); point(0.2, 0.2)
            point(-0.2, -0.2); point(-0.2, 0.2); point(-0.35, 0); point(-0.5, -0.2); point(-0.5, 0.2)
            return pieces
        },
        colliders: [ { shape: 'cuboid', parameters: [ 0.13, 0.75, 0.37 ] } ],
    },

    pneu: {
        hauteur: 0.32,
        masse: 0.09,
        geometrie()
        {
            return [
                piece(new THREE.TorusGeometry(0.36, 0.15, 6, 14), '#26262c', { rx: Math.PI / 2 }),
                piece(new THREE.CylinderGeometry(0.24, 0.24, 0.12, 14), '#8d929c'),
            ]
        },
        colliders: [ { shape: 'cylinder', parameters: [ 0.16, 0.5 ] } ],
    },

    quille: {
        hauteur: 1.1,
        masse: 0.05,
        geometrie()
        {
            // profil d'une quille, de bas en haut (rayon, hauteur), tourné sur 10 côtés
            const profil = [ [ 0, 0 ], [ 0.12, 0 ], [ 0.17, 0.12 ], [ 0.19, 0.3 ], [ 0.16, 0.5 ], [ 0.09, 0.68 ], [ 0.08, 0.76 ], [ 0.11, 0.88 ], [ 0.1, 1.0 ], [ 0.05, 1.08 ], [ 0, 1.1 ] ]
            const corps = new THREE.LatheGeometry(profil.map(([ r, h ]) => new THREE.Vector2(r, h - 0.55)), 10)
            return [
                piece(corps, '#f7f4ee'),
                piece(new THREE.CylinderGeometry(0.087, 0.087, 0.035, 10, 1, true), '#d8323c', { y: 0.16 }),
                piece(new THREE.CylinderGeometry(0.083, 0.08, 0.035, 10, 1, true), '#d8323c', { y: 0.22 }),
            ]
        },
        colliders: [ { shape: 'cylinder', parameters: [ 0.55, 0.17 ], centerOfMass: { x: 0, y: -0.2, z: 0 }, mass: 0.05 } ],
    },

    popcorn: {
        hauteur: 1.05,
        masse: 0.05,
        geometrie()
        {
            const pieces = [ piece(new THREE.CylinderGeometry(0.42, 0.3, 0.8, 12, 1, true), '#f7f3ea', { y: -0.12 }) ]
            pieces.push(piece(new THREE.CylinderGeometry(0.3, 0.3, 0.02, 12), '#f7f3ea', { y: -0.51 }))
            // bandes rouges, inclinées comme le seau
            for(let i = 0; i < 6; i++)
            {
                const a = i / 6 * Math.PI * 2
                const r = 0.365
                const g = piece(boite(0.15, 0.81, 0.02), '#d7343f', { rx: -0.15 })
                g.rotateY(-a + Math.PI / 2)
                g.translate(Math.cos(a) * r, -0.12, Math.sin(a) * r)
                pieces.push(g)
            }
            // grains qui débordent
            const grains = [ [ 0, 0.36, 0, 0.17 ], [ 0.2, 0.3, 0.1, 0.13 ], [ -0.18, 0.31, 0.12, 0.14 ], [ 0.05, 0.3, -0.22, 0.14 ], [ -0.12, 0.42, -0.08, 0.12 ], [ 0.14, 0.44, -0.06, 0.11 ], [ -0.24, 0.3, -0.1, 0.11 ] ]
            for(const [ x, y, z, r ] of grains)
                pieces.push(piece(new THREE.IcosahedronGeometry(r, 0), '#fff2bd', { x, y, z, ry: x * 9 }))
            return pieces
        },
        colliders: [ { shape: 'cylinder', parameters: [ 0.47, 0.37 ], position: { x: 0, y: -0.05, z: 0 } } ],
    },

    livre: {
        hauteur: 0.95,
        masse: 0.06,
        variantes: [ '#b8323a', '#2f5fa8', '#2f8a5b', '#d39a2c', '#6b3fa0' ],
        geometrie(couleur)
        {
            return [
                piece(boite(0.24, 0.95, 0.68), couleur),
                // tranche des pages, côté opposé au dos
                piece(boite(0.2, 0.89, 0.04), '#f4ecd6', { z: 0.33 }),
                // deux filets dorés sur le dos
                piece(boite(0.25, 0.04, 0.02), '#e6c15a', { y: 0.3, z: -0.335 }),
                piece(boite(0.25, 0.04, 0.02), '#e6c15a', { y: -0.3, z: -0.335 }),
            ]
        },
        colliders: [ { shape: 'cuboid', parameters: [ 0.12, 0.475, 0.34 ] } ],
    },

    vinyle: {
        hauteur: 1.0,
        masse: 0.05,
        variantes: [ '#e2483d', '#f2c14e', '#4aa3df' ],
        geometrie(couleur)
        {
            // disque debout, face large vers +x
            return [
                piece(new THREE.CylinderGeometry(0.5, 0.5, 0.05, 18), '#16161c', { rz: Math.PI / 2 }),
                piece(new THREE.CylinderGeometry(0.17, 0.17, 0.056, 14), couleur, { rz: Math.PI / 2 }),
                piece(new THREE.CylinderGeometry(0.025, 0.025, 0.06, 6), '#f4ecd6', { rz: Math.PI / 2 }),
            ]
        },
        colliders: [ { shape: 'cylinder', parameters: [ 0.03, 0.5 ], quaternion: new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), Math.PI / 2) } ],
    },

    baril: {
        hauteur: 0.9,
        masse: 0.12,
        geometrie()
        {
            return [
                piece(new THREE.CylinderGeometry(0.32, 0.32, 0.9, 12), '#c8402e'),
                piece(new THREE.CylinderGeometry(0.33, 0.33, 0.05, 12, 1, true), '#5a2a22', { y: 0.22 }),
                piece(new THREE.CylinderGeometry(0.33, 0.33, 0.05, 12, 1, true), '#5a2a22', { y: -0.22 }),
            ]
        },
        colliders: [ { shape: 'cylinder', parameters: [ 0.45, 0.32 ] } ],
    },
}

// --------------------------------------------------------------------- fichiers des agents

const FICHIERS = import.meta.glob('./degommables/*.json', { eager: true, import: 'default' })

const HAUT = new THREE.Vector3(0, 1, 0)
const TMP = new THREE.Vector3()
const Q = new THREE.Quaternion()

export class Degommables
{
    constructor()
    {
        this.game = Game.getInstance()
        this.groupes = new Map()      // 'type' ou 'type#variante' → { def, base, references, instancedGroup }
        this.objets = []
        this.chaines = new Map()      // nom → maillons (objets), dans l'ordre du fichier
        this.enAttente = []
        this.sonDepuis = 0
        this.pret = false

        for(const [ chemin, liste ] of Object.entries(FICHIERS))
            this.ajouter(liste, chemin.replace(/^.*\//, ''))

        // R (retour sur la route) remet aussi tout en place
        this.game.inputs.events.on('respawn', (action) =>
        {
            if(action.active && !this.game.pieton?.actif)
                this.toutRemettre()
        })

        // les bâtiments et le décor posent leurs collisions juste après nous : on attend quelques images
        this.game.ticker.wait(20, () =>
        {
            this.pret = true
            this.poser()
        })

        this.game.ticker.events.on('tick', () => this.update(), 10)
    }

    // ----------------------------------------------------------------- création

    groupe(type, variante)
    {
        const def = TYPES[type]
        const cle = def.variantes ? `${type}#${variante}` : type
        let groupe = this.groupes.get(cle)
        if(groupe)
            return groupe

        const geometrie = mergeGeometries(def.geometrie(def.variantes?.[variante]))
        geometrie.computeBoundingSphere()
        const materiau = this.materiau ??= new MeshDefaultMaterial({ colorNode: attribute('color', 'vec3') })
        const base = new THREE.Mesh(geometrie, materiau)
        base.name = `degommable-${cle}`
        base.castShadow = true
        base.receiveShadow = true
        base.frustumCulled = false

        groupe = { cle, def, base, references: [], instancedGroup: null }
        this.groupes.set(cle, groupe)
        return groupe
    }

    /** ajoute une liste d'objets (format des fichiers JSON) ; source sert aux messages */
    ajouter(liste, source = 'code')
    {
        if(!Array.isArray(liste))
        {
            console.warn(`Dégommables > ${source} : il faut un tableau d'objets`)
            return
        }
        const touches = new Set()
        liste.forEach((item, index) =>
        {
            const def = TYPES[item?.type]
            if(!def || !Number.isFinite(item.x) || !Number.isFinite(item.z))
            {
                console.warn(`Dégommables > ${source} [${index}] ignoré : type inconnu ou x, z manquants`, item)
                return
            }
            const echelle = Math.min(ECHELLE_MAX, Math.max(ECHELLE_MIN, item.echelle ?? 1))
            const pile = Math.max(1, Math.min(12, Math.round(item.pile ?? 1)))
            const variante = def.variantes ? (Math.abs(Math.round(item.x * 7 + item.z * 13)) + index) % def.variantes.length : 0
            const groupe = this.groupe(item.type, variante)
            for(let etage = 0; etage < pile; etage++)
            {
                const reference = new THREE.Object3D()
                reference.scale.setScalar(0)
                reference.needsUpdate = true
                groupe.references.push(reference)
                touches.add(groupe)
                this.enAttente.push({
                    item, groupe, reference, echelle,
                    chaine: typeof item.chaine === 'string' ? `${source}:${item.chaine}` : null,
                    // une pile tourne un peu d'un étage à l'autre, comme posée à la main
                    lacet: Math.PI / 2 - THREE.MathUtils.degToRad(item.rot ?? 0) + (pile > 1 ? (etage % 2) * 0.35 : 0),
                    dessus: (item.y ?? 0) + etage * (def.hauteur * echelle + 0.01),
                })
            }
        })

        // un InstancedMesh par groupe, refait si le groupe a grandi
        for(const groupe of touches)
        {
            if(groupe.instancedGroup)
            {
                for(const mesh of groupe.instancedGroup.meshes)
                    mesh.instance.removeFromParent()
                groupe.instancedGroup.inactif = true
            }
            groupe.instancedGroup = new InstancedGroup(groupe.references, groupe.base, false)
        }
        this.poser()
    }

    /** sol sous (x, z) : hauteur du premier corps fixe, ou null s'il n'est pas (encore) chargé */
    sol(x, z)
    {
        const RAPIER = this.game.RAPIER
        // un rayon qui tombe pile sur une arête du champ de hauteur le traverse parfois : on décale un peu
        for(const [ ex, ez ] of [ [ 0, 0 ], [ 0.013, 0.017 ], [ -0.021, 0.009 ] ])
        {
            const rayon = new RAPIER.Ray({ x: x + ex, y: 40, z: z + ez }, { x: 0, y: -1, z: 0 })
            const touche = this.game.physics.world.castRay(rayon, 80, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, undefined, undefined, undefined, (c) => !c.parent() || c.parent().isFixed())
            if(touche)
                return 40 - touche.timeOfImpact
        }
        return null
    }

    /** crée les corps des objets dont le sol est là */
    poser()
    {
        if(!this.pret)
            return
        const restants = []
        for(const attente of this.enAttente)
        {
            const { item, groupe, reference, echelle, lacet, dessus, chaine } = attente
            const sol = this.sol(item.x, item.z)
            if(sol === null)
            {
                restants.push(attente)
                continue
            }
            const def = groupe.def
            const position = new THREE.Vector3(item.x, sol + dessus + def.hauteur * echelle / 2 + 0.005, item.z)
            const rotation = new THREE.Quaternion().setFromAxisAngle(HAUT, lacet)
            reference.position.copy(position)
            reference.quaternion.copy(rotation)
            reference.scale.setScalar(echelle)
            reference.needsUpdate = true

            const colliders = def.colliders.map((c) =>
            {
                const p = c.position ?? { x: 0, y: 0, z: 0 }
                const parametres = c.parameters.map((v) => v * echelle)
                return {
                    ...c,
                    parameters: parametres,
                    position: { x: p.x * echelle, y: p.y * echelle, z: p.z * echelle },
                    mass: (c.mass ?? def.masse / def.colliders.length) * echelle * echelle * echelle,
                    category: 'object',
                }
            })

            const objet = this.game.objects.add(
                { model: reference, updateMaterials: false, castShadow: false, receiveShadow: false, parent: null },
                {
                    type: 'dynamic',
                    position,
                    rotation,
                    friction: 0.6,
                    restitution: 0.2,
                    sleeping: true,
                    colliders,
                    waterGravityMultiplier: -1,
                    contactThreshold: 6,
                    onCollision: (force) => this.toc(force, groupe.def),
                }
            )
            const o = { objet, groupe, reference, echelle, dernierMouvement: -Infinity, calmeJusqua: 0, deplace: false, apparition: 1 }
            if(chaine)
            {
                // face large du domino : (cos lacet, 0, -sin lacet) ; les maillons gardent l'ordre du fichier
                o.chaine = chaine
                o.face = new THREE.Vector3(Math.cos(lacet), 0, - Math.sin(lacet))
                o.hauteur = def.hauteur * echelle
                const maillons = this.chaines.get(chaine) ?? []
                maillons.push(o)
                this.chaines.set(chaine, maillons)
            }
            this.objets.push(o)
        }
        this.enAttente = restants
        for(const groupe of this.groupes.values())
            groupe.instancedGroup.needsUpdate = true
    }

    // ----------------------------------------------------------------- actions

    /** onde de choc (klaxon) : tout ce qui est à moins de `rayon` m saute, d'autant plus fort que c'est proche */
    onde(centre, rayon = 8, force = 1)
    {
        let touches = this.chaineOnde(centre, rayon)
        for(const o of this.objets)
        {
            const corps = o.objet.physical.body
            if(!corps.isEnabled() || o.objet.reseting || o.chaine)
                continue
            const p = corps.translation()
            const dx = p.x - centre.x
            const dz = p.z - centre.z
            const d = Math.hypot(dx, dz)
            if(d > rayon)
                continue
            const k = force * (1 - d / rayon * 0.6)
            const masse = corps.mass()
            const nx = d > 0.01 ? dx / d : 0
            const nz = d > 0.01 ? dz / d : 0
            corps.wakeUp()
            corps.applyImpulse({ x: nx * 2.2 * k * masse, y: (4.2 + Math.random() * 1.2) * k * masse, z: nz * 2.2 * k * masse }, true)
            corps.applyTorqueImpulse({ x: (Math.random() - 0.5) * 0.06 * k * masse, y: (Math.random() - 0.5) * 0.04 * k * masse, z: (Math.random() - 0.5) * 0.06 * k * masse }, true)
            touches++
        }
        return touches
    }

    /**
     * chaînes de dominos : l'onde ne les fait pas sauter. Le maillon debout le plus proche du klaxon reçoit une
     * poussée en haut, vers l'extérieur de l'onde, le long de la file ; s'il est au milieu de la file, son
     * voisin de l'autre côté part dans l'autre sens. Les autres tombent l'un sur l'autre (physique Rapier).
     */
    chaineOnde(centre, rayon)
    {
        let touches = 0
        for(const maillons of this.chaines.values())
        {
            let proche = -1
            let distance = rayon
            maillons.forEach((o, i) =>
            {
                const corps = o.objet.physical.body
                if(!corps.isEnabled() || o.objet.reseting || o.deplace)
                    return
                const p = corps.translation()
                const d = Math.hypot(p.x - centre.x, p.z - centre.z)
                if(d < distance)
                {
                    distance = d
                    proche = i
                }
            })
            if(proche < 0)
                continue

            const o = maillons[proche]
            const p = o.objet.physical.body.translation()
            // côté du klaxon le long de la file : on pousse vers l'autre côté
            const long = (p.x - centre.x) * o.face.x + (p.z - centre.z) * o.face.z
            const sens = long >= 0 ? 1 : - 1
            const force = 1 - distance / rayon * 0.5
            this.pousser(o, sens, force)
            touches++
            // klaxon à hauteur du milieu de la file : l'onde part dans les deux sens
            const voisin = maillons[proche - sens]
            if(Math.abs(long) < 1.2 && voisin && !voisin.deplace)
            {
                this.game.ticker.wait(3, () => this.pousser(voisin, - sens, force))
                touches++
            }
        }
        return touches
    }

    /** fait basculer un domino : une poussée près du haut, dans le sens de sa face (sens = ±1) */
    pousser(o, sens, force = 1)
    {
        const corps = o.objet.physical.body
        const masse = corps.mass()
        const p = corps.translation()
        const k = (1.1 + 0.4 * force) * masse * sens
        corps.wakeUp()
        corps.applyImpulseAtPoint(
            { x: o.face.x * k, y: 0, z: o.face.z * k },
            { x: p.x, y: p.y + o.hauteur * 0.4, z: p.z },
            true
        )
    }

    /** remet chaque objet déplacé à sa place */
    toutRemettre()
    {
        for(const o of this.objets)
            if(o.deplace)
                this.remettre(o)
    }

    remettre(o)
    {
        this.game.objects.resetObject(o.objet)
        o.deplace = false
        o.dernierMouvement = -Infinity
        o.apparition = 0
        o.calmeJusqua = this.game.ticker.elapsed + 2
        o.reference.scale.setScalar(0)
        o.reference.needsUpdate = true
    }

    /** petit bruit de choc ; le volume suit la force de l'impact */
    toc(force, def)
    {
        const maintenant = performance.now()
        if(maintenant < this.sonDepuis)
            return
        this.sonDepuis = maintenant + 70
        this.game.sons?.jouer('toc', Math.min(1, force / 40), def.masse > 0.08 ? 'lourd' : 'leger')
    }

    // ----------------------------------------------------------------- chaque image

    update()
    {
        const maintenant = this.game.ticker.elapsed
        const dt = this.game.ticker.delta
        const joueur = this.game.player?.position

        // objets dont le sol n'était pas chargé : on réessaie de temps en temps
        if(this.pret && this.enAttente.length && maintenant > (this.prochainEssai ?? 0))
        {
            this.prochainEssai = maintenant + 1
            this.poser()
        }

        for(const o of this.objets)
        {
            const corps = o.objet.physical.body
            const reference = o.reference

            if(o.objet.reseting)
            {
                reference.needsUpdate = true
                continue
            }

            // petite apparition après une remise en place
            if(o.apparition < 1)
            {
                o.apparition = Math.min(1, o.apparition + dt * 4)
                const t = o.apparition
                reference.scale.setScalar(o.echelle * (t < 1 ? 1 - Math.pow(1 - t, 3) * (1 - t * 0.3) : 1))
                reference.position.copy(corps.translation())
                reference.quaternion.copy(corps.rotation())
                reference.needsUpdate = true
                continue
            }

            if(!corps.isSleeping() && corps.isEnabled())
            {
                reference.needsUpdate = true
                const v = corps.linvel()
                // juste après une remise en place, la pile se tasse : ce n'est pas un déplacement
                if(maintenant < o.calmeJusqua)
                    continue
                if(v.x * v.x + v.y * v.y + v.z * v.z > 0.02)
                {
                    o.dernierMouvement = maintenant
                    if(!o.deplace)
                    {
                        const depart = o.objet.physical.initialState.position
                        TMP.copy(corps.translation())
                        Q.copy(corps.rotation())
                        if(TMP.distanceTo(depart) > 0.12 || Math.abs(Q.dot(o.objet.physical.initialState.rotation)) < 0.995)
                            o.deplace = true
                    }
                }
            }

            // retour à sa place 15 s après le dernier mouvement, sauf si le joueur est dessus
            if(o.deplace && maintenant - o.dernierMouvement > RETOUR_APRES)
            {
                const depart = o.objet.physical.initialState.position
                if(!joueur || Math.hypot(joueur.x - depart.x, joueur.z - depart.z) > 3)
                {
                    // les voisins déplacés et au calme reviennent en même temps (piles, pyramides)
                    for(const voisin of this.objets)
                    {
                        const d = voisin.objet.physical.initialState.position
                        if(voisin !== o && voisin.deplace && maintenant - voisin.dernierMouvement > 2 && Math.hypot(d.x - depart.x, d.z - depart.z) < 6)
                            this.remettre(voisin)
                    }
                    this.remettre(o)
                }
            }
        }

        for(const groupe of this.groupes.values())
            groupe.instancedGroup.update()
    }
}
