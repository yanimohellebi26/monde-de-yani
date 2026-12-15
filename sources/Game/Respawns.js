import * as THREE from 'three/webgpu'
import { respawns } from '../yani/placements.js'
import { Game } from './Game.js'

export class Respawns
{
    constructor(defaultName = 'landing')
    {
        this.game = Game.getInstance()
        this.defaultName = defaultName

        this.setItems()
    }

    setItems()
    {
        this.items = new Map()

        // points de réapparition de l'île de Yani (scripts/placements.py)
        for(const respawn of respawns())
        {
            this.items.set(respawn.name, {
                name: respawn.name,
                position: new THREE.Vector3(respawn.x, 4, respawn.z),
                rotation: respawn.ry
            })
        }
    }

    getByName(name)
    {
        return this.items.get(name)
    }

    getDefault()
    {
        return this.items.get(this.defaultName)
    }

    getClosest(position)
    {
        let closestItem = null
        let closestDistance = Infinity

        this.items.forEach((item) =>
        {
            const distance = Math.hypot(item.position.x - position.x, item.position.z - position.z)

            if(distance < closestDistance)
            {
                closestDistance = distance
                closestItem = item
            }
        })

        return closestItem
    }
}