import * as THREE from 'three/webgpu'
import { color, float, Fn, luminance, mix, positionWorld, sin, texture, time, uniform, vec3, vec4 } from 'three/tsl'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'

/**
 * Matériaux propres à l'île, nommés dans les modèles Blender (blender/lib.py : LUMINEUX, blender/enseignes.py).
 *
 * Sprint 4 (Yani : « les couleurs fluo un peu partout, surtout pour les écritures, ça rend vraiment mal ») :
 * - enseigneLettre : lettres peintes des enseignes modélisées. La couleur de la palette, éclairée comme le
 *   décor le jour ; la nuit, la lumière chaude d'une applique s'y ajoute, sans dépasser le seuil du bloom (1).
 * - enseigneRetro, enseigneRetroFroid : le contour derrière les lettres en relief. Éteint depuis le sprint 5,
 *   de jour comme de nuit (sa lueur empâtait les lettres la nuit) : le matériau n'est plus dessiné.
 * - emissiveEnseigne* : les anciennes lettres lumineuses. Il n'en reste que sur de petits objets (voyants,
 *   hologrammes, étoiles au sol) : couleurs désaturées et intensité sous le seuil du bloom, au lieu d'une
 *   couleur divisée par sa luminance (le rose sortait à 2,9 en rouge, d'où l'effet fluo).
 * - les dégradés lumineux du moteur (emissive*RadialGradient : ampoules, néons, feux) sont refaits de la même
 *   façon : plus de division par la luminance, des teintes chaudes et douces.
 * - emissiveEcran : écrans allumés des salles. eauPiscine : la surface de l'eau du bassin.
 */
const ENSEIGNES = [
    [ 'emissiveEnseigneBlanc', '#f6ead2', 0.95 ],
    [ 'emissiveEnseigneOr',    '#f0c987', 0.9 ],
    [ 'emissiveEnseigneRose',  '#e8a3b8', 0.85 ],
    [ 'emissiveEnseigneCyan',  '#a9d6dc', 0.85 ],
    [ 'emissiveEnseigneRouge', '#e09080', 0.85 ],
    [ 'emissiveEnseigneVert',  '#bcd9a0', 0.85 ],
    [ 'emissiveEcran',         '#cfe0f0', 0.95 ],
]

// dégradés du moteur : nom, couleur du centre, couleur du bord, intensité (sans normalisation)
const DEGRADES = [
    [ 'emissiveOrangeRadialGradient', '#ffe2b8', '#f0a868', 1.05 ],
    [ 'emissivePurpleRadialGradient', '#e6d6f2', '#a58cc8', 0.9 ],
    [ 'emissiveBlueRadialGradient',   '#e2f0f6', '#8fb6d6', 0.9 ],
    [ 'emissiveGreenRadialGradient',  '#eef2d0', '#a9c48a', 0.9 ],
    [ 'emissiveWhiteRadialGradient',  '#fff8ec', '#d8d0c2', 1.25 ],
    [ 'emissiveRedRadialGradient',    '#f4b4a4', '#c4483c', 1.0 ],
]

// lumière d'applique ajoutée la nuit aux lettres peintes ; contours rétroéclairés (éteints depuis le sprint 5)
const APPLIQUE = '#ffd9a8'
const RETRO = [ [ 'enseigneRetro' ], [ 'enseigneRetroFroid' ] ]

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
            const sortie = vec4(mix(couleur, vec3(luminance(couleur)), 0.15).mul(intensite), 1)
            sortie.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, sortie))
            return sortie
        })()
        material.fog = false
        materials.save(nom, material)
    }

    for(const [ nom, a, b, force ] of DEGRADES)
        materials.createEmissiveGradient(nom, a, b, force, false)

    // enseignes modélisées (blender/enseignes.py) : la palette, éclairée, plus la lumière de l'applique la nuit
    const allumage = game.halos?.allumage ?? uniform(0)
    const palette = texture(game.resources.yaniPaletteTexture).rgb
    const lettre = new MeshDefaultMaterial({ colorNode: palette })
    const lettreSortie = lettre.outputNode
    lettre.outputNode = Fn(() =>
    {
        const sortie = lettreSortie.toVar()
        const ajout = palette.mul(color(APPLIQUE)).mul(allumage.mul(0.62))
        // une lettre peinte reste lisible à l'ombre (face nord de l'arche) : jamais sous 55 % de sa couleur
        sortie.rgb.assign(sortie.rgb.add(ajout).max(palette.mul(0.55)).min(0.98))
        return sortie
    })()
    materials.save('enseigneLettre', lettre)

    // Sprint 5 : le contour rétroéclairé n'est plus allumé, ni de jour ni de nuit. Sa lueur crème avait la teinte et
    // la clarté des lettres éclairées : de nuit, lettres et contour se fondaient en une seule forme empâtée, et
    // BIBLIOTHÈQUE, DISQUES, MUSÉE, DRIVE-IN ou LE MONDE DE YANI ne se lisaient plus. Les lettres restent éclairées
    // par l'applique (enseigneLettre) ; le contour, qui débordait des lettres de 4,5 à 8 %, n'est plus dessiné.
    for(const [ nom ] of RETRO)
    {
        const retro = new THREE.MeshBasicNodeMaterial()
        retro.visible = false
        materials.save(nom, retro)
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

    // lumignons des fenêtres (blender/batiments.py), allumés la nuit : FeteLumieres.js
    game.fete?.creerMateriaux(materials)
}
