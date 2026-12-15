import * as THREE from 'three/webgpu'
import placements from './placements.json'

/**
 * Positions du décor sur l'île de Yani (générées par scripts/placements.py).
 * Chaque entrée : [x, y, z, rotationY, échelle].
 */
export function references(key)
{
    return (placements[key] ?? []).map(([ x, y, z, ry, s ]) =>
    {
        const object = new THREE.Object3D()
        object.position.set(x, y, z)
        object.rotation.y = ry
        object.scale.setScalar(s)
        object.needsUpdate = true
        object.updateMatrix()
        object.updateMatrixWorld(true)
        return object
    })
}

/** même chose que InstancedGroup.getBaseAndReferencesFromInstances, mais avec nos positions */
export function baseAndReferences(instances, key)
{
    const base = instances[0].clone()
    base.position.set(0, 0, 0)
    base.rotation.set(0, 0, 0)
    return [ base, references(key) ]
}

export function respawns()
{
    return placements.respawns.map(([ name, x, y, z, ry ]) => ({ name, x, y, z, ry }))
}

export { placements }
