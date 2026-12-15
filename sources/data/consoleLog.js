import * as THREE from 'three/webgpu'

const text = `
╔═ Le monde de Yani ════╗
║ Une île à explorer en voiture, à pied ou en patins.
║ Mon portfolio pro : https://yanimohellebi.tech
╚═══════════════════════╝

╔═ Moteur ══════════════╗
║ Le moteur vient de folio-2025, le portfolio de Bruno Simon, sous licence MIT.
║ https://github.com/brunosimon/folio-2025
║ Three.js (rendu, release ${THREE.REVISION}) ⇒ https://threejs.org/
║ Rapier (physique)         ⇒ https://rapier.rs/
║ Howler.js (son)           ⇒ https://howlerjs.com/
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