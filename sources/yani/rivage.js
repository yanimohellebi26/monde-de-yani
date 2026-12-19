import layout from '../../blender/layout.json'

const ile = layout.ile
const ilots = layout.archipel?.ilots ?? []
const bord = layout.worldSize / 2 - 3

/**
 * Distance au rivage, en « rayons d'île » : 1 = le bord. Sur l'île principale, c'est la superellipse de
 * blender/layout.json. Autour d'un îlot de l'archipel, on compte la même distance en mètres au-delà de son
 * rayon : on n'est pas « en mer » sur le circuit, la piste ou l'îlot du phare, et le retour du large se
 * déclenche à la même distance de leur rivage que de celui de l'île.
 */
export function rayonRivage(x, z)
{
    let rayon = Math.pow(Math.abs(x / ile.demi[0]) ** ile.n + Math.abs(z / ile.demi[1]) ** ile.n, 1 / ile.n)
    for(const ilot of ilots)
        rayon = Math.min(rayon, 1 + (Math.hypot(x - ilot.centre[0], z - ilot.centre[1]) - ilot.rayon) / ile.demi[0])
    // le monde s'arrête à quelques mètres de l'îlot du phare : au bord du terrain, on est toujours « trop loin »
    if(Math.abs(x) > bord || Math.abs(z) > bord)
        rayon = Math.max(rayon, 1.5)
    return rayon
}
