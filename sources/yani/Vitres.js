import * as THREE from 'three/webgpu'
import { color, Fn, mix, positionWorld, uniform, uv, vec4 } from 'three/tsl'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'

/**
 * Lumières qui suivent le jour et la nuit : vitres des bâtiments et lampes du dehors.
 *
 * Les anciens matériaux « RadialGradient » divisent la couleur par sa luminance puis la multiplient par
 * 1,7 : le verre orange sortait vers 4 à 7 en HDR, loin au-dessus du seuil du bloom (1), de jour comme de
 * nuit. Ici, pas de division : des couleurs sous 1,2, et un mélange piloté par game.halos.allumage
 * (0 le jour, 1 la nuit, intervalle « eclairage » du cycle, Halos.js).
 *
 * Vitres (noms posés par blender/lib.py, LUMINEUX) :
 * - de jour, un verre bleu-gris, plus clair en bas qu'en haut (UV de 0 en bas à 1 en haut), sous le seuil
 *   du bloom et pris dans le brouillard comme les murs ;
 * - la nuit, emissiveVitre* s'allume en crème chaud (#ffe4ad, force vers 1,05) ; les variantes
 *   emissiveVitre*B restent éteintes (verre sombre), pour qu'une partie seulement des fenêtres brille.
 *
 * Lampes (emissiveLanterne) : un blanc chaud doux la nuit (sprint 4), un verre ambré éteint le jour.
 */

// verre de jour : bas, haut
const JOUR = [ '#8fa7c0', '#5d7091' ]
// verre éteint la nuit
const NUIT_ETEINTE = [ '#323c52', '#232a3c' ]

// nom, teinte allumée du bas, teinte allumée du haut, force
const VITRES = [
    [ 'emissiveVitre',      '#ffe4ad', '#f3c58a', 1.05 ],
    [ 'emissiveVitreRose',  '#ffd2ee', '#e0a6ee', 1.0 ],
    [ 'emissiveVitreBleue', '#d6f5ff', '#9cc6f2', 1.0 ],
]

export function creerLumieresJourNuit(materials)
{
    const game = materials.game
    const allumage = game.halos?.allumage ?? uniform(0)
    const hauteur = uv().y.smoothstep(0.05, 0.95)

    const jour = mix(color(JOUR[0]), color(JOUR[1]), hauteur)
    const eteinte = mix(color(NUIT_ETEINTE[0]), color(NUIT_ETEINTE[1]), hauteur)

    const vitre = (nuit) =>
    {
        const material = new THREE.MeshBasicNodeMaterial()
        material.outputNode = Fn(() =>
        {
            // le mur écarté en trame devant la caméra emporte ses fenêtres
            if(game.view?.transparence)
                game.view.transparence.ecarte(positionWorld).discard()
            const couleur = mix(jour, nuit, allumage).toVar()
            // le brouillard prend le verre comme les murs le jour ; la nuit, les fenêtres allumées percent un peu
            couleur.assign(game.fog.strength.mul(allumage.mul(- 0.5).add(1)).mix(couleur, game.fog.color))
            const sortie = vec4(couleur, 1)
            sortie.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, sortie))
            return sortie
        })()
        material.fog = false
        material.userData.prevent = true
        return material
    }

    for(const [ nom, bas, haut, force ] of VITRES)
    {
        materials.save(nom, vitre(mix(color(bas), color(haut), hauteur).mul(force)))
        materials.save(`${nom}B`, vitre(eteinte))
    }

    // lampes du dehors
    // sprint 4 : un blanc chaud de lampe à incandescence, à peine au-dessus du seuil du bloom au cœur (avant : un
    // orange divisé par sa luminance puis ×1,7, soit près de 5 en rouge : la lampe saturait et bavait)
    const chaud = mix(color('#ffe9c6'), color('#ffbb7a'), uv().sub(0.5).length().mul(2))
    const allume = chaud.mul(1.12)
    const lanterne = new THREE.MeshBasicNodeMaterial({ transparent: true })
    lanterne.outputNode = Fn(() =>
    {
        if(game.view?.transparence)
            game.view.transparence.ecarte(positionWorld).discard()
        const sortie = vec4(mix(color('#c8ad83'), allume, allumage), 1)
        sortie.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, sortie))
        return sortie
    })()
    lanterne.fog = false
    lanterne.userData.prevent = true
    materials.save('emissiveLanterne', lanterne)
}
