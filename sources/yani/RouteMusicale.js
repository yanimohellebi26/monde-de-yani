import * as THREE from 'three/webgpu'
import { color, Fn, instancedBufferAttribute, mix, vec3 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import layout from '../../blender/layout.json'
import genere from '../../blender/genere.json'

/**
 * La route musicale devant le disquaire : douze dalles rouges en travers de la route (positions calculées par
 * scripts/terrain.py, genere.json → dalles). Une roue ou un pied qui arrive sur une dalle l'enfonce de quelques
 * centimètres, l'allume et joue sa note (Sons.js, recette « dalleMusicale »). Les notes sont dans
 * layout.routeMusicale.notes (demi-tons au-dessus du do central) : rouler droit dessus joue l'air, et plus on va
 * vite, plus il va vite.
 */

// une seule couleur pour toutes les dalles : le rouge de la palette (rougePop, case 209) ; la note allume la dalle
const COULEURS = [ '#d63a30' ]
const EPAISSEUR = 0.06
const ENFONCE = 0.045

export class RouteMusicale
{
    constructor()
    {
        this.game = Game.getInstance()
        const R = layout.routeMusicale
        const D = genere.dalles
        if(!R || !D?.pts?.length)
            return

        this.notes = R.notes
        this.longueur = R.longueur
        this.largeur = D.largeur - 0.7
        this.dalles = D.pts.map(([ x, z, tx, tz ], i) => ({
            x, z, tx, tz,
            note: R.notes[i % R.notes.length],
            appui: false,
            enfoncement: 0,
            lueur: 0,
        }))

        this.setMesh()
        this.points = []
        this.game.ticker.events.on('tick', () => this.update(), 9)
    }

    setMesh()
    {
        const n = this.dalles.length
        const geometrie = new THREE.BoxGeometry(this.largeur, EPAISSEUR, this.longueur)
        geometrie.translate(0, - EPAISSEUR / 2, 0)

        const teintes = new Float32Array(n * 3)
        this.lueurs = new THREE.InstancedBufferAttribute(new Float32Array(n), 1)
        const c = new THREE.Color()
        this.dalles.forEach((d, i) =>
        {
            c.set(COULEURS[i % COULEURS.length]).convertSRGBToLinear()
            teintes.set([ c.r, c.g, c.b ], i * 3)
        })
        const teinte = instancedBufferAttribute(new THREE.InstancedBufferAttribute(teintes, 3))
        const lueur = instancedBufferAttribute(this.lueurs)

        const materiau = new MeshDefaultMaterial({
            // une dalle allumée blanchit et brille (au-dessus du seuil du bloom la nuit)
            colorNode: Fn(() => mix(teinte, teinte.mul(1.45).add(vec3(0.18)), lueur))(), // sprint 4 : moins vif (avant ×2,2 + 0,35)
            hasWater: false,
        })
        this.game.materials?.save?.('dallesMusicales', materiau)

        this.mesh = new THREE.InstancedMesh(geometrie, materiau, n)
        this.mesh.receiveShadow = true
        this.mesh.castShadow = false
        this.mesh.frustumCulled = false
        this.game.scene.add(this.mesh)
        this.matrice = new THREE.Matrix4()
        this.quaternion = new THREE.Quaternion()
        this.position = new THREE.Vector3()
        this.echelle = new THREE.Vector3(1, 1, 1)
        this.haut = new THREE.Vector3(0, 1, 0)
        this.dalles.forEach((d, i) => this.placer(d, i))
    }

    placer(d, i)
    {
        // la dalle s'étend en travers de la route : son z local suit la route
        this.quaternion.setFromAxisAngle(this.haut, Math.atan2(d.tx, d.tz))
        // dessus à 10 cm : le goudron de la route (blender/decor.py, routes) est posé entre 3,5 et 5,5 cm au-dessus
        // du relief, et les dalles à 5 cm disparaissaient dessous
        this.position.set(d.x, 0.1 - d.enfoncement, d.z)
        this.matrice.compose(this.position, this.quaternion, this.echelle)
        this.mesh.setMatrixAt(i, this.matrice)
        this.lueurs.array[i] = d.lueur
    }

    /** points posés au sol : les roues avant de la voiture, ou les pieds du piéton */
    appuis()
    {
        const game = this.game
        this.points.length = 0
        if(game.pieton?.actif)
        {
            this.points.push(game.pieton.position)
            return this.points
        }
        const v = game.physicalVehicle
        if(!v)
            return this.points
        const p = v.position, f = v.forward, s = v.sideward
        if(p.y > 2)
            return this.points
        // les roues avant seulement : les arrière, 2,5 m derrière, rejoueraient la note d'une autre dalle à
        // contretemps et l'air deviendrait un mélange de deux voix
        for(const [ a, b ] of [ [ 1.25, 0.85 ], [ 1.25, - 0.85 ] ])
            this.points.push({ x: p.x + f.x * a + s.x * b, z: p.z + f.z * a + s.z * b })
        return this.points
    }

    update()
    {
        const dt = this.game.ticker.deltaScaled
        const pieds = this.appuis()
        // loin de la route : rien à tester
        const d0 = this.dalles[Math.floor(this.dalles.length / 2)]
        const proche = pieds.some((p) => Math.abs(p.x - d0.x) + Math.abs(p.z - d0.z) < 18)
        let change = false
        this.dalles.forEach((d, i) =>
        {
            let appui = false
            if(proche)
                for(const p of pieds)
                {
                    const dx = p.x - d.x, dz = p.z - d.z
                    const le = dx * d.tx + dz * d.tz            // le long de la route
                    const tr = - dx * d.tz + dz * d.tx          // en travers
                    if(Math.abs(le) < this.longueur / 2 + 0.05 && Math.abs(tr) < this.largeur / 2)
                    {
                        appui = true
                        break
                    }
                }
            if(appui && !d.appui)
            {
                d.lueur = 1
                this.game.sons?.jouer('dalleMusicale', d.note, this.game.pieton?.actif ? 0.7 : 1)
            }
            d.appui = appui
            const cible = appui ? ENFONCE : 0
            const enf = d.enfoncement + (cible - d.enfoncement) * Math.min(1, dt * 18)
            const lueur = appui ? Math.max(d.lueur, 0.6) : Math.max(0, d.lueur - dt * 1.6)
            if(Math.abs(enf - d.enfoncement) > 1e-4 || lueur !== d.lueur)
            {
                d.enfoncement = enf
                d.lueur = lueur
                this.placer(d, i)
                change = true
            }
        })
        if(change)
        {
            this.mesh.instanceMatrix.needsUpdate = true
            this.lueurs.needsUpdate = true
        }
    }
}
