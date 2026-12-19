import layout from '../../blender/layout.json'

/**
 * Dans quel biome est un point ? Même règle que scripts/ile.py (biomes), sans l'ondulation des frontières :
 * un îlot prend le biome qui le cite ; sinon l'ellipse du centre ; sinon la graine la plus proche.
 *
 *   biomeEn(x, z)  →  'centre' | 'pinede' | 'sakura' | 'automne' | 'crique'
 *
 * Sert aux effets qui changent selon le lieu (particules derrière la voiture, sons d'ambiance).
 */
const liste = layout.biomes?.liste ?? []
const ilots = layout.archipel?.ilots ?? []

function dansPolygone(x, z, points)
{
    let dedans = false
    for(let i = 0, j = points.length - 1; i < points.length; j = i++)
    {
        const [ ax, az ] = points[i]
        const [ bx, bz ] = points[j]
        if((az > z) !== (bz > z) && x < ax + (bx - ax) * (z - az) / (bz - az))
            dedans = !dedans
    }
    return dedans
}

export function biomeEn(x, z)
{
    for(const ilot of ilots)
        if(dansPolygone(x, z, ilot.contour))
        {
            const biome = liste.find((b) => b.ilots?.includes(ilot.id))
            if(biome)
                return biome.id
        }

    let proche = null
    let distance = Infinity
    for(const biome of liste)
    {
        const dx = x - biome.graine[0]
        const dz = z - biome.graine[1]
        if(biome.rayon)
        {
            if(Math.hypot(dx / biome.rayon[0], dz / biome.rayon[1]) < 1.05)
                return biome.id
            continue
        }
        const d = Math.hypot(dx, dz)
        if(d < distance)
        {
            distance = d
            proche = biome.id
        }
    }
    return proche
}

export const biomes = liste
