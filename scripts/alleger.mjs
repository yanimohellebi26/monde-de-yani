/**
 * Allège les modèles 3D avec meshoptimizer (https://github.com/zeux/meshoptimizer, MIT) : les triangles qui ne
 * changent rien à la forme sont retirés, à `erreur` mètres près. Les coutures de couleur et les arêtes vives sont
 * gardées (le simplificateur les traite comme des bords, et la normale compte dans l'erreur).
 *
 *   node scripts/alleger.mjs [--essai] [fichier.glb ...]
 *
 * À passer après l'export de Blender et la compression Draco. Repasser sur un modèle déjà allégé ne change
 * presque rien. Le simplificateur est celui livré avec three (three/examples/jsm/libs).
 */
import { NodeIO } from '@gltf-transform/core'
import { ALL_EXTENSIONS, KHRDracoMeshCompression } from '@gltf-transform/extensions'
import { prune, unpartition } from '@gltf-transform/functions'
import draco3d from 'draco3dgltf'
import { MeshoptSimplifier } from 'three/examples/jsm/libs/meshopt_simplifier.module.js'
import fs from 'node:fs'

// erreur permise, en mètres : les bâtiments se voient de près, les rochers et les plantes moins
const ERREURS = {
    'batiments-draco': 0.003, 'decor-draco': 0.003, 'bellecour-draco': 0.003,
    'biomes-draco': 0.006, 'ilot-no-draco': 0.006,
}
const essai = process.argv.includes('--essai'), detail = process.argv.includes('--detail')
const choisis = process.argv.slice(2).filter((a) => !a.startsWith('--'))
const noms = choisis.length ? choisis : Object.keys(ERREURS)

await MeshoptSimplifier.ready
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'draco3d.decoder': await draco3d.createDecoderModule(), 'draco3d.encoder': await draco3d.createEncoderModule() })

for(const nom of noms)
{
    const fichier = `static/yani/${nom}.glb`
    const doc = await io.read(fichier)
    const avant = fs.statSync(fichier).size
    let t0 = 0, t1 = 0
    const lignes = []
    // l'échelle du nœud : l'erreur est en mètres dans le jeu
    const echelles = new Map()
    for(const n of doc.getRoot().listNodes())
        if(n.getMesh())
            echelles.set(n.getMesh(), Math.max(echelles.get(n.getMesh()) ?? 0, ...n.getWorldScale().map(Math.abs)))

    for(const maille of doc.getRoot().listMeshes())
        for(const prim of maille.listPrimitives())
        {
            const indices = prim.getIndices(), P = prim.getAttribute('POSITION'), N = prim.getAttribute('NORMAL')
            if(!indices || prim.listTargets().length || prim.getAttribute('JOINTS_0'))
                continue
            const n = P.getCount(), pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), v = []
            for(let i = 0; i < n; i++)
            {
                P.getElement(i, v); pos.set(v.slice(0, 3), i * 3)
                if(N) { N.getElement(i, v); nor.set(v.slice(0, 3), i * 3) }
            }
            const source = new Uint32Array(indices.getArray())
            const erreur = ERREURS[nom] / (echelles.get(maille) || 1)
            const [ resultat ] = MeshoptSimplifier.simplifyWithAttributes(source, pos, 3, nor, 3, [ 0.02, 0.02, 0.02 ], null, 0, erreur, [ 'ErrorAbsolute' ])
            t0 += source.length / 3; t1 += resultat.length / 3
            lignes.push([ source.length / 3 - resultat.length / 3, `${maille.getName()} ${source.length / 3} → ${resultat.length / 3}` ])
            if(resultat.length && resultat.length < source.length)
            {
                // sommets restants seulement
                const vers = new Int32Array(n).fill(-1), gardes = []
                const neufs = resultat.map((i) => vers[i] < 0 ? (vers[i] = gardes.push(i) - 1) : vers[i])
                for(const s of prim.listSemantics())
                {
                    const a = prim.getAttribute(s), taille = a.getElementSize(), src = a.getArray(), dst = new src.constructor(gardes.length * taille)
                    gardes.forEach((i, k) => { for(let c = 0; c < taille; c++) dst[k * taille + c] = src[i * taille + c] })
                    prim.setAttribute(s, a.clone().setArray(dst))
                }
                prim.setIndices(indices.clone().setArray(gardes.length > 65535 ? new Uint32Array(neufs) : new Uint16Array(neufs)))
            }
        }
    if(!essai)
    {
        await doc.transform(prune({ keepLeaves: true, keepAttributes: true, keepExtras: true }), unpartition())
        doc.createExtension(KHRDracoMeshCompression).setRequired(true).setEncoderOptions({ method: KHRDracoMeshCompression.EncoderMethod.EDGEBREAKER, quantizationBits: { POSITION: 14, NORMAL: 10, TEX_COORD: 12, GENERIC: 12, COLOR: 8 } })
        await io.write(fichier, doc)
    }
    console.log(`${nom} : ${t0} → ${t1} triangles (−${Math.round((1 - t1 / t0) * 100)} %), ${Math.round(avant / 1024)} → ${Math.round(fs.statSync(fichier).size / 1024)} Ko`)
    if(detail) console.log(lignes.sort((a, b) => b[0] - a[0]).slice(0, 9).map((l) => '   ' + l[1]).join('\n'))
}
