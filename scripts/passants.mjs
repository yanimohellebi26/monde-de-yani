/**
 * Où marchent les passants de la place : Recast Navigation (https://github.com/recastnavigation/recastnavigation,
 * Zlib) calcule la surface libre à partir des collisions du jeu, puis les chemins entre les endroits où l'on
 * s'arrête. Le jeu ne lit que le résultat, sources/yani/passants.json : aucune bibliothèque de plus à charger.
 *
 *   RECAST=<dossier où « npm install recast-navigation » a été fait> node scripts/passants.mjs
 *
 * À repasser quand le décor de la place change. scripts/passants-collisions.json : les collisions fixes autour de la
 * place, relevées dans le jeu ({ n, t: centre, q: rotation, h: demi-côtés | r, hh: rayon et demi-hauteur }).
 */
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

const base = path.join(process.env.RECAST ?? '.', 'node_modules/recast-navigation')
const { init, NavMeshQuery } = await import(pathToFileURL(path.join(base, 'index.mjs')).href)
const { generateSoloNavMesh } = await import(pathToFileURL(path.join(base, 'generators.mjs')).href)
await init()

const layout = JSON.parse(fs.readFileSync('blender/layout.json'))
const P = layout.place
const collisions = JSON.parse(fs.readFileSync('scripts/passants-collisions.json'))
const X0 = P.x - P.demiX + 0.3, X1 = P.x + P.demiX - 0.3, Z0 = P.z - P.demiZ + 0.6, Z1 = P.z + P.demiZ - 0.2

const pos = [], idx = []
const tourner = ([ x, y, z, w ], [ a, b, c ]) =>
{
    const tx = 2 * (y * c - z * b), ty = 2 * (z * a - x * c), tz = 2 * (x * b - y * a)
    return [ a + w * tx + y * tz - z * ty, b + w * ty + z * tx - x * tz, c + w * tz + x * ty - y * tx ]
}
const boite = (t, q, h) =>
{
    const b = pos.length / 3
    for(let i = 0; i < 8; i++)
    {
        const v = tourner(q, [ i & 1 ? h[0] : - h[0], i & 2 ? h[1] : - h[1], i & 4 ? h[2] : - h[2] ])
        pos.push(v[0] + t[0], v[1] + t[1], v[2] + t[2])
    }
    for(const f of [ [ 0, 2, 3, 1 ], [ 4, 5, 7, 6 ], [ 0, 1, 5, 4 ], [ 2, 6, 7, 3 ], [ 0, 4, 6, 2 ], [ 1, 3, 7, 5 ] ])
        idx.push(b + f[0], b + f[1], b + f[2], b + f[0], b + f[2], b + f[3])
}
pos.push(X0, 0, Z0, X1, 0, Z0, X1, 0, Z1, X0, 0, Z1)
idx.push(0, 2, 1, 0, 3, 2)
for(const c of collisions)
{
    const h = c.h ?? [ c.r, c.hh, c.r ]
    if(c.t[1] + h[1] > 0.12 && c.t[1] - h[1] < 1.6)
        boite(c.t, c.q, h)
}
// le parking : on ne marche pas entre les voitures
const places = layout.paddock.places, xs = places.map((p) => p.x)
boite([ (Math.min(...xs) + Math.max(...xs)) / 2, 0.6, places[0].z ], [ 0, 0, 0, 1 ], [ (Math.max(...xs) - Math.min(...xs)) / 2 + layout.paddock.largeur / 2 + 0.1, 0.6, layout.paddock.longueur / 2 + 0.2 ])

const { success, navMesh, error } = generateSoloNavMesh(pos, idx, { cs: 0.1, ch: 0.05, walkableRadius: 4, walkableHeight: 30, walkableClimb: 2, walkableSlopeAngle: 30, maxEdgeLen: 60, maxSimplificationError: 1, minRegionArea: 40 })
if(!success)
    throw new Error(error)
const requete = new NavMeshQuery(navMesh)

// où l'on s'arrête : [ x, z, ce que l'on regarde (x, z) ]
const cv = layout.affiches.cv
const LIEUX = [
    [ 15.6, 7.0, cv.x, cv.z ], [ 15.0, 3.6, cv.x, cv.z ],          // le livre du CV
    [ -2.4, 10.4, -5.1, 11 ], [ -3.4, 13.7, -5.1, 11 ],            // la statue
    [ -6.2, 7.4, -9.4, 8.2 ], [ -6.3, 9.0, -9.4, 8.2 ],            // le kiosque de fleurs
    [ -8.7, 13.5, -7.4, 11.5 ],                                    // la charrette
    [ -9.6, 4.3, -11, 1.7 ], [ -3.4, 3.4, -5.1, 2.1 ],             // la buvette, la terrasse
    [ -11.7, 14.2, -13.15, 15.35 ],                                // la colonne Morris
    [ -3.6, 15.5, -3.6, 18 ], [ 1.4, 15.3, 4, 20 ], [ 6.8, 15.2, 4, 20 ], [ 8.6, 15.2, 9.6, 18 ],   // vitrines, passage
    [ 4.6, 9.4, 4, 18 ], [ 0.6, 6.0, 4, 8.6 ],                     // la rosace
    [ 12.4, 4.3, 14.2, 4.6 ],                                      // les pigeons
    [ 2.2, 1.8, 2, -6 ], [ 10.8, 2.0, 11, -8 ],                    // le bord de la route
    [ -12.4, 7.2, -9.4, 8.2 ],                                     // la promenade ouest
]
const r2 = (v) => Math.round(v * 100) / 100
const points = [], ecartes = []
let reference = null
for(const [ x, z, vx, vz ] of LIEUX)
{
    const { nearestPoint: p, nearestRef } = requete.findNearestPoly({ x, y: 0, z }, { halfExtents: { x: 1, y: 0.5, z: 1 } })
    const relie = nearestRef && (!reference || requete.computePath(reference, p).path.at(-1) && Math.hypot(requete.computePath(reference, p).path.at(-1).x - p.x, requete.computePath(reference, p).path.at(-1).z - p.z) < 0.1)
    if(!relie) { ecartes.push([ x, z ]); continue }
    reference ??= p
    points.push({ x: r2(p.x), z: r2(p.z), cap: r2(Math.atan2(vx - p.x, vz - p.z)) })
}
const chemins = {}
let longueur = 0
for(let a = 0; a < points.length; a++)
    for(let b = a + 1; b < points.length; b++)
    {
        const { path: c } = requete.computePath({ x: points[a].x, y: 0, z: points[a].z }, { x: points[b].x, y: 0, z: points[b].z })
        chemins[`${a}-${b}`] = c.slice(1, -1).flatMap((p) => [ r2(p.x), r2(p.z) ])
        longueur += c.length
    }

// la surface libre, en cases de 25 cm : le jeu s'en sert pour les écarts (éviter une voiture, un joueur)
const pas = 0.25, nx = Math.ceil((X1 - X0) / pas), nz = Math.ceil((Z1 - Z0) / pas)
const bits = new Uint8Array(Math.ceil(nx * nz / 8))
let libres = 0
for(let j = 0; j < nz; j++)
    for(let i = 0; i < nx; i++)
        if(requete.findNearestPoly({ x: X0 + (i + 0.5) * pas, y: 0, z: Z0 + (j + 0.5) * pas }, { halfExtents: { x: 0.02, y: 0.5, z: 0.02 } }).nearestRef)
        {
            bits[(j * nx + i) >> 3] |= 1 << ((j * nx + i) & 7)
            libres++
        }
fs.writeFileSync('sources/yani/passants.json', JSON.stringify({ points, chemins, grille: { x0: r2(X0), z0: r2(Z0), pas, nx, nz, bits: Buffer.from(bits).toString('base64') } }) + '\n')
console.log(points.length, 'lieux,', Object.keys(chemins).length, 'chemins,', longueur, 'points,', Math.round(libres / nx / nz * 100) + ' % de la place est libre,', 'écartés :', JSON.stringify(ecartes))
