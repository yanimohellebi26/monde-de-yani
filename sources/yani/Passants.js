import * as THREE from 'three/webgpu'
import { attribute, cos, float, floor, Fn, instanceIndex, mix, normalGeometry, normalLocal, positionGeometry, sin, step, uniform, uniformArray, uv, varying, vec3 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import DONNEES from './passants.json'

/**
 * Les passants de la place : ils vont d'un endroit à l'autre (le livre du CV, la statue, le kiosque, les vitrines…),
 * s'arrêtent, regardent, et repartent. Ils contournent le visiteur, se font signe de la main, et s'écartent en
 * courant quand une voiture arrive.
 *
 * - Les chemins viennent de Recast Navigation, calculés à l'avance (scripts/passants.mjs → passants.json) : rien à
 *   charger ni à calculer ici, on suit des points. La grille des cases libres sert aux écarts.
 * - Toute la foule est un seul maillage (blender/passants.py) répété : un appel de dessin, un pour l'ombre. Le
 *   shader balance bras et jambes, choisit les couleurs et n'affiche que les accessoires de chacun.
 */

const ROLES = 6                 // peau, cheveux, haut, bas, chaussures, accent (puis sombre et blanc, communs)
const VARIANTE = { court: 1, long: 2, chignon: 3, casquette: 4, beret: 5, jupe: 6, manteau: 7, sac: 8, echarpe: 9 }
// tirés au sort à chaque visite
const HABITANTS = [
    { avec: [ 'court', 'sac' ], taille: 1.04, couleurs: [ '#c98f68', '#2b211d', '#3f6ea8', '#33405e', '#e4dfd2', '#b5563f' ] },
    { avec: [ 'long', 'jupe', 'echarpe' ], taille: 0.97, couleurs: [ '#f0c3a0', '#8a4b2a', '#e4d9c3', '#4a4458', '#4a3b38', '#b5563f' ] },
    { avec: [ 'chignon', 'manteau' ], taille: 0.98, couleurs: [ '#e2ab84', '#4a3a35', '#5b7f63', '#3a3f55', '#5b4638', '#c99a45' ] },
    { avec: [ 'casquette' ], taille: 1.05, couleurs: [ '#8a5a3f', '#1f1a1c', '#c99a45', '#4b5a72', '#d9d2c4', '#2f5f9a' ] },
    { avec: [ 'beret', 'manteau', 'echarpe' ], taille: 1, couleurs: [ '#f2cdb0', '#b9b3ad', '#7a6590', '#4a4a5c', '#3a3335', '#a84a3a' ] },
    { avec: [ 'long', 'sac' ], taille: 0.95, couleurs: [ '#a87350', '#241c1c', '#a84a3a', '#3f4f6e', '#e4dfd2', '#3f7a6a' ] },
    { avec: [ 'court', 'manteau' ], taille: 1.07, couleurs: [ '#f0c3a0', '#a8794a', '#41506e', '#2f3444', '#5b4638', '#c99a45' ] },
    { avec: [ 'chignon', 'jupe' ], taille: 0.94, couleurs: [ '#7a4a35', '#1f1a1c', '#d8b56a', '#3a3f55', '#4a3b38', '#3f7a6a' ] },
    { avec: [ 'court', 'echarpe' ], taille: 1.02, couleurs: [ '#d9a27c', '#5a5450', '#4f7a80', '#5a4a42', '#3a3335', '#c98a3a' ] },
]
const HANCHE = 0.5, EPAULE = 0.838, SOL = 0.02
const PORTEE = 70               // m : au-delà, ni dessin ni calcul
const G = DONNEES.grille
const CASES = Uint8Array.from(atob(G.bits), (c) => c.charCodeAt(0))

/** peut-on se tenir là ? */
export const libre = (x, z) =>
{
    const i = Math.floor((x - G.x0) / G.pas), j = Math.floor((z - G.z0) / G.pas)
    if(i < 0 || j < 0 || i >= G.nx || j >= G.nz)
        return false
    const k = j * G.nx + i
    return (CASES[k >> 3] >> (k & 7) & 1) === 1
}

/** peut-on y aller tout droit ? */
const degage = (ax, az, bx, bz) =>
{
    const n = Math.ceil(Math.hypot(bx - ax, bz - az) / (G.pas * 0.8))
    for(let i = 1; i <= n; i++)
        if(!libre(ax + (bx - ax) * i / n, az + (bz - az) * i / n))
            return false
    return true
}

const ecartAngle = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b))

export class Passants
{
    constructor(modele)
    {
        this.game = Game.getInstance()
        let geometrie = null
        modele.scene.traverse((o) => { if(o.isMesh) geometrie = o.geometry })
        if(!geometrie)
            return

        // peu de monde : la place doit rester dégagée
        this.nombre = this.game.quality.level === 0 ? 6 : 4
        this.temps = uniform(0)
        this.setHabitants()
        this.setMaillage(geometrie)
        this.game.ticker.events.on('tick', () => this.update(), 11)
    }

    // ------------------------------------------------------------------ les gens

    setHabitants()
    {
        const lieux = DONNEES.points.map((_, i) => i).sort(() => Math.random() - 0.5)
        this.gens = [ ...HABITANTS ].sort(() => Math.random() - 0.5).slice(0, this.nombre).map((fiche, i) =>
        {
            const p = DONNEES.points[lieux[i]]
            return {
                fiche, i, x: p.x, z: p.z, cap: p.cap, lieu: lieux[i], but: null, suite: [], etat: 'pause',
                attente: 1 + Math.random() * 7, allure: 0.72 + Math.random() * 0.28, vitesse: 0, phase: Math.random() * 6,
                salut: 0, saluer: 0, dernierSalut: 0, bloque: 0, fx: 0, fz: 0,
            }
        })
    }

    /** choisir où aller : un endroit que personne n'occupe ni ne vise */
    partir(g)
    {
        const pris = new Set(this.gens.flatMap((o) => o === g ? [] : [ o.lieu, o.but ]))
        const choix = DONNEES.points.map((_, i) => i).filter((i) => i !== g.lieu && !pris.has(i))
        if(!choix.length)
            return
        const but = choix[Math.floor(Math.random() * choix.length)]
        const a = Math.min(g.lieu, but), b = Math.max(g.lieu, but)
        const plat = DONNEES.chemins[`${a}-${b}`] ?? []
        const points = []
        for(let i = 0; i < plat.length; i += 2)
            points.push([ plat[i], plat[i + 1] ])
        if(g.lieu > but)
            points.reverse()
        const fin = DONNEES.points[but]
        g.suite = [ ...points, [ fin.x, fin.z ] ]
        g.but = but
        g.etat = 'marche'
        g.bloque = 0
    }

    /** après un écart : rejoindre le lieu visible le plus proche, puis reprendre la promenade */
    rejoindre(g)
    {
        if(g.suite.length && degage(g.x, g.z, g.suite[0][0], g.suite[0][1]))
        {
            g.etat = 'marche'
            return
        }
        let mieux = -1, dMin = Infinity
        DONNEES.points.forEach((p, i) =>
        {
            const d = Math.hypot(p.x - g.x, p.z - g.z)
            if(d < dMin && degage(g.x, g.z, p.x, p.z))
            {
                dMin = d
                mieux = i
            }
        })
        if(mieux < 0)
        {
            g.etat = 'pause'
            g.attente = 2
            return
        }
        g.suite = [ [ DONNEES.points[mieux].x, DONNEES.points[mieux].z ] ]
        g.but = mieux
        g.etat = 'marche'
        g.bloque = 0
    }

    // ------------------------------------------------------------------ le maillage

    setMaillage(source)
    {
        const n = this.nombre
        const geometrie = source.clone()
        this.pose = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4)     // x, z, cap, taille
        this.geste = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3)    // phase, amplitude, salut
        this.pose.setUsage(THREE.DynamicDrawUsage)
        this.geste.setUsage(THREE.DynamicDrawUsage)
        geometrie.setAttribute('pose', this.pose)
        geometrie.setAttribute('geste', this.geste)

        const couleurs = uniformArray(this.gens.flatMap((g) => g.fiche.couleurs.map((c) => new THREE.Color(c))), 'color')
        // les accessoires de chacun, un bit par accessoire
        const masques = uniformArray(this.gens.map((g) => g.fiche.avec.reduce((m, nom) => m + 2 ** VARIANTE[nom], 1)), 'float')

        // le glTF retourne l'axe vertical des UV
        const role = floor(uv().x.mul(8))
        const variante = floor(uv().y.oneMinus().mul(16))
        const membre = floor(uv(1).x.mul(8))
        const est = (v, k) => step(v.sub(k).abs(), 0.5)

        const tournerX = (v, a, y) =>
        {
            const c = cos(a), s = sin(a), dy = v.y.sub(y)
            return vec3(v.x, y.add(dy.mul(c)).sub(v.z.mul(s)), dy.mul(s).add(v.z.mul(c)))
        }

        const materiau = new MeshDefaultMaterial({
            colorNode: varying(Fn(() =>
            {
                const habit = couleurs.element(instanceIndex.mul(ROLES).add(role.min(ROLES - 1).toInt()))
                const commun = mix(vec3(0.016, 0.012, 0.018), vec3(0.9), step(6.5, role))
                return mix(habit, commun, step(5.5, role))
            })()),
            hasWater: false,
        })
        materiau.positionNode = Fn(() =>
        {
            const pose = attribute('pose', 'vec4')
            const geste = attribute('geste', 'vec3')
            const balance = sin(geste.x).mul(geste.y)
            const brasG = est(membre, 1), brasD = est(membre, 2), jambeG = est(membre, 3), jambeD = est(membre, 4)
            const bras = brasG.add(brasD), jambes = jambeG.add(jambeD)

            const angle = balance.mul(jambeG.sub(jambeD).mul(0.62).add(brasD.sub(brasG).mul(0.5)))
            const pivot = bras.mul(EPAULE).add(jambes.mul(HANCHE))
            const p = tournerX(positionGeometry, angle, pivot).toVar()
            const nor = tournerX(normalGeometry, angle, float(0)).toVar()

            // le salut : le bras droit se lève sur le côté et la main s'agite
            const leve = geste.z.mul(sin(this.temps.mul(11)).mul(0.22).add(2.45)).mul(brasD)
            const c = cos(leve), s = sin(leve)
            const dx = p.x.add(0.165), dy = p.y.sub(EPAULE)
            const pSalut = vec3(dx.mul(c).add(dy.mul(s)).sub(0.165), dy.mul(c).sub(dx.mul(s)).add(EPAULE), p.z)
            p.assign(mix(p, pSalut, brasD))
            nor.assign(mix(nor, vec3(nor.x.mul(c).add(nor.y.mul(s)), nor.y.mul(c).sub(nor.x.mul(s)), nor.z), brasD))

            // un accessoire absent se replie en un point
            const present = floor(masques.element(instanceIndex).div(variante.exp2())).mod(2)
            p.mulAssign(present.mul(pose.w))
            p.y.addAssign(cos(geste.x).abs().mul(geste.y).mul(0.025))

            const cc = cos(pose.z), sc = sin(pose.z)
            normalLocal.assign(vec3(nor.x.mul(cc).add(nor.z.mul(sc)), nor.y, nor.z.mul(cc).sub(nor.x.mul(sc))))
            return vec3(p.x.mul(cc).add(p.z.mul(sc)).add(pose.x), p.y.add(SOL), p.z.mul(cc).sub(p.x.mul(sc)).add(pose.y))
        })()

        this.maillage = new THREE.Mesh(geometrie, materiau)
        this.maillage.name = 'passants'
        this.maillage.count = n
        this.maillage.frustumCulled = false
        this.maillage.castShadow = true
        this.maillage.receiveShadow = true
        this.game.scene.add(this.maillage)
    }

    // ------------------------------------------------------------------ à chaque image

    /** le visiteur et les voitures : { x, z, vx, vz, rayon, voiture } */
    obstacles(dt)
    {
        const liste = []
        const pieton = this.game.pieton
        const auto = this.game.physicalVehicle
        if(pieton?.actif)
            liste.push({ x: pieton.position.x, z: pieton.position.z, vx: pieton.vitesse.x, vz: pieton.vitesse.z, rayon: 0.75, visiteur: true })
        if(auto)
        {
            // la vitesse de la voiture, d'après son déplacement (une téléportation ne compte pas)
            const p = auto.position
            const d = this.avant ? { x: (p.x - this.avant.x) / dt, z: (p.z - this.avant.z) / dt } : { x: 0, z: 0 }
            const v = Math.hypot(d.x, d.z)
            this.avant = { x: p.x, z: p.z }
            liste.push({ x: p.x, z: p.z, vx: v < 60 ? d.x : 0, vz: v < 60 ? d.z : 0, rayon: 1.9, voiture: true })
        }
        for(const fiche of this.game.garage?.fiches ?? [])
            if(fiche !== this.game.garage.active && fiche.objet?.physical)
            {
                const p = fiche.objet.physical.body.translation()
                liste.push({ x: p.x, z: p.z, vx: 0, vz: 0, rayon: 1.9 })
            }
        return liste
    }

    update()
    {
        const dt = Math.min(this.game.ticker.deltaScaled ?? this.game.ticker.delta, 0.05)
        const camera = this.game.view.camera.position
        const visible = !this.game.salle?.batiment && Math.hypot(camera.x - layoutCentre.x, camera.z - layoutCentre.z) < PORTEE
        this.maillage.visible = visible
        if(!visible || !(dt > 0))
        {
            this.avant = null
            return
        }
        this.temps.value += dt
        const obstacles = this.obstacles(dt)
        const reduits = !!this.game.conduite?.reduits
        for(const g of this.gens)
        {
            this.maj(g, dt, obstacles, reduits)
            this.pose.setXYZW(g.i, g.x, g.z, g.cap, g.fiche.taille)
            this.geste.setXYZ(g.i, g.phase, Math.min(1.25, g.vitesse / 0.85), g.salut)
        }
        this.pose.needsUpdate = true
        this.geste.needsUpdate = true
    }

    maj(g, dt, obstacles, reduits)
    {
        const t = this.temps.value
        let capVoulu = g.cap
        let allure = 0
        let bond = 1

        // une voiture arrive dessus : on s'écarte de sa trajectoire
        for(const o of obstacles)
        {
            const v = Math.hypot(o.vx, o.vz)
            if(!o.voiture || v < 1.5)
                continue
            const dx = g.x - o.x, dz = g.z - o.z
            const devant = (dx * o.vx + dz * o.vz) / v
            const cote = (dx * - o.vz + dz * o.vx) / v
            if(devant > -1.5 && devant < 3.5 + v && Math.abs(cote) < 2.4)
            {
                // le côté choisi au départ est gardé : à hésiter d'une image à l'autre, on resterait sur place
                if(g.etat !== 'fuite')
                    g.sens = cote >= 0 ? 1 : -1
                const ouvert = (sens) => libre(g.x - o.vz / v * sens * 0.8, g.z + o.vx / v * sens * 0.8)
                // ce côté est fermé (une voiture garée, un mur) : l'autre, s'il reste le temps de traverser
                if(!ouvert(g.sens) && ouvert(- g.sens) && devant / v * 4.8 > Math.abs(cote) + 2)
                    g.sens *= -1
                g.fx = - o.vz / v * g.sens
                g.fz = o.vx / v * g.sens
                g.etat = 'fuite'
                g.attente = 0.7
                // la voiture est sur nous : un bond de côté
                if(Math.abs(devant) < 2.8 && Math.abs(cote) < 1.6)
                    bond = 2
            }
        }

        if(g.etat === 'fuite')
        {
            g.attente -= dt
            allure = 4.8 * bond
            capVoulu = Math.atan2(g.fx, g.fz)
            if(g.attente <= 0)
            {
                // un temps d'arrêt, le regard vers la voiture, puis la promenade reprend
                g.etat = 'surpris'
                g.attente = 1.2 + Math.random()
            }
        }
        else if(g.etat === 'surpris')
        {
            const o = obstacles.find((q) => q.voiture)
            if(o)
                capVoulu = Math.atan2(o.x - g.x, o.z - g.z)
            g.attente -= dt
            if(g.attente <= 0)
                this.rejoindre(g)
        }
        else if(g.etat === 'pause')
        {
            if(g.but === null && g.lieu !== null)
                capVoulu = DONNEES.points[g.lieu].cap
            g.attente -= dt
            if(g.attente <= 0 && !reduits)
                this.partir(g)
        }
        else if(g.etat === 'marche')
        {
            let [ x, z ] = g.suite[0]
            if(Math.hypot(x - g.x, z - g.z) < (g.suite.length > 1 ? 0.35 : 0.12))
            {
                g.suite.shift()
                if(!g.suite.length)
                {
                    g.lieu = g.but
                    g.but = null
                    g.etat = 'pause'
                    g.attente = 4 + Math.random() * 9
                }
                else
                    [ x, z ] = g.suite[0]
            }
            if(g.etat === 'marche')
            {
                allure = g.allure
                capVoulu = this.contourner(g, Math.atan2(x - g.x, z - g.z), obstacles, dt)
                if(capVoulu === null)
                {
                    capVoulu = g.cap
                    allure = 0
                }
            }
        }

        // le visiteur à pied est tout près : un regard, un signe de la main
        const visiteur = obstacles.find((o) => o.visiteur)
        if(visiteur && g.etat !== 'fuite')
        {
            const d = Math.hypot(visiteur.x - g.x, visiteur.z - g.z)
            if(d < 3 && t > g.dernierSalut && g.saluer <= 0)
            {
                g.saluer = 1.9
                g.dernierSalut = t + 25 + Math.random() * 15
            }
        }
        if(g.saluer > 0)
        {
            g.saluer -= dt
            if(visiteur && g.etat !== 'fuite')
            {
                allure = 0
                capVoulu = Math.atan2(visiteur.x - g.x, visiteur.z - g.z)
            }
        }
        const signe = g.saluer > 0.35 && g.etat !== 'fuite' ? 1 : 0
        g.salut += (signe - g.salut) * Math.min(1, dt * 9)

        // on tourne, puis on avance dans la direction du regard
        const ecart = ecartAngle(capVoulu, g.cap)
        g.cap += ecart * Math.min(1, dt * (g.etat === 'fuite' ? 14 : 6))
        g.vitesse += (allure * (g.etat === 'fuite' ? 1 : Math.max(0.15, Math.cos(ecart))) - g.vitesse) * Math.min(1, dt * (g.etat === 'fuite' ? 14 : 8))
        if(g.vitesse > 0.01)
        {
            const cap = g.etat === 'fuite' ? capVoulu : g.cap
            const nx = g.x + Math.sin(cap) * g.vitesse * dt, nz = g.z + Math.cos(cap) * g.vitesse * dt
            // sorti de la surface libre (bousculé) : on peut toujours y revenir
            if(libre(nx, nz) || !libre(g.x, g.z))
            {
                g.x = nx
                g.z = nz
            }
            else if(libre(nx, g.z))
                g.x = nx
            else if(libre(g.x, nz))
                g.z = nz
            g.phase = (g.phase + g.vitesse * dt * (g.etat === 'fuite' ? 4.2 : 7.2)) % (Math.PI * 2)
        }
        else
            g.phase *= 1 - Math.min(1, dt * 6)
    }

    /** la direction voulue, déviée si quelqu'un ou une voiture est devant ; null s'il vaut mieux attendre */
    contourner(g, cap, obstacles, dt)
    {
        const gene = (a) =>
        {
            const sx = Math.sin(a), cz = Math.cos(a)
            let pire = 0
            const voir = (x, z, rayon) =>
            {
                const dx = x - g.x, dz = z - g.z
                const devant = dx * sx + dz * cz
                const cote = Math.abs(dx * cz - dz * sx)
                if(devant > -0.1 && devant < rayon + 1.1 && cote < rayon)
                    pire = Math.max(pire, (1 - cote / rayon) + (1 - devant / (rayon + 1.1)))
            }
            for(const o of obstacles)
                voir(o.x, o.z, o.rayon)
            for(const o of this.gens)
                if(o !== g)
                    voir(o.x, o.z, 0.5)
            return pire
        }
        if(gene(cap) === 0)
        {
            g.bloque = Math.max(0, g.bloque - dt)
            return cap
        }
        let mieux = null, coutMin = Infinity
        for(const d of [ 0.5, -0.5, 1, -1, 1.5, -1.5 ])
        {
            const a = cap + d
            if(!libre(g.x + Math.sin(a) * 0.6, g.z + Math.cos(a) * 0.6))
                continue
            // on garde le côté choisi : à coût égal, la direction la plus proche du regard
            const cout = gene(a) * 2 + Math.abs(d) * 0.4 + Math.abs(ecartAngle(a, g.cap)) * 0.3
            if(cout < coutMin)
            {
                coutMin = cout
                mieux = a
            }
        }
        g.bloque += dt
        // coincé depuis un moment (une voiture garée sur le chemin) : on va ailleurs
        if(g.bloque > 5)
        {
            g.suite = []
            g.bloque = 0
            this.rejoindre(g)
        }
        return mieux
    }
}

const layoutCentre = { x: G.x0 + G.nx * G.pas / 2, z: G.z0 + G.nz * G.pas / 2 }
