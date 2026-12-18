import * as THREE from 'three/webgpu'
import { color, float, Fn, luminance, mix, positionWorld, sin, time, uniform, uv, vec4 } from 'three/tsl'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'

/**
 * Matériaux propres à l'île, nommés dans les modèles Blender (blender/lib.py : LUMINEUX).
 *
 * - emissiveEnseigne* : une couleur lumineuse unie pour les lettres des enseignes, de l'arche et des
 *   panneaux. Elles ne dépendent pas de l'éclairage : lisibles de jour comme de nuit. L'intensité reste
 *   basse pour que le halo du rendu ne bave pas sur les lettres.
 * - emissiveEcran : écrans allumés des salles.
 * - eauPiscine : la surface de l'eau du bassin, translucide, avec des reflets qui glissent.
 */
const ENSEIGNES = [
    [ 'emissiveEnseigneBlanc', '#fff2d6', 1.45 ],
    [ 'emissiveEnseigneOr',    '#ffc861', 1.35 ],
    [ 'emissiveEnseigneRose',  '#ff6fd2', 1.3 ],
    [ 'emissiveEnseigneCyan',  '#7cecff', 1.4 ],
    [ 'emissiveEnseigneRouge', '#ff6a55', 1.25 ],
    [ 'emissiveEnseigneVert',  '#b4ff8a', 1.35 ],
    [ 'emissiveEcran',         '#cfe6ff', 1.15 ],
]

export function creerMateriauxYani(materials)
{
    const game = materials.game

    for(const [ nom, teinte, force ] of ENSEIGNES)
    {
        const couleur = uniform(color(teinte))
        const intensite = uniform(force)
        const material = new THREE.MeshBasicNodeMaterial()
        material.outputNode = Fn(() =>
        {
            const sortie = vec4(couleur.div(luminance(couleur)).mul(intensite), 1)
            sortie.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, sortie))
            return sortie
        })()
        material.fog = false
        materials.save(nom, material)
    }

    // eau du bassin : deux trains de vaguelettes claires qui se croisent, sur un bleu translucide
    const reflets = Fn(() =>
    {
        const p = positionWorld.xz
        const a = sin(p.x.mul(2.1).add(p.y.mul(0.7)).add(time.mul(0.9))).mul(sin(p.y.mul(2.6).sub(p.x.mul(0.5)).sub(time.mul(0.6))))
        const b = sin(p.x.mul(5.3).sub(time.mul(1.3))).mul(sin(p.y.mul(4.7).add(time.mul(1.1))))
        return a.mul(0.6).add(b.mul(0.4)).smoothstep(0.55, 0.8)
    })()
    const eau = new MeshDefaultMaterial({
        colorNode: mix(color('#46b9ea'), color('#e9fbff'), reflets),
        alphaNode: mix(float(0.62), float(0.9), reflets),
        transparent: true,
        hasWater: false,
        hasCoreShadows: false,
        hasLightBounce: false,
    })
    eau.depthWrite = false
    materials.save('eauPiscine', eau)

    // lanternes et lampes du dehors (lanternes, verre des lampadaires, lampes de l'arche, des ponts, du
    // ponton, des kiosques…) : le même dégradé orange que emissiveOrangeRadialGradient la nuit, un verre
    // ambré éteint le jour. game.halos.allumage suit l'intervalle « eclairage » du cycle (Halos.js).
    const allumage = game.halos?.allumage ?? uniform(1)
    const chaud = mix(color('#ff8641'), color('#ff3e00'), uv().sub(0.5).length().mul(2))
    const allume = chaud.div(luminance(chaud)).mul(1.7)
    const eteint = color('#c8ad83')
    const lanterne = new THREE.MeshBasicNodeMaterial({ transparent: true })
    lanterne.outputNode = Fn(() =>
    {
        const sortie = vec4(mix(eteint, allume, allumage), 1)
        sortie.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, sortie))
        return sortie
    })()
    lanterne.fog = false
    lanterne.userData.prevent = true
    materials.save('emissiveLanterne', lanterne)
}
