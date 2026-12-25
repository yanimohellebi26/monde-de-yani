import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { avantChangementDeLangue } from './langue.js'

/**
 * Changer de langue recharge la page (les textes 3D sont dessinés au chargement).
 * Avant le rechargement, on note où en est le joueur ; au retour, on saute l'intro et on le remet
 * au même endroit : voiture, et piéton s'il marchait (s'il était dans une salle, il y rentre seul).
 * La note vit dans sessionStorage et ne sert qu'une fois.
 */

const CLE = 'yaniReprise'

function lire()
{
    try
    {
        const brut = sessionStorage.getItem(CLE)
        sessionStorage.removeItem(CLE)
        const etat = brut ? JSON.parse(brut) : null
        return etat && Number.isFinite(etat.voiture?.x) ? etat : null
    }
    catch(e)
    {
        return null
    }
}

/** l'état noté avant le rechargement, ou null (premier chargement, ou stockage refusé) */
export const reprise = lire()

/** note la place du joueur : avant un changement de langue, ou quand l'affichage 3D lâche (Panne.js) */
export function noterPlace()
{
    const game = Game.getInstance()
    const voiture = game?.physicalVehicle
    if(!voiture || game.world?.intro)
        return
    const pieton = game.pieton
    const etat = {
        voiture: { x: voiture.position.x, y: voiture.position.y, z: voiture.position.z, angle: voiture.yRotation ?? 0 },
        pieton: pieton?.actif ? { x: pieton.position.x, y: pieton.position.y, z: pieton.position.z, cap: pieton.cap ?? 0 } : null,
    }
    try
    {
        sessionStorage.setItem(CLE, JSON.stringify(etat))
    }
    catch(e) {}
}

avantChangementDeLangue(noterPlace)

/** remet le joueur là où il était (appelé par Reveal quand l'intro est sautée) */
export function reprendre()
{
    if(!reprise)
        return
    const game = Game.getInstance()
    const { voiture, pieton } = reprise
    const position = new THREE.Vector3(voiture.x, voiture.y + 0.3, voiture.z)
    game.physicalVehicle.moveTo(position, voiture.angle)
    game.reveal.position2Uniform.value.set(voiture.x, voiture.z)
    if(pieton && game.pieton)
    {
        game.pieton.descendre(true)
        game.pieton.placer(new THREE.Vector3(pieton.x, pieton.y + 0.1, pieton.z))
        game.pieton.cap = pieton.cap
        game.pieton.cacherIndice?.()
    }
}
