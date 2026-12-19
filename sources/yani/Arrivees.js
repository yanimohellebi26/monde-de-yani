import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { Player } from '../Game/Player.js'
import layout from '../../blender/layout.json'

/**
 * Téléportation par la carte, à portée d'E (audit du 19/12, bugs 2 et 4).
 *
 * Avant, la voiture était posée sur le point de réapparition de placements.py, sur la route : à environ
 * 5 m de la porte, hors du rayon du point « Entrer » (4 m), sans étiquette. « Place et CV » posait au
 * paddock, de l'autre côté de la route, le panneau dans le dos.
 *
 * Ici, pour chaque lieu, on vise son point d'interaction : la porte d'un bâtiment, la face du panneau du CV
 * tournée vers la place, le point du circuit, du bowling… La voiture est posée devant, nez vers lui, à une
 * place où elle tient (essais à plusieurs distances et de part et d'autre), sur le sol trouvé par un rayon.
 * À pied, le personnage est posé entre la voiture et le point. S'il n'y a pas de place, on garde l'ancienne
 * téléportation (Autopilote.teleporter, agent conduite).
 */

export class Arrivees
{
    constructor()
    {
        this.game = Game.getInstance()
    }

    /** { point (x, z), dehors (direction unitaire du point vers l'extérieur), rayon } du lieu, ou null */
    cible(nom, rang = 0)
    {
        const g = this.game
        const items = g.world.batiments?.items
        // le labo de l'îlot du phare : sa porte, s'il est chargé (sinon le point du phare)
        const batiment = nom === 'phare' ? g.archipel?.labo : items?.get(nom)
        if(batiment?.pointEntrer && batiment.axeZ && !batiment.absent)
        {
            const p = batiment.positionEntrer
            return { x: p.x, z: p.z, dx: - batiment.axeZ.x, dz: - batiment.axeZ.z, rayon: batiment.pointEntrer.rayon ?? 2.5 }
        }

        // la place : la face du panneau du CV tournée vers l'esplanade (le panneau a un point par face)
        if(nom === 'landing')
        {
            const cv = items?.get('cv')
            const points = cv?.references.items.get('pointCv') ?? cv?.references.items.get('pointcv')
            const place = layout.place
            if(cv && points?.length && place)
            {
                const face = [ ...points ].sort((a, b) =>
                    Math.hypot(a.position.x - place.x, a.position.z - place.z) - Math.hypot(b.position.x - place.x, b.position.z - place.z))[0]
                const dx = face.position.x - cv.centre.x
                const dz = face.position.z - cv.centre.z
                const n = Math.hypot(dx, dz) || 1
                return { x: face.position.x, z: face.position.z, dx: dx / n, dz: dz / n, rayon: 4.5 }
            }
            return null
        }

        // la pêche : le point au pied du ponton (Peche.setRive), abordé depuis la rive, à l'est
        if(nom === 'peche' && g.peche?.pointRive)
        {
            const r = g.peche.pointRive
            return { x: r.x, z: r.z, dx: 1, dz: 0, rayon: r.item.rayon, auSol: true }
        }

        // les lieux dehors (circuit, bowling, Car-Foot, piste, pêche) : leur premier point, abordé du côté
        // de l'ancien point de réapparition (la route)
        const zone = items?.get(nom)
        const respawn = g.respawns.getByName(nom)
        if(!zone || !respawn)
            return null
        // le point le plus proche de la route (la piste en a trois : course, vélo, natation)
        const premier = [ ...zone.references.getStartingWith('point') ].flatMap(([ , liste ]) => liste)
            .sort((a, b) => a.position.distanceTo(respawn.position) - b.position.distanceTo(respawn.position))[rang]
        if(!premier)
            return null
        const dx = respawn.position.x - premier.position.x
        const dz = respawn.position.z - premier.position.z
        const n = Math.hypot(dx, dz)
        if(n < 0.5)
            return null
        // un point posé au sol (circuit, bowling, Car-Foot, piste) : la voiture peut s'arrêter dessus
        return { x: premier.position.x, z: premier.position.z, dx: dx / n, dz: dz / n, rayon: 2.5, auSol: true }
    }

    /** hauteur du sol fixe sous (x, z), ou null */
    sol(x, z)
    {
        const g = this.game
        const RAPIER = g.RAPIER
        const corps = g.physicalVehicle.chassis?.physical?.body
        const fixe = (collider) => !!collider.parent()?.isFixed()
        const touche = g.physics.world.castRay(new RAPIER.Ray({ x, y: 40, z }, { x: 0, y: - 1, z: 0 }), 80, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, g.physics.categories.object, undefined, corps, fixe)
        return touche ? 40 - touche.timeOfImpact : null
    }

    /** la voiture tient-elle là (boîte de 4,3 × 1,6 × 2,2 m, de 0,35 à 1,95 m au-dessus du sol), sans toucher le décor fixe ? */
    libre(x, y, z, rotation, filtre = null)
    {
        const g = this.game
        const RAPIER = g.RAPIER
        const corps = g.physicalVehicle.chassis?.physical?.body
        const fixe = filtre ?? ((collider) => !!collider.parent()?.isFixed())
        // la voiture avance selon (cos r, 0, −sin r) : sa longueur est l'axe x local après une rotation r autour de y
        const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), rotation)
        const boite = new RAPIER.Cuboid(2.15, 0.8, 1.1)
        return !g.physics.world.intersectionWithShape({ x, y: y + 1.15, z }, { x: q.x, y: q.y, z: q.z, w: q.w }, boite, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, g.physics.categories.object, undefined, corps, fixe)
    }

    /** le sol sous les quatre coins de la voiture reste à 30 cm du sol sous son centre */
    plat(x, y, z, rotation)
    {
        const ax = Math.cos(rotation), az = - Math.sin(rotation)
        for(const [ l, c ] of [ [ 1.6, 0.8 ], [ 1.6, -0.8 ], [ -1.6, 0.8 ], [ -1.6, -0.8 ] ])
        {
            const sol = this.sol(x + ax * l - az * c, z + az * l + ax * c)
            if(sol === null || Math.abs(sol - y) > 0.3)
                return false
        }
        return true
    }

    /**
     * près de `position` (point de réapparition, voiture à 1 m au-dessus du sol), une place où la voiture ne touche
     * ni le décor ni un autre corps (voiture garée, objet à renverser) : R au départ posait la voiture sur le 4×4
     * garé à la place 1. Rend `position` telle quelle si rien n'est libre dans un rayon de 9 m.
     */
    degager(position, rotation)
    {
        const tous = (collider) => !!collider.parent()
        const eau = this.game.water?.surfaceElevation ?? -0.3
        for(const r of [ 0, 2.5, 4, 5.5, 7, 9 ])
            for(let k = 0; k < (r === 0 ? 1 : 12); k++)
            {
                const a = k / 12 * Math.PI * 2
                const x = position.x + Math.cos(a) * r
                const z = position.z + Math.sin(a) * r
                const y = this.sol(x, z)
                if(y === null || y < eau || !this.plat(x, y, z, rotation))
                    continue
                if(this.libre(x, y, z, rotation, tous))
                    return r === 0 ? position : new THREE.Vector3(x, y + 1.0, z)
            }
        return position
    }

    /** pose de la voiture pour ce lieu : { position, rotation, cible } ou null */
    pose(nom)
    {
        // un lieu dehors peut avoir plusieurs points (la piste : vélo, course, natation) : on essaie le suivant
        for(let rang = 0; rang < 3; rang++)
        {
            const c = this.cible(nom, rang)
            if(!c)
                return null
            const pose = this.poseVers(c)
            if(pose || !c.auSol)
                return pose
        }
        return null
    }

    poseVers(c)
    {
        // devant une porte, on arrive de face ; un point au sol (circuit, bowling, piste…) peut s'aborder
        // d'un autre côté si le premier est encombré (gradins, rails de la piste de bowling)
        const angles = c.auSol ? [ 0, 0.79, -0.79, 1.57, -1.57, 2.36, -2.36, 3.14 ] : [ 0 ]
        for(const angle of angles)
        {
            const cos = Math.cos(angle), sin = Math.sin(angle)
            const dx = c.dx * cos - c.dz * sin
            const dz = c.dx * sin + c.dz * cos
            const pose = this.poseDepuis(c, dx, dz)
            if(pose)
                return pose
        }
        return null
    }

    /** la voiture arrive par la direction (dx, dz) (du point vers l'extérieur), nez vers le point */
    poseDepuis(c, dx, dz)
    {
        const rotation = Math.atan2(dz, - dx)
        const lateral = { x: - dz, z: dx }
        // centre de la voiture dans le rayon du point (marge de 0,4 m) : devant une porte, à 3 m environ
        // (le capot ne touche pas la façade) ; sur un point au sol, au plus près
        const distances = c.auSol ? [ 1.6, 1.2, 1.9, 0.8 ] : [ 3.0, 3.3, 2.7, 3.6, 2.4 ]
        const cotes = c.auSol ? [ 0, 0.7, -0.7, 1.3, -1.3 ] : [ 0, 1, -1, 1.8, -1.8 ]
        for(const cote of cotes)
            for(const d of distances)
            {
                if(Math.hypot(d, cote) > c.rayon - 0.4)
                    continue
                const x = c.x + dx * d + lateral.x * cote
                const z = c.z + dz * d + lateral.z * cote
                const y = this.sol(x, z)
                if(y === null || y < (this.game.water?.surfaceElevation ?? -0.3))
                    continue
                // sol à peu près plat sous les quatre roues (pas sur un banc, une marche ou un muret)
                if(!this.plat(x, y, z, rotation))
                    continue
                if(this.libre(x, y, z, rotation))
                    return { position: new THREE.Vector3(x, y + 1.0, z), rotation, cible: { ...c, dx, dz } }
            }
        return null
    }

    /** téléporte vers le lieu ; false si on n'a pas trouvé de place (l'appelant garde l'ancienne voie) */
    teleporter(nom, apres = null)
    {
        const g = this.game
        // le labo de l'îlot ne se charge qu'à l'approche : on le charge d'abord, puis on pose devant sa porte
        const archipel = g.archipel
        if(nom === 'phare' && archipel && archipel.etat !== 'complet')
        {
            if(archipel.etat === 'leger')
                archipel.charger()
            else if(archipel.etat === 'cache')
                archipel.montrer(true)
            const debut = performance.now()
            const attendre = () =>
            {
                if(archipel.etat === 'complet' && archipel.labo?.pointEntrer)
                {
                    if(!this.poser(nom, apres))
                        g.autopilote?.teleporter(nom, apres) ?? g.player.respawn(nom, apres)
                }
                else if(performance.now() - debut > 8000)
                    g.autopilote?.teleporter(nom, apres) ?? g.player.respawn(nom, apres)
                else
                    setTimeout(attendre, 100)
            }
            attendre()
            return true
        }
        return this.poser(nom, apres)
    }

    poser(nom, apres = null)
    {
        const g = this.game
        const pose = this.pose(nom)
        if(!pose)
            return false
        g.autopilote?.arreter?.()
        g.overlay.show(() =>
        {
            g.physicalVehicle.moveTo(pose.position, pose.rotation)
            const pieton = g.pieton
            if(pieton?.actif)
            {
                pieton.teleporter(pose.position, pose.rotation)
                // à pied : entre la voiture et le point, tourné vers lui
                const c = pose.cible
                for(const d of [ 1.5, 2.0, 1.1, 2.6 ])
                {
                    const x = c.x + c.dx * d, z = c.z + c.dz * d
                    const place = pieton.poserSur(x, z, pose.position.y + 2, pose.position.y + 1)
                    if(place)
                    {
                        pieton.placer(place)
                        pieton.cap = Math.atan2(- c.dx, - c.dz)
                        break
                    }
                }
            }
            g.player.state = Player.STATE_DEFAULT
            g.interactivePoints.needsTest = true
            if(apres)
                apres()
            g.overlay.hide()
        })
        return true
    }
}
