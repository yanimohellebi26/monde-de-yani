import * as THREE from 'three/webgpu'
import { float, Fn, max, positionLocal, positionWorld, step, uniform, vec2 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import { Allegement } from './Allegement.js'

/**
 * Le lointain : voir tout l'archipel depuis une colline, la galerie du phare ou les jumelles.
 *
 * Le sol du moteur (Floor.js) et l'eau ne sont dessinés qu'autour du joueur (la « zone utile », 40 à 50 m) :
 * au-delà, rien, et le brouillard se refermait pour le cacher. Quand la caméra basse est en hauteur
 * (View.loin > 0), ce maillage grossier (mailles de 4 m) prend le relais jusqu'à 340 m : même terre, même
 * herbe, même eau (couleur selon la profondeur) que le sol, sans ombres portées ni herbe. Il ne dessine
 * rien sous le sol proche (pas de double sol) et reste caché le reste du temps (coût nul au ras du sol).
 */
export class Lointain
{
    constructor()
    {
        this.game = Game.getInstance()
        const terrain = this.game.terrain
        const floor = this.game.world.floor

        this.taille = 680
        const mailles = 170
        const geometrie = new THREE.PlaneGeometry(this.taille, this.taille, mailles, mailles)
        geometrie.rotateX(- Math.PI * 0.5)
        geometrie.deleteAttribute('normal')
        geometrie.deleteAttribute('uv')

        // centre et demi-côté du sol proche (Floor) : on n'y dessine rien
        this.centreProche = uniform(vec2(0, 0))
        this.demiProche = uniform(float(0))

        const donnees = terrain.terrainNode(positionWorld.xz)
        const couleur = Fn(() =>
        {
            return terrain.colorNode(donnees, positionWorld.xz)
        })()
        const ecart = positionWorld.xz.sub(this.centreProche).abs()
        // 0 sous le sol proche (écarté par alphaTest), 1 ailleurs
        const dehors = step(this.demiProche, max(ecart.x, ecart.y))

        const materiau = new MeshDefaultMaterial({
            hasTransparence: false,
            colorNode: couleur,
            normalNode: terrain.normalNode(positionWorld.xz),
            shadowNode: donnees.g,
            alphaNode: dehors,
            hasDropShadows: false,
            hasWater: false,
            hasLightBounce: false,
            hasReveal: false,
        })
        // relief comme le sol proche ; sous l'eau, le fond descend (l'eau du moteur est plus claire au-dessus,
        // ici la couleur de profondeur du dégradé suffit à 100 m et plus)
        materiau.positionNode = Fn(() =>
        {
            const p = positionLocal.toVar()
            p.y.addAssign(donnees.b.mul(- 1.5))
            p.y.addAssign(terrain.elevationNode(positionWorld.xz))
            // un rien plus bas que le sol proche : la jointure ne scintille pas
            p.y.subAssign(0.04)
            return p
        })()

        this.mesh = new THREE.Mesh(geometrie, materiau)
        this.mesh.frustumCulled = false
        this.mesh.receiveShadow = false
        this.mesh.castShadow = false
        this.mesh.visible = false
        this.mesh.userData.preventPreRender = false
        this.game.scene.add(this.mesh)

        this.floor = floor
        // petits objets lointains non dessinés (vue lointaine) et allègement des téléphones : Allegement.js
        this.allegement = new Allegement()
        this.game.ticker.events.on('tick', () => this.update(), 11)
    }

    update()
    {
        const loin = this.game.view.loin ?? 0
        this.allegement.update(loin)
        const visible = loin > 0.01
        if(this.mesh.visible !== visible)
            this.mesh.visible = visible
        if(!visible)
            return
        // posé sur des multiples de la maille, pour que le relief ne glisse pas quand on se déplace
        const pas = this.taille / 170
        const v = this.game.view.optimalArea.position
        this.mesh.position.set(Math.round(v.x / pas) * pas, 0, Math.round(v.z / pas) * pas)
        const f = this.floor
        if(f?.mesh)
        {
            this.centreProche.value.set(f.mesh.position.x, f.mesh.position.z)
            // un demi-maillon de recouvrement sous le bord du sol proche
            this.demiProche.value = Math.max(0, f.halfSize - 2)
        }
    }
}
