import * as THREE from 'three/webgpu'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

const INVERSE = new THREE.Matrix4()
const LOCAL = new THREE.Matrix4()

/**
 * Fusionne les maillages d'un objet rigide qui partagent un matériau : un seul appel de dessin par matériau au
 * lieu d'un par pièce (sprint 7, fluidité). L'image ne change pas : mêmes sommets, mêmes matériaux, posés dans
 * le repère de `racine` ; l'objet se déplace toujours d'un bloc avec `racine`.
 *
 * Restent à part, tels quels : les maillages que `garder(maillage)` désigne (et tout ce qui est sous eux), ceux qui
 * sont cachés, transparents, instanciés, à plusieurs matériaux ou en miroir, et ceux qui sont seuls de leur lot.
 * Rend le nombre de maillages retirés.
 */
export function fusionnerParMateriau(racine, garder = () => false)
{
    racine.updateMatrixWorld(true)
    INVERSE.copy(racine.matrixWorld).invert()

    const lots = new Map()
    const visiter = (objet, cache) =>
    {
        if(objet !== racine && (garder(objet) || !objet.visible))
            return
        if(objet.isMesh && !cache)
        {
            const g = objet.geometry
            const m = objet.material
            const simple = !objet.isInstancedMesh && !objet.isSkinnedMesh && !Array.isArray(m) && m && !m.transparent
                && g && !g.morphAttributes?.position && g.groups.length <= 1 && objet.matrixWorld.determinant() > 0
            if(simple)
            {
                const signature = Object.keys(g.attributes).sort().map((n) => n + g.attributes[n].itemSize).join(',')
                const cle = `${m.uuid}|${signature}|${g.index ? 'i' : 'n'}|${objet.castShadow}|${objet.receiveShadow}|${objet.renderOrder}`
                if(!lots.has(cle))
                    lots.set(cle, [])
                lots.get(cle).push(objet)
            }
        }
        for(const enfant of objet.children)
            visiter(enfant, cache)
    }
    visiter(racine, false)

    let retires = 0
    for(const maillages of lots.values())
    {
        if(maillages.length < 2)
            continue
        const geometries = maillages.map((o) =>
        {
            LOCAL.multiplyMatrices(INVERSE, o.matrixWorld)
            const g = o.geometry.clone()
            g.applyMatrix4(LOCAL)
            return g
        })
        const fusion = mergeGeometries(geometries, false)
        for(const g of geometries)
            g.dispose()
        if(!fusion)
            continue
        const modele = maillages[0]
        const mesh = new THREE.Mesh(fusion, modele.material)
        mesh.name = `${modele.name || 'piece'}Fusion`
        mesh.castShadow = modele.castShadow
        mesh.receiveShadow = modele.receiveShadow
        mesh.renderOrder = modele.renderOrder
        racine.add(mesh)
        for(const o of maillages)
        {
            // ce qui pend sous une pièce fusionnée (une autre pièce, le dôme du LiDAR) reste à sa place
            for(const enfant of [ ...o.children ])
                o.parent.attach(enfant)
            o.removeFromParent()
        }
        retires += maillages.length - 1
    }
    return retires
}
