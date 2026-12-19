import * as THREE from 'three/webgpu'
import { color, float, Fn, instancedBufferAttribute, instancedDynamicBufferAttribute, uniform, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { Player } from '../Game/Player.js'
import { t } from './langue.js'
import { rayonRivage } from './rivage.js'
import { biomeEn } from './zonesBiomes.js'

/**
 * Le plaisir de conduire (plan directeur, page 6, « Améliorations directes » et interaction 4) :
 *
 * - Drift : C, ou Shift en virage, fait décrocher l'arrière (PhysicsVehicle lit `derive`, de 0 à 1). Traces de
 *   pneus au sol, fumée, étincelles bleues puis orange quand la charge monte ; au relâchement, mini-turbo.
 * - Juice : champ de vision un peu plus large au turbo, secousse et micro-pause (25 ms) sur les gros chocs.
 *   Le réglage « Mouvements réduits » (Options, ou la préférence du système) coupe secousse, champ et pause.
 * - Klaxon à onde de choc : un anneau doré de 8 m qui fait sauter les dégommables (Degommables.js).
 *   Un événement `yani:klaxon` (detail : { x, z }) est envoyé sur window pour les autres modules.
 * - Particules selon le sol : sable près du rivage, gerbes d'eau dans les gués, feuilles rousses (campus d'automne)
 *   et pétales (sakura) selon biomeEn() de zonesBiomes.js.
 */

const DERIVE_VITESSE_MIN = 3
const CHARGE_BLEUE = 0.7
const CHARGE_ORANGE = 1.6
const ONDE_RAYON = 8

const HAUT = new THREE.Vector3(0, 1, 0)
const TMP = new THREE.Vector3()
const TMP2 = new THREE.Vector3()
const M = new THREE.Matrix4()
const Q = new THREE.Quaternion()
const S = new THREE.Vector3()

function lireReduits()
{
    try
    {
        const v = localStorage.getItem('yaniMouvementsReduits')
        if(v !== null)
            return v === '1'
    }
    catch(e) {}
    return matchMedia('(prefers-reduced-motion: reduce)').matches
}

export class Conduite
{
    constructor()
    {
        this.game = Game.getInstance()
        this.reduits = lireReduits()

        this.derive = { actif: false, force: 0, charge: 0, palier: 0, parShift: false }
        this.turbo = { jusqua: 0, palier: 0 }
        this.crissement = 0
        this.secousse = { force: 0, jusqua: 0 }
        this.pause = { jusqua: 0 }
        this.fov = { bonus: 0, base: null, applique: null }
        this.klaxonDepuis = 0

        this.setEntrees()
        this.setOption()
        this.setTraces()
        this.setParticules()
        this.setAnneaux()

        this.game.ticker.events.on('tick', () => this.avantPhysique(), 1)
        this.game.ticker.events.on('tick', () => this.apresPhysique(), 6)
        this.game.ticker.events.on('tick', () => this.camera(), 7)
    }

    // ------------------------------------------------------------------ entrées et réglage

    setEntrees()
    {
        this.game.inputs.addActions([
            { name: 'drift', categories: [ 'wandering', 'racing' ], keys: [ 'Keyboard.KeyC' ] },
        ])

        this.game.inputs.events.on('honk', (action) =>
        {
            if(action.active)
                this.klaxon()
        })
    }

    setOption()
    {
        const element = document.querySelector('.js-mouvements')
        if(!element)
            return
        const texte = element.querySelector('span')
        const appliquer = () =>
        {
            texte.textContent = this.reduits ? t({ fr: 'Oui', en: 'On' }) : t({ fr: 'Non', en: 'Off' })
            element.setAttribute('aria-pressed', String(this.reduits))
        }
        appliquer()
        element.addEventListener('click', () =>
        {
            this.reduits = !this.reduits
            try
            {
                localStorage.setItem('yaniMouvementsReduits', this.reduits ? '1' : '0')
            }
            catch(e) {}
            appliquer()
        })
    }

    enVoiture()
    {
        const g = this.game
        return !g.pieton?.actif && !g.salle?.batiment && g.player.state === Player.STATE_DEFAULT
    }

    // ------------------------------------------------------------------ avant la physique : drift et turbo

    avantPhysique()
    {
        const g = this.game
        const vehicule = g.physicalVehicle
        const joueur = g.player
        const dt = g.ticker.delta

        // pilote automatique : il prend les commandes, ou les rend si le joueur en touche une
        g.autopilote?.avantPhysique()

        // micro-pause sur un gros choc : la simulation avance presque à l'arrêt pendant 25 ms
        if(performance.now() < this.pause.jusqua)
            g.ticker.deltaScaled = g.ticker.delta * 0.06

        const enVoiture = this.enVoiture()
        const d = this.derive
        const touche = g.inputs.actions.get('drift')?.active
        const shift = g.inputs.actions.get('boost')?.active
        const auSol = vehicule.wheels.inContactCount >= 2
        const vitesse = vehicule.xzSpeed ?? 0

        // démarrer : C, ou Shift avec le volant tourné, en avançant assez vite
        if(!d.actif && enVoiture && auSol && vitesse > DERIVE_VITESSE_MIN && vehicule.goingForward && Math.abs(joueur.steering) > 0.4 && (touche || shift))
        {
            d.actif = true
            d.parShift = !touche
            d.charge = 0
            d.palier = 0
            d.vitesseEntree = vitesse
        }
        // tenir tant que la touche reste enfoncée et qu'on roule
        if(d.actif && (!enVoiture || vitesse < DERIVE_VITESSE_MIN * 0.6 || !(touche || shift)))
            this.finirDerive(enVoiture)

        d.force += ((d.actif ? 1 : 0) - d.force) * Math.min(1, dt * (d.actif ? 9 : 5))
        if(!d.actif && d.force < 0.01)
            d.force = 0
        vehicule.derive = d.force

        if(d.actif)
        {
            // l'arrière glisse : on aide la rotation, le volant dose l'angle (contre-braquer le réduit)
            const corps = vehicule.chassis.physical.body
            const w = corps.angvel()
            // le nez vise la trajectoire décalée de 20 à 35° vers l'intérieur du virage : on dérape franchement
            // sans partir en toupie (contre-braquer réduit l'angle)
            const lv0 = corps.linvel()
            const capVitesse = Math.atan2(-lv0.z, lv0.x)
            const capNez = Math.atan2(-vehicule.forward.z, vehicule.forward.x)
            const voulu = capVitesse + joueur.steering * THREE.MathUtils.degToRad(20 + 15 * Math.abs(joueur.steering))
            const ecart = Math.atan2(Math.sin(voulu - capNez), Math.cos(voulu - capNez))
            const cible = Math.max(-2.2, Math.min(2.2, ecart * 3.2))
            const k = Math.min(1, dt * 8) * d.force
            corps.setAngvel({ x: w.x, y: w.y + (cible - w.y) * k, z: w.z }, true)

            // la glisse freine beaucoup : on garde l'élan (80 % de la vitesse d'entrée), comme dans un jeu de course
            const lv = corps.linvel()
            const h = Math.hypot(lv.x, lv.z)
            const minimum = d.vitesseEntree * 0.8 * (joueur.accelerating > 0 ? 1 : 0.6)
            if(h > 0.5 && h < minimum)
            {
                const f = 1 + (minimum / h - 1) * Math.min(1, dt * 6) * d.force
                corps.setLinvel({ x: lv.x * f, y: lv.y, z: lv.z * f }, true)
            }

            // un drift lancé à la touche Shift n'est pas un turbo : il sert de geste de drift
            if(d.parShift)
                joueur.boosting = 0

            // charge du mini-turbo, seulement en vraie glissade
            if(this.glisse(vehicule) > 10 && auSol)
            {
                d.charge += dt
                const palier = d.charge > CHARGE_ORANGE ? 2 : d.charge > CHARGE_BLEUE ? 1 : 0
                if(palier > d.palier)
                {
                    d.palier = palier
                    g.sons?.jouer('chargeTurbo', palier)
                }
            }
        }

        // mini-turbo en cours : turbo visuel et vitesse de pointe relevée
        if(performance.now() < this.turbo.jusqua && enVoiture)
            joueur.boosting = 1

        this.crissement = enVoiture && auSol && d.force > 0.02 ? Math.min(1, d.force * Math.min(1, vitesse / 6) * (0.4 + Math.min(1, this.glisse(vehicule) / 30) * 0.6)) : 0
    }

    finirDerive(enVoiture)
    {
        const d = this.derive
        d.actif = false
        if(enVoiture && d.palier > 0)
            this.lancerTurbo(d.palier)
        d.charge = 0
        d.palier = 0
    }

    lancerTurbo(palier)
    {
        const vehicule = this.game.physicalVehicle
        const corps = vehicule.chassis.physical.body
        const dv = palier === 2 ? 4.2 : 2.6
        const masse = corps.mass()
        TMP.copy(vehicule.forward).setY(0).normalize().multiplyScalar(dv * masse)
        corps.applyImpulse({ x: TMP.x, y: 0, z: TMP.z }, true)
        this.turbo.jusqua = performance.now() + (palier === 2 ? 1000 : 650)
        this.turbo.palier = palier
        this.game.sons?.jouer('turbo', palier)
        this.fov.bonus = Math.max(this.fov.bonus, 1)
    }

    /** angle (degrés) entre le nez de la voiture et sa trajectoire, dans le plan */
    glisse(vehicule)
    {
        const v = vehicule.velocity
        const f = vehicule.forward
        const n = Math.hypot(v.x, v.z)
        if(n < 1e-4 || (vehicule.xzSpeed ?? 0) < 1.5)
            return 0
        const c = (f.x * v.x + f.z * v.z) / (Math.hypot(f.x, f.z) * n)
        return Math.acos(Math.min(1, Math.abs(c))) * 180 / Math.PI
    }

    // ------------------------------------------------------------------ après la physique : chocs, traces, particules

    apresPhysique()
    {
        const g = this.game
        const vehicule = g.physicalVehicle
        const dt = g.ticker.delta
        const enVoiture = this.enVoiture()

        // gros choc : une forte perte de vitesse d'une image à l'autre (un saut de position n'en est pas un)
        const vitesse = enVoiture ? vehicule.xzSpeed : 0
        if(enVoiture && this.vitessePrecedente !== undefined && this.positionPrecedente)
        {
            const perte = this.vitessePrecedente - vitesse
            const saut = Math.hypot(vehicule.position.x - this.positionPrecedente.x, vehicule.position.z - this.positionPrecedente.z)
            if(perte > 4.5 && saut < 2)
                this.choc(Math.min(1, (perte - 4.5) / 8 + 0.3))
        }
        this.vitessePrecedente = enVoiture ? vitesse : undefined
        this.positionPrecedente = enVoiture ? { x: vehicule.position.x, z: vehicule.position.z } : null

        // traces et particules des roues arrière
        const d = this.derive
        const glisse = enVoiture ? this.glisse(vehicule) : 0
        const marque = enVoiture && (d.force > 0.35 || (glisse > 22 && vitesse > 4) || (g.player.braking && vitesse > 5))
        for(let i = 0; i < 4; i++)
        {
            const roue = vehicule.wheels.items[i]
            const trace = this.traces.roues[i]
            if(i < 2 || !roue.inContact || !roue.contactPoint || !marque)
            {
                trace.dernier = null
            }
            else
            {
                TMP.copy(roue.contactPoint)
                if(trace.dernier && trace.dernier.distanceTo(TMP) > 0.22)
                {
                    if(trace.dernier.distanceTo(TMP) < 2)
                        this.ajouterTrace(trace.dernier, TMP)
                    trace.dernier.copy(TMP)
                }
                else if(!trace.dernier)
                    trace.dernier = TMP.clone()

                // fumée, et étincelles quand la charge du mini-turbo monte
                if(d.force > 0.35)
                {
                    if(Math.random() < dt * 26)
                        this.emettre('fumee', TMP)
                    if(d.palier > 0 && Math.random() < dt * 40)
                        this.emettre(d.palier === 2 ? 'orange' : 'bleue', TMP)
                }
            }

            // sol : sable sur les plages, eau dans les gués
            if(i === 0 && (this.biomeA ?? 0) < this.game.ticker.elapsed)
            {
                this.biomeA = this.game.ticker.elapsed + 0.25
                const v = this.game.physicalVehicle.position
                const biome = biomeEn(v.x, v.z)
                this.feuillage = biome === 'automne' ? 'feuille' : biome === 'sakura' ? 'petale' : null
            }
            if(enVoiture && roue.inContact && roue.contactPoint && vitesse > 3.5 && Math.random() < dt * 18 * Math.min(1, vitesse / 8))
            {
                const p = roue.contactPoint
                if(p.y < this.game.water.surfaceElevation + 0.18)
                    this.emettre('eau', p)
                else if(p.y < 0.5 && rayonRivage(p.x, p.z) > 0.94)
                    this.emettre('sable', p)
                // feuilles rousses du campus d'automne, pétales des cerisiers (biome lu 4 fois par seconde)
                else if(this.feuillage && Math.random() < 0.45)
                    this.emettre(this.feuillage, p)
            }
        }

        this.majTraces()
        this.majParticules(dt)
        this.majAnneaux(dt)
    }

    choc(force)
    {
        if(this.reduits)
            return
        const maintenant = performance.now()
        this.secousse.force = Math.max(this.secousse.force, force)
        this.secousse.jusqua = maintenant + 220 + force * 180
        if(force > 0.35 && maintenant > (this.pause.depuis ?? 0))
        {
            this.pause.jusqua = maintenant + 25
            this.pause.depuis = maintenant + 600
        }
    }

    // ------------------------------------------------------------------ caméra : champ au turbo, secousse

    camera()
    {
        const g = this.game
        const camera = g.view.camera
        const dt = g.ticker.delta

        // le champ de base change au redimensionnement (View.resize) : on le relit quand il n'est plus le nôtre
        if(this.fov.applique === null || camera.fov !== this.fov.applique)
            this.fov.base = camera.fov

        const turbo = this.enVoiture() && g.player.boosting && g.player.accelerating > 0 && g.physicalVehicle.goingForward
        const cible = this.reduits ? 0 : (turbo || performance.now() < this.turbo.jusqua ? 1 : 0)
        this.fov.bonus += (cible - this.fov.bonus) * Math.min(1, dt * (cible > this.fov.bonus ? 4 : 2.5))
        if(this.reduits)
            this.fov.bonus = 0
        const fov = this.fov.base + this.fov.bonus * 5
        if(Math.abs(camera.fov - fov) > 1e-4)
        {
            camera.fov = fov
            camera.updateProjectionMatrix()
        }
        this.fov.applique = camera.fov

        // secousse : quelques centimètres, vite amortie
        const maintenant = performance.now()
        if(!this.reduits && maintenant < this.secousse.jusqua)
        {
            const reste = (this.secousse.jusqua - maintenant) / 400
            const a = this.secousse.force * Math.min(1, reste) * 0.18
            camera.position.x += (Math.random() - 0.5) * a
            camera.position.y += (Math.random() - 0.5) * a
            camera.position.z += (Math.random() - 0.5) * a
            camera.updateMatrixWorld()
        }
        else
            this.secousse.force = 0
    }

    // ------------------------------------------------------------------ klaxon à onde de choc

    klaxon()
    {
        const g = this.game
        if(!this.enVoiture())
            return
        const maintenant = performance.now()
        if(maintenant < this.klaxonDepuis)
            return
        this.klaxonDepuis = maintenant + 700
        const p = g.physicalVehicle.position
        this.lancerAnneau(p)
        const touches = g.degommables?.onde(p, ONDE_RAYON, 1) ?? 0
        g.sons?.jouer('onde', Math.min(1, 0.4 + touches * 0.1))
        window.dispatchEvent(new CustomEvent('yani:klaxon', { detail: { x: p.x, z: p.z } }))
    }

    setAnneaux()
    {
        const geometrie = new THREE.RingGeometry(0.9, 1, 64, 1)
        geometrie.rotateX(-Math.PI / 2)
        this.anneaux = []
        for(let i = 0; i < 3; i++)
        {
            const opacite = uniform(0)
            const materiau = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide })
            materiau.outputNode = vec4(color('#ffc861').mul(2.2), opacite)
            materiau.fog = false
            const mesh = new THREE.Mesh(geometrie, materiau)
            mesh.visible = false
            mesh.frustumCulled = false
            mesh.renderOrder = 2
            this.game.scene.add(mesh)
            this.anneaux.push({ mesh, opacite, t: 1 })
        }
    }

    lancerAnneau(position)
    {
        const anneau = this.anneaux.reduce((a, b) => (a.t > b.t ? a : b))
        anneau.t = 0
        anneau.mesh.position.set(position.x, position.y - 0.75, position.z)
        anneau.mesh.visible = true
    }

    majAnneaux(dt)
    {
        for(const a of this.anneaux)
        {
            if(a.t >= 1)
                continue
            a.t = Math.min(1, a.t + dt / 0.55)
            const e = 1 - Math.pow(1 - a.t, 3)
            a.mesh.scale.setScalar(0.5 + e * (ONDE_RAYON - 0.5))
            a.opacite.value = (1 - a.t) * 0.9
            if(a.t >= 1)
                a.mesh.visible = false
        }
    }

    // ------------------------------------------------------------------ traces de pneus

    setTraces()
    {
        const N = this.tracesN = 600
        const geometrie = new THREE.PlaneGeometry(1, 1)
        geometrie.rotateX(-Math.PI / 2)
        this.tracesNaissance = new THREE.InstancedBufferAttribute(new Float32Array(N).fill(-1000), 1)
        this.tracesNaissance.setUsage(THREE.DynamicDrawUsage)
        this.tracesTemps = uniform(0)
        const naissance = instancedBufferAttribute(this.tracesNaissance)
        const materiau = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false })
        materiau.polygonOffset = true
        materiau.polygonOffsetFactor = -2
        materiau.polygonOffsetUnits = -2
        materiau.outputNode = Fn(() =>
        {
            const age = this.tracesTemps.sub(naissance)
            const alpha = float(1).sub(age.div(9)).clamp(0, 1).mul(0.42)
            return vec4(color('#1c1a1f'), alpha)
        })()
        const mesh = new THREE.InstancedMesh(geometrie, materiau, N)
        mesh.frustumCulled = false
        mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
        M.makeScale(0, 0, 0)
        for(let i = 0; i < N; i++)
            mesh.setMatrixAt(i, M)
        this.game.scene.add(mesh)
        this.traces = { mesh, index: 0, sale: false, roues: [ {}, {}, {}, {} ].map(() => ({ dernier: null })) }
    }

    ajouterTrace(a, b)
    {
        const tr = this.traces
        const i = tr.index
        tr.index = (i + 1) % this.tracesN
        TMP2.addVectors(a, b).multiplyScalar(0.5)
        TMP2.y += 0.03
        const longueur = a.distanceTo(b) + 0.05
        Q.setFromAxisAngle(HAUT, Math.atan2(-(b.z - a.z), b.x - a.x))
        S.set(longueur, 1, 0.26)
        M.compose(TMP2, Q, S)
        tr.mesh.setMatrixAt(i, M)
        this.tracesNaissance.array[i] = this.game.ticker.elapsed
        tr.sale = true
    }

    majTraces()
    {
        this.tracesTemps.value = this.game.ticker.elapsed
        if(!this.traces.sale)
            return
        this.traces.sale = false
        this.traces.mesh.instanceMatrix.needsUpdate = true
        this.tracesNaissance.needsUpdate = true
    }

    // ------------------------------------------------------------------ particules

    setParticules()
    {
        const N = this.particulesN = 220
        const geometrie = new THREE.IcosahedronGeometry(1, 0)
        this.particulesCouleur = new THREE.InstancedBufferAttribute(new Float32Array(N * 4), 4)
        this.particulesCouleur.setUsage(THREE.DynamicDrawUsage)
        const teinte = instancedDynamicBufferAttribute(this.particulesCouleur)
        const materiau = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false })
        materiau.outputNode = teinte
        const mesh = new THREE.InstancedMesh(geometrie, materiau, N)
        mesh.frustumCulled = false
        mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
        this.game.scene.add(mesh)
        this.particules = { mesh, liste: [], index: 0 }
        for(let i = 0; i < N; i++)
            this.particules.liste.push({ vie: 0, duree: 1, p: new THREE.Vector3(), v: new THREE.Vector3(), taille: [ 0, 0 ], couleur: [ 1, 1, 1, 1 ], gravite: 0 })
        M.makeScale(0, 0, 0)
        for(let i = 0; i < N; i++)
            mesh.setMatrixAt(i, M)
    }

    static SORTES = {
        fumee: { duree: [ 0.7, 1.1 ], taille: [ 0.16, 0.75 ], couleur: [ 0.86, 0.86, 0.88, 0.32 ], vitesse: [ 0.6, 0.9, 0.6 ], gravite: -0.6 },
        bleue: { duree: [ 0.2, 0.35 ], taille: [ 0.06, 0.02 ], couleur: [ 0.35, 0.75, 2.6, 1 ], vitesse: [ 2.4, 2.2, 2.4 ], gravite: 9 },
        orange: { duree: [ 0.2, 0.38 ], taille: [ 0.07, 0.02 ], couleur: [ 2.8, 1.2, 0.25, 1 ], vitesse: [ 2.8, 2.6, 2.8 ], gravite: 9 },
        sable: { duree: [ 0.4, 0.6 ], taille: [ 0.09, 0.04 ], couleur: [ 0.82, 0.68, 0.45, 0.9 ], vitesse: [ 1.2, 2.2, 1.2 ], gravite: 9 },
        eau: { duree: [ 0.45, 0.7 ], taille: [ 0.11, 0.05 ], couleur: [ 0.8, 0.93, 1.0, 0.75 ], vitesse: [ 1.4, 3.2, 1.4 ], gravite: 9 },
        feuille: { duree: [ 0.9, 1.4 ], taille: [ 0.11, 0.08 ], couleur: [ 0.86, 0.42, 0.1, 0.95 ], vitesse: [ 1.8, 2.6, 1.8 ], gravite: 2.4 },
        petale: { duree: [ 1.0, 1.5 ], taille: [ 0.09, 0.07 ], couleur: [ 1.0, 0.68, 0.8, 0.95 ], vitesse: [ 1.6, 2.4, 1.6 ], gravite: 1.8 },
    }

    emettre(sorte, position)
    {
        const s = Conduite.SORTES[sorte]
        const pa = this.particules
        const p = pa.liste[pa.index]
        pa.index = (pa.index + 1) % this.particulesN
        p.duree = s.duree[0] + Math.random() * (s.duree[1] - s.duree[0])
        p.vie = p.duree
        p.p.set(position.x, position.y + 0.08, position.z)
        // un peu vers l'arrière de la voiture et vers le haut
        const f = this.game.physicalVehicle.forward
        p.v.set(
            (Math.random() - 0.5) * s.vitesse[0] - f.x * s.vitesse[0] * 0.4,
            Math.random() * s.vitesse[1],
            (Math.random() - 0.5) * s.vitesse[2] - f.z * s.vitesse[2] * 0.4
        )
        p.taille[0] = s.taille[0]
        p.taille[1] = s.taille[1]
        p.couleur = s.couleur
        p.gravite = s.gravite
        pa.actives = true
    }

    majParticules(dt)
    {
        const pa = this.particules
        if(!pa.actives)
            return
        const tableau = this.particulesCouleur.array
        let vivantes = 0
        for(let i = 0; i < this.particulesN; i++)
        {
            const p = pa.liste[i]
            if(p.vie <= 0)
            {
                if(tableau[i * 4 + 3] !== 0)
                {
                    tableau[i * 4 + 3] = 0
                    M.makeScale(0, 0, 0)
                    pa.mesh.setMatrixAt(i, M)
                }
                continue
            }
            vivantes++
            p.vie -= dt
            const k = 1 - Math.max(0, p.vie) / p.duree
            p.v.y -= p.gravite * dt
            p.p.addScaledVector(p.v, dt)
            const taille = p.taille[0] + (p.taille[1] - p.taille[0]) * k
            M.makeScale(taille, taille, taille).setPosition(p.p)
            pa.mesh.setMatrixAt(i, M)
            tableau[i * 4] = p.couleur[0]
            tableau[i * 4 + 1] = p.couleur[1]
            tableau[i * 4 + 2] = p.couleur[2]
            tableau[i * 4 + 3] = p.couleur[3] * (1 - k * k)
        }
        pa.mesh.instanceMatrix.needsUpdate = true
        this.particulesCouleur.needsUpdate = true
        if(!vivantes)
            pa.actives = false
    }
}
