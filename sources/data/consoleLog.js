import * as THREE from 'three/webgpu'
import { anglais } from '../yani/langue.js'

const text = anglais ? `
╔═ Yani's World ════════╗
║ An island to explore by car, on foot or on skates.
║ My professional portfolio: https://yanimohellebi.tech
╚═══════════════════════╝

╔═ Engine ══════════════╗
║ The engine comes from folio-2025, Bruno Simon's portfolio, under the MIT licence.
║ https://github.com/brunosimon/folio-2025
║ Three.js (rendering, release ${THREE.REVISION}) ⇒ https://threejs.org/
║ Rapier (physics)          ⇒ https://rapier.rs/
║ Sound effects synthesised with Web Audio
║ Licences                  ⇒ licences.txt
║ Music by Kounine (CC0)    ⇒ https://linktr.ee/Kounine
╚═══════════════════════╝

╔═ Debug ═══════════════╗
║ Add #debug to the address and reload the page.
║ [V] for the free camera.
╚═══════════════════════╝
` : `
╔═ Le monde de Yani ════╗
║ Une île à explorer en voiture, à pied ou en patins.
║ Mon portfolio pro : https://yanimohellebi.tech
╚═══════════════════════╝

╔═ Moteur ══════════════╗
║ Le moteur vient de folio-2025, le portfolio de Bruno Simon, sous licence MIT.
║ https://github.com/brunosimon/folio-2025
║ Three.js (rendu, release ${THREE.REVISION}) ⇒ https://threejs.org/
║ Rapier (physique)         ⇒ https://rapier.rs/
║ Bruitages synthétisés en Web Audio
║ Licences                  ⇒ licences.txt
║ Musique de Kounine (CC0)  ⇒ https://linktr.ee/Kounine
╚═══════════════════════╝

╔═ Debug ═══════════════╗
║ Ajoute #debug à l'adresse et recharge la page.
║ [V] pour la caméra libre.
╚═══════════════════════╝
`
let finalText = ''
let finalStyles = []
const stylesSet = {
    letter: 'color: #ffffff; font: 400 1em monospace;',
    pipe: 'color: #6f9bff; font: 400 1em monospace;',
}
let currentStyle = null
for(let i = 0; i < text.length; i++)
{
    const char = text[i]

    const style = char.match(/[╔║═╗╚╝╔╝]/) ? 'pipe' : 'letter'
    if(style !== currentStyle)
    {
        currentStyle = style
        finalText += '%c'

        finalStyles.push(stylesSet[currentStyle])
    }
    finalText += char
}

export default [finalText, ...finalStyles]