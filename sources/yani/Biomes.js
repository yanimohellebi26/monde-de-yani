import * as THREE from 'three/webgpu'
import { color, uniform } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { Foliage } from '../Game/World/Foliage.js'
import { Trees } from '../Game/World/Trees.js'
import { references } from './placements.js'
import { InteractivePoints } from '../Game/InteractivePoints.js'
import { Batiment } from './Batiments.js'
import { t } from './langue.js'
import { DriveIn } from './DriveIn.js'
import { RouteMusicale } from './RouteMusicale.js'
import layout from '../../blender/layout.json'
import genere from '../../blender/genere.json'

/**
 * Les cinq biomes, côté jeu. Le sol (couleurs, relief) est dans Terrain.js, Floor.js et Grass.js ; les essences
 * modelées (palmiers, cyprès, bambous) et les spots sont dans blender/biomes.py. Ici :
 *
 * - les essences faites avec le feuillage du moteur : sapins de la pinède (nord-est), chênes roux du campus
 *   d'automne (nord-ouest), buissons dorés, azalées roses du coin sakura, lavandes de la crique ;
 * - les spots modelés (static/yani/biomes-draco.glb, une zone par spot, chargées comme le décor) ;
 * - ce qui bouge dans les spots : la roue du moulin, la balançoire de l'arbre géant ;
 * - le feuillage de l'arbre géant (le même que celui des arbres du moteur, en plus gros).
 */

// case « ecorce » de la palette de l'île (blender/lib.py)
const UV_ECORCE = [ (10 + 0.5) / 128, 0.5 ]

/**
 * Un sapin au format des arbres du moteur (un tronc « treeBody », des boules de feuillage « treeLeaves ») :
 * quatre boules de plus en plus petites vers la cime, sur un tronc droit.
 */
function modeleSapin()
{
    const groupe = new THREE.Group()

    const tronc = new THREE.CylinderGeometry(0.07, 0.19, 5.4, 7, 1, true)
    tronc.translate(0, 2.7, 0)
    const uv = tronc.attributes.uv
    for(let i = 0; i < uv.count; i++)
        uv.setXY(i, ...UV_ECORCE)
    const matiere = new THREE.MeshBasicMaterial()
    matiere.name = 'yani'
    const corps = new THREE.Mesh(tronc, matiere)
    corps.name = 'treeBody'
    groupe.add(corps)

    for(const [ y, taille, x, z ] of [ [ 1.95, 1.22, 0.05, 0 ], [ 3.25, 0.95, -0.06, 0.05 ], [ 4.4, 0.68, 0.04, -0.04 ], [ 5.35, 0.42, 0, 0 ] ])
    {
        const boule = new THREE.Mesh()
        boule.name = 'treeLeaves'
        boule.position.set(x, y, z)
        boule.scale.setScalar(taille)
        boule.updateMatrix()
        groupe.add(boule)
    }
    return groupe
}

export class Biomes
{
    constructor()
    {
        this.game = Game.getInstance()

        this.setArbres()
        this.setBuissons()
        this.setSpots()
        this.setArbreGeant()
        this.setJumelles()
        this.routeMusicale = new RouteMusicale()
        this.driveIn = new DriveIn()
    }

    /** les zones de blender/biomes.py ; la roue du moulin et la balançoire bougent */
    setSpots()
    {
        this.zones = new Map()
        const modele = this.game.resources.yaniBiomes
        if(!modele)
            return
        for(const child of [ ...modele.scene.children ])
            this.zones.set(child.name, new Batiment(child, child.name, { decor: true }))

        const piece = (zone, nom) => this.zones.get(zone)?.objects.items
            .map((o) => o.visual?.object3D)
            .find((o) => o?.name === nom)
        const roue = piece('moulin', 'refRoue')
        const balancoire = piece('arbre', 'refBalancoire')
        const roueBase = roue?.quaternion.clone()
        const balancoireBase = balancoire?.quaternion.clone()
        const q = new THREE.Quaternion()
        const axeZ = new THREE.Vector3(0, 0, 1)
        const axeX = new THREE.Vector3(1, 0, 0)
        let temps = 0
        this.game.ticker.events.on('tick', () =>
        {
            temps += this.game.ticker.deltaScaled
            // la roue tourne autour de son axe (z local), poussée par le courant
            if(roue)
                roue.quaternion.copy(roueBase).multiply(q.setFromAxisAngle(axeZ, - temps * 0.7))
            // la balançoire se balance doucement toute seule, comme poussée par le vent
            if(balancoire)
                balancoire.quaternion.copy(balancoireBase).multiply(q.setFromAxisAngle(axeX, Math.sin(temps * 1.35) * 0.32))
        }, 9)
    }

    /**
     * Les jumelles du belvédère : à pied, E fait regarder au loin (la caméra passe derrière les jumelles et vise
     * l'îlot du circuit) pendant six secondes ; un geste de déplacement rend la vue plus tôt.
     */
    setJumelles()
    {
        const B = layout.spots?.belvedere
        const vue = this.game.view
        if(!B?.jumelles || !vue.cinematic)
            return
        const y0 = genere.buttes?.[B.butte] ?? 0
        const x = B.x + B.jumelles.dx, z = B.z + B.jumelles.dz
        const ilot = layout.archipel?.ilots?.find((i) => i.id === 'ne')
        const cible = new THREE.Vector3(ilot?.centre?.[0] ?? 59, 1.5, ilot?.centre?.[1] ?? - 62)
        const oeil = new THREE.Vector3(x, y0 + 1.75, z)
        // l'œil recule un peu derrière les jumelles, dans l'axe de la cible
        oeil.add(new THREE.Vector3(x - cible.x, 0, z - cible.z).setLength(1.2))
        const boutons = this.game.inputs.interactiveButtons
        let fin = null
        const rendre = () =>
        {
            if(!fin)
                return
            clearTimeout(fin)
            fin = null
            vue.cinematic.end()
        }
        const point = this.game.interactivePoints.create(
            new THREE.Vector3(x, y0 + 0.4, z + 0.9),
            t({ fr: 'Regarder au loin', en: 'Look out' }),
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () =>
            {
                boutons.clearItems()
                rendre()
                vue.cinematic.start(oeil, cible)
                fin = setTimeout(rendre, 6000)
            },
            () => { boutons.addItems(['interact']) },
            () => { boutons.removeItems(['interact']); rendre() },
            () => { boutons.removeItems(['interact']); rendre() }
        )
        point.rayon = 2.2
        point.disponible = () => !!this.game.pieton?.actif
        this.pointJumelles = point
    }

    /** le feuillage de l'arbre géant : des boules du feuillage du moteur autour du tronc (layout.spots.arbre) */
    setArbreGeant()
    {
        const A = layout.spots?.arbre
        if(!A)
            return
        const y0 = genere.buttes?.[A.butte] ?? 0
        const boules = A.feuillage.map(([ dx, hauteur, dz, taille ]) =>
        {
            const o = new THREE.Object3D()
            o.position.set(A.x + dx, y0 + hauteur, A.z + dz)
            o.scale.setScalar(taille)
            o.updateMatrix()
            o.updateMatrixWorld(true)
            return o
        })
        this.arbreGeant = new Foliage(boules, uniform(color('#3d7a3c')), uniform(color('#8cc25a')))
    }

    setArbres()
    {
        const resources = this.game.resources
        if(references('pine').length)
            this.sapins = new Trees('Sapin', modeleSapin(), references('pine'), '#2b6746', '#5aa565', 0.18)
        if(references('oakAutumn').length)
            this.chenesRoux = new Trees('Chêne roux', resources.oakTreesVisualModel.scene, references('oakAutumn'), '#c45a26', '#f2a43e', 0.2)
    }

    setBuissons()
    {
        this.buissons = {}
        for(const [ cle, sombre, clair ] of [
            [ 'bushesAutumn', '#b46f2a', '#edb850' ],
            [ 'bushesSakura', '#de7fae', '#ffc6de' ],
            [ 'lavender', '#7459c4', '#b69df2' ],
        ])
        {
            const liste = references(cle)
            if(liste.length)
                this.buissons[cle] = new Foliage(liste, uniform(color(sombre)), uniform(color(clair)))
        }
    }
}
