import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'

const SPHERE = new THREE.Sphere()
const AVANT = new THREE.Vector3()
const PROJECTION = new THREE.Matrix4()

/**
 * Végétation : ne dessiner que ce qui se voit.
 *
 * Un feuillage, des troncs ou des fleurs sont un seul maillage répété sur toute l'île. La carte graphique
 * calculait donc les 700 boules de feuilles à chaque image, deux fois (l'image et l'ombre), y compris celles que
 * le brouillard efface ou qui sont dans le dos de la caméra. Ici, les exemplaires visibles sont tassés au début
 * des tableaux et `mesh.count` s'arrête à eux : même image, même nombre d'appels, bien moins de sommets.
 *
 * Un exemplaire est gardé s'il est autour du joueur (son ombre peut entrer dans l'image) ou s'il est dans le champ
 * de la caméra, devant la fin du brouillard. La liste n'est refaite que si la caméra a bougé d'un demi-mètre ou
 * tourné de deux degrés, avec une marge plus large que cela.
 */
export class Proches
{
    static AUTOUR = 26          // m autour du joueur : toujours gardé (ombres venant de derrière la caméra)
    static MARGE = 5            // m autour du champ de la caméra
    static PAS = 0.5            // m
    static TOUR = Math.cos(2 * Math.PI / 180)

    static lots = []
    static frustum = new THREE.Frustum()
    static derniere = { position: new THREE.Vector3(Infinity, 0, 0), avant: new THREE.Vector3(), far: 0, fov: 0 }

    /**
     * mesh : le maillage répété ; matrices : son attribut de matrices (16 nombres par exemplaire) ;
     * autres : ses autres attributs par exemplaire (angle, couleur…)
     */
    static ajouter(mesh, matrices, autres = [])
    {
        const n = mesh.count
        if(!n)
            return

        mesh.geometry.computeBoundingSphere()
        const base = mesh.geometry.boundingSphere
        const spheres = new Float32Array(n * 4)
        const matrice = new THREE.Matrix4()
        for(let i = 0; i < n; i++)
        {
            matrice.fromArray(matrices.array, i * 16)
            SPHERE.copy(base).applyMatrix4(matrice)
            // les feuilles pivotent vers la caméra : le rayon compte depuis le centre de l'exemplaire
            const x = matrices.array[i * 16 + 12], y = matrices.array[i * 16 + 13], z = matrices.array[i * 16 + 14]
            const rayon = SPHERE.radius + Math.hypot(SPHERE.center.x - x, SPHERE.center.y - y, SPHERE.center.z - z)
            spheres.set([ x, y, z, rayon ], i * 4)
        }

        if(!Proches.lots.length)
            Game.getInstance().ticker.events.on('tick', Proches.actualiser, 11)

        Proches.lots.push({
            mesh, n, spheres,
            attributs: [ matrices, ...autres ].map((attribut) => ({ attribut, source: attribut.array.slice(), taille: attribut.itemSize })),
            gardes: Int32Array.from({ length: n }, (_, i) => i), nombre: n, essai: new Int32Array(n),
        })
        Proches.derniere.position.x = Infinity
    }

    static actualiser()
    {
        const game = Game.getInstance()
        const camera = game.view.camera
        const fin = game.fog.far.value
        const d = Proches.derniere

        camera.getWorldDirection(AVANT)
        if(d.position.distanceToSquared(camera.position) < Proches.PAS ** 2 && d.avant.dot(AVANT) > Proches.TOUR
            && Math.abs(d.far - fin) < 1 && Math.abs(d.fov - camera.fov) < 0.5)
            return
        d.position.copy(camera.position)
        d.avant.copy(AVANT)
        d.far = fin
        d.fov = camera.fov

        camera.updateMatrixWorld()
        PROJECTION.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)
        Proches.frustum.setFromProjectionMatrix(PROJECTION, camera.coordinateSystem)
        const plans = Proches.frustum.planes
        const joueur = game.player?.position ?? camera.position
        const cx = camera.position.x, cy = camera.position.y, cz = camera.position.z

        for(const lot of Proches.lots)
        {
            const s = lot.spheres
            let k = 0
            let change = false
            for(let i = 0; i < lot.n; i++)
            {
                const x = s[i * 4], y = s[i * 4 + 1], z = s[i * 4 + 2], r = s[i * 4 + 3] + Proches.MARGE
                let garde = (x - joueur.x) ** 2 + (z - joueur.z) ** 2 < Proches.AUTOUR ** 2
                if(!garde && (x - cx) * AVANT.x + (y - cy) * AVANT.y + (z - cz) * AVANT.z < fin + r)
                {
                    garde = true
                    // les quatre côtés du champ ; le fond, c'est le brouillard
                    for(let p = 0; p < 4 && garde; p++)
                    {
                        const plan = plans[p]
                        garde = plan.normal.x * x + plan.normal.y * y + plan.normal.z * z + plan.constant > - r
                    }
                }
                if(garde)
                {
                    if(lot.gardes[k] !== i)
                        change = true
                    lot.essai[k++] = i
                }
            }
            if(!change && k === lot.nombre)
                continue

            const gardes = lot.essai
            lot.essai = lot.gardes
            lot.gardes = gardes
            lot.nombre = k
            lot.mesh.count = k
            for(const { attribut, source, taille } of lot.attributs)
            {
                const cible = attribut.array
                for(let q = 0; q < k; q++)
                    for(let c = 0, de = gardes[q] * taille, vers = q * taille; c < taille; c++)
                        cible[vers + c] = source[de + c]
                attribut.needsUpdate = true
            }
        }
    }
}
