import * as THREE from 'three/webgpu'
import { float, Fn, max, positionLocal, positionWorld, step, uniform, vec2 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'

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
        this.setEclaircie()
        this.game.ticker.events.on('tick', () => this.update(), 11)
    }

    /**
     * Les petits objets lointains ne sont plus dessinés quand on voit loin : un banc, un lampadaire, un panneau
     * à 80 m font quelques pixels, mais chacun coûte un appel de dessin (sur téléphone lent, c'est ce qui fait
     * chuter les images par seconde, pas le sol lointain ni le réveil des zones). Règle : rayon de l'objet
     * inférieur à `angle` × sa distance à la caméra, au-delà de `debut` mètres. On le sort de la couche de la
     * caméra (layers), sans toucher à `visible` que gèrent les zones (Area.js).
     */
    setEclaircie()
    {
        this.eclaircie = {
            liste: [],          // { objet, rayon, centre } des maillages candidats
            caches: new Set(),
            listeA: - Infinity,
            testA: - Infinity,
            centre: new THREE.Vector3(),
            reglages: [
                { debut: 70, angle: 0.012 },   // qualité haute
                { debut: 45, angle: 0.05 },    // qualité basse (téléphones) : mesuré, voir Fog.js
            ],
        }
    }

    eclaircir(loin)
    {
        const E = this.eclaircie
        const maintenant = this.game.ticker.elapsed
        if(loin <= 0.01)
        {
            if(E.caches.size)
            {
                for(const o of E.caches)
                    o.layers.enable(0)
                E.caches.clear()
            }
            E.listeA = - Infinity
            return
        }
        // la liste des candidats : refaite toutes les 4 s (îlots chargés à la demande, voitures garées)
        if(maintenant - E.listeA > 4)
        {
            E.listeA = maintenant
            E.liste.length = 0
            this.game.scene.traverse((o) =>
            {
                if(!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh || o === this.mesh || o.frustumCulled === false)
                    return
                if(!o.geometry?.boundingSphere)
                    o.geometry?.computeBoundingSphere?.()
                const bs = o.geometry?.boundingSphere
                if(!bs || !isFinite(bs.radius))
                    return
                E.liste.push(o)
            })
        }
        if(maintenant - E.testA < 0.25)
            return
        E.testA = maintenant
        const R = E.reglages[this.game.quality.level === 0 ? 0 : 1]
        const camera = this.game.view.camera.position
        const c = E.centre
        for(const o of E.liste)
        {
            // géométrie remplacée ou libérée depuis la liste : on la laisse dessinée
            const bs = o.geometry?.boundingSphere
            if(!bs)
            {
                if(E.caches.has(o))
                {
                    o.layers.enable(0)
                    E.caches.delete(o)
                }
                continue
            }
            c.copy(bs.center).applyMatrix4(o.matrixWorld)
            const distance = c.distanceTo(camera)
            const rayon = bs.radius * o.matrixWorld.getMaxScaleOnAxis()
            const cacher = distance > R.debut && rayon < distance * R.angle
            if(cacher && !E.caches.has(o) && o.layers.isEnabled(0))
            {
                o.layers.disable(0)
                E.caches.add(o)
            }
            else if(!cacher && E.caches.has(o))
            {
                o.layers.enable(0)
                E.caches.delete(o)
            }
        }
    }

    update()
    {
        const loin = this.game.view.loin ?? 0
        this.eclaircir(loin)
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
