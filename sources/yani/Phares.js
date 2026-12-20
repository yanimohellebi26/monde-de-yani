import * as THREE from 'three/webgpu'
import { color, min, uniform, vec3 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'

/**
 * Phares automatiques (Yani, sprint 6 : « quand la nuit tombe et que t'es en voiture, elle allume les phares »).
 *
 * - Au crépuscule sombre et la nuit (intervalle « phares » du cycle, DayCycles.js), la voiture conduite allume
 *   ses phares et ses feux arrière ; elle les éteint au jour, ou quand on en descend. Les voitures garées
 *   restent éteintes (Garage.js les montre sans feux).
 * - De jour, les optiques sont du verre clair, sans lueur (avant : toujours allumées).
 * - Les phares éclairent vraiment devant : un cône de lumière chaude sur le sol et les murs, calculé dans le
 *   matériau commun (Halos.noeud → noeud() ci-dessous), sous le seuil du bloom. Le moteur n'a qu'une lumière
 *   directionnelle : pas de vraie lampe, donc pas d'ombre ni de passe de rendu en plus (quelques opérations
 *   par pixel).
 * - Freiner allume les feux stop comme avant (VisualVehicle.js) ; la nuit, les feux arrière restent en veilleuse.
 */
export class Phares
{
    constructor()
    {
        this.game = Game.getInstance()

        this.force = uniform(0)
        this.origine = uniform(new THREE.Vector3(0, -100, 0))
        this.avant = uniform(new THREE.Vector3(1, 0, 0))
        // crème chaud : la couleur propre de la surface × intensite, plus un fond pour l'asphalte sombre,
        // plafonné à PLAFOND (la nuit, même un trottoir clair reste sous le seuil du bloom)
        this.couleur = uniform(color('#ffe7bf'))
        this.intensite = uniform(1.5)
        this.fond = uniform(0.05)
        this.plafond = uniform(0.45)
        this.portee = 20

        this.allume = false
        this.valeur = 0
        this.voiture = null
        this.originaux = new WeakMap()

        // optiques éteintes : verre gris-bleu clair, éclairé comme le reste ; veilleuses rouges mates
        this.verreEteint = new MeshDefaultMaterial({ colorNode: color('#a7b1bb'), hasWater: false, hasLightBounce: false })
        this.veilleuse = new THREE.MeshBasicNodeMaterial({ colorNode: vec3(0.62, 0.1, 0.07) })

        this.game.ticker.events.on('tick', () => this.update(), 9)
    }

    /** lumière des phares ajoutée à une surface (base = sa couleur propre), au monde « position » */
    noeud(base, position)
    {
        const d = position.sub(this.origine)
        const avant = this.avant.xz
        const long = d.xz.dot(avant)
        const travers = d.xz.sub(avant.mul(long)).length()
        // un cône d'environ 2 × 20° qui s'ouvre avec la distance, bords doux
        const largeur = long.mul(0.36).add(0.45)
        const cone = travers.smoothstep(largeur, largeur.mul(0.4))
        const portee = long.smoothstep(0.35, 2.2).mul(long.smoothstep(this.portee, 4))
        // pas au-dessus de 2,6 m plus haut que les optiques (façades : le bas des murs seulement)
        const hauteur = position.y.smoothstep(this.origine.y.add(2.6), this.origine.y.add(0.5))
        const lumiere = min(base.mul(this.intensite).add(this.fond), this.plafond)
        return lumiere.mul(this.couleur).mul(cone.mul(portee).mul(hauteur).mul(this.force))
    }

    /** la nuit pour les phares : l'intervalle du cycle (il suit un forçage de l'heure, debug compris) */
    nuit()
    {
        return this.game.dayCycles.intervalEvents.get('phares')?.inInterval ?? false
    }

    optiques(vv)
    {
        const chassis = vv?.parts?.chassis
        if(!chassis)
            return null
        if(this.voiture?.chassis === chassis)
            return this.voiture
        const v = { chassis, phares: [], stop: vv.parts.stopLights ?? null, centre: new THREE.Vector3() }
        chassis.traverse((o) => { if(o.isMesh && /^headlights/i.test(o.name)) v.phares.push(o) })
        if(v.phares[0])
        {
            const m = v.phares[0]
            m.geometry.computeBoundingBox()
            m.geometry.boundingBox.getCenter(v.centre)
            v.mesh = m
        }
        for(const m of [ ...v.phares, v.stop ])
        {
            if(m && !this.originaux.has(m))
                this.originaux.set(m, m.material)
        }
        // la voiture qu'on quitte (garage) : on lui rend ses matériaux
        if(this.voiture)
            this.appliquer(this.voiture, false, false)
        this.voiture = v
        return v
    }

    appliquer(v, allume, freine)
    {
        for(const m of v.phares)
        {
            const voulu = allume ? this.originaux.get(m) : this.verreEteint
            if(m.material !== voulu)
                m.material = voulu
        }
        const stop = v.stop
        if(stop)
        {
            if(freine)
            {
                if(stop.material !== this.originaux.get(stop))
                    stop.material = this.originaux.get(stop)
            }
            else if(allume)
            {
                stop.visible = true
                if(stop.material !== this.veilleuse)
                    stop.material = this.veilleuse
            }
        }
    }

    update()
    {
        const g = this.game
        const vv = g.world?.visualVehicle
        const v = this.optiques(vv)
        if(!v)
            return
        const enVoiture = !!g.player && !g.pieton?.actif && !g.salle?.batiment
        this.allume = enVoiture && this.nuit()

        // allumage franc mais pas instantané (0,3 s), extinction un peu plus lente
        const dt = Math.min(g.ticker.delta, 1 / 20)
        const cible = this.allume ? 1 : 0
        this.valeur += (cible - this.valeur) * (1 - Math.exp(- (cible > this.valeur ? 10 : 6) * dt))
        if(Math.abs(cible - this.valeur) < 0.003)
            this.valeur = cible
        this.force.value = this.valeur

        // VisualVehicle (avant nous dans l'image) montre les feux stop si l'on freine : on leur rend leur matériau
        this.appliquer(v, this.valeur > 0.5, this.freineVoulu())

        if(this.valeur > 0 && v.mesh)
        {
            v.mesh.updateWorldMatrix(true, false)
            this.origine.value.copy(v.centre).applyMatrix4(v.mesh.matrixWorld)
            const f = g.physicalVehicle?.forward
            if(f)
            {
                this.avant.value.set(f.x, 0, f.z)
                if(this.avant.value.lengthSq() > 1e-6)
                    this.avant.value.normalize()
                // les optiques sont au bout du capot : le cône part un peu derrière, pour éclairer dès le pare-chocs
                this.origine.value.addScaledVector(this.avant.value, - 0.3)
            }
        }
    }

    /** même règle que VisualVehicle pour les feux stop */
    freineVoulu()
    {
        const g = this.game
        const p = g.player
        const v = g.physicalVehicle
        if(!p || !v)
            return false
        const enMarche = v.speed > 0.5
        return p.braking || (enMarche && p.accelerating !== 0 && Math.sign(p.accelerating) !== (v.goingForward ? 1 : -1))
    }
}
