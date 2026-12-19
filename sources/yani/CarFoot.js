import * as THREE from 'three/webgpu'
import { color, float, Fn, mix, uniform, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import { materiauDehors, toile } from './Affiches.js'
import { Sons } from './Sons.js'
import layout from '../../blender/layout.json'
import { anglais, t } from './langue.js'

/**
 * Le Car-Foot, sur l'îlot des sports (blender/terrains.py, zone « carfoot » ; scripts/gen_layout.py, clé carfoot).
 * Un ballon de 2 m qu'on pousse en voiture (ou à pied) dans l'une des deux cages. Un but : confettis, corne,
 * éclair des projecteurs, score au tableau, puis le ballon revient au centre.
 *
 * Le ballon ne sort pas du stade : des parois et un plafond invisibles, qui n'arrêtent que lui, prolongent
 * les vitres vers le haut et ferment les deux entrées (la voiture et le personnage passent). S'il s'échappe
 * quand même (ou tombe à l'eau), il est remis au centre.
 *
 * Ce module crée aussi les deux matériaux du stade nommés dans Blender : verreStade (vitres) et
 * projecteurStade (lampes des mâts : éteintes le jour, blanches la nuit, éclair à chaque but). Il est donc
 * construit avant le chargement du décor (Game.js), et se branche sur sa zone quand elle arrive.
 */

const CF = layout.carfoot
// groupe de collision à part : « ballon seulement »
const GROUPE_BALLON = 0b1000
const HAUT_PAROI = 12
const PLAFOND = 11
const DELAI_REMISE = 2.6
const BUTS_SUCCES = 3
const POLICE = '"Bebas Neue", Impact, sans-serif'
const TEXTE = '"Nunito", "Segoe UI", system-ui, sans-serif'

Sons.recettes.butCarFoot = function(t0)
{
    // corne de stade (deux dents de scie désaccordées) puis trois notes qui montent
    this.note(t0, { type: 'sawtooth', freq: 233, duree: 0.7, niveau: 0.16, attaque: 0.03 })
    this.note(t0, { type: 'sawtooth', freq: 236, duree: 0.7, niveau: 0.12, attaque: 0.03 })
    this.souffle(t0, { filtre: 'bandpass', freq: 1800, fin: 900, q: 0.6, duree: 0.9, niveau: 0.1, attaque: 0.05 })
    ;[ 523, 659, 784, 1047 ].forEach((f, i) =>
        this.note(t0 + 0.42 + i * 0.09, { type: 'triangle', freq: f, duree: 0.3, niveau: 0.14 }))
}
Sons.recettes.remiseCarFoot = function(t0)
{
    this.note(t0, { type: 'sine', freq: 420, fin: 640, duree: 0.14, niveau: 0.16 })
}

export class CarFoot
{
    constructor()
    {
        this.game = Game.getInstance()
        this.pret = false
        this.score = { nord: 0, sud: 0 }
        this.record = Number(localStorage.getItem('yaniCarFootTir')) || 0
        this.total = Number(localStorage.getItem('yaniCarFootButs')) || 0
        this.dernierTir = 0
        this.remiseA = 0          // heure de la remise au centre après un but (0 : pas de but en cours)
        this.messageJusqua = 0
        this.dedans = false
        this.eclair = uniform(0)

        if(!CF)
            return
        this.setMateriaux()
        this.setDom()
        window.addEventListener('yani:contenu', (e) =>
        {
            if(e.detail?.piece === 'carfoot')
                this.remettre(true)
        })
        this.game.ticker.events.on('tick', () => this.update(), 9)
    }

    setMateriaux()
    {
        const game = this.game
        const materials = game.materials

        // vitre : un voile bleuté, qu'on voit à travers
        const verre = new MeshDefaultMaterial({
            colorNode: color('#cfeaf5'),
            alphaNode: float(0.2),
            transparent: true,
            hasWater: false,
            hasCoreShadows: false,
            hasLightBounce: false,
        })
        verre.depthWrite = false
        materials.save('verreStade', verre)

        // lampes des mâts
        const allumage = game.halos?.allumage ?? uniform(0)
        const lampe = new THREE.MeshBasicNodeMaterial()
        lampe.outputNode = Fn(() =>
        {
            const eteinte = color('#aeb6c6')
            // sprint 4 : projecteurs moins éblouissants (1,5 -> 1,05) et éclair du but adouci (2,2 -> 0,6)
            const allumee = color('#fff1d8').mul(1.05)
            const couleur = mix(eteinte, allumee, allumage).add(color('#ffe9c4').mul(this.eclair.mul(0.6))).toVar()
            const sortie = vec4(couleur, 1)
            sortie.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, sortie))
            return sortie
        })()
        lampe.fog = false
        lampe.userData.prevent = true
        materials.save('projecteurStade', lampe)
    }

    setDom()
    {
        this.el = document.createElement('div')
        this.el.className = 'yani-chrono yani-chrono-carfoot'
        this.el.setAttribute('role', 'status')
        this.el.setAttribute('aria-live', 'polite')
        this.el.innerHTML = '<small class="haut"></small><b></b><small class="bas"></small>'
        this.lignes = { haut: this.el.querySelector('.haut'), score: this.el.querySelector('b'), bas: this.el.querySelector('.bas') }
        document.body.append(this.el)

        const style = document.createElement('style')
        style.textContent = `
            .yani-chrono-carfoot b .nord { color: #7cdcff; }
            .yani-chrono-carfoot b .sud { color: #ff7a66; }
            .yani-chrono-carfoot.record b, .yani-chrono-carfoot.record b span { color: #f2cf4a; }
        `
        document.head.append(style)
    }

    /** le décor arrive après nous (World.step) : on attend la zone */
    brancher()
    {
        const zone = this.game.world.batiments?.items.get('carfoot')
        if(!zone)
            return false

        const nom = (o) => o.visual?.object3D?.name ?? ''
        this.ballon = zone.objects.items.find((o) => nom(o).startsWith('ballon') && o.physical)
        if(!this.ballon)
            return true
        this.corps = this.ballon.physical.body
        this.centre = new THREE.Vector3(CF.x, 0, CF.z)
        const p = this.ballon.physical.initialState.position
        this.depart = { x: p.x, y: p.y, z: p.z }

        // le ballon : mêmes collisions qu'un objet, plus les parois qui ne sont que pour lui
        const physics = this.game.physics
        const g = physics.groups
        for(const collider of this.ballon.physical.colliders)
        {
            collider.setCollisionGroups(((g.all | g.object | GROUPE_BALLON) << 16) | (g.all | g.bumper | GROUPE_BALLON))
            collider.setRestitution(0.78)
            collider.setFriction(0.35)
        }
        this.corps.setLinearDamping(0.22)
        this.corps.setAngularDamping(0.5)
        this.corps.enableCcd(true)
        this.setParois()
        this.setTableau(zone)
        this.pret = true
        return true
    }

    /**
     * Parois et plafond invisibles, pour le ballon seulement. Repère : x vers l'est, z vers le sud (jeu).
     * L'octogone du terrain, avec une ouverture de la largeur de la cage à chaque bout (jusqu'à la barre).
     */
    setParois()
    {
        const RAPIER = this.game.RAPIER
        const monde = this.game.physics.world
        const corps = monde.createRigidBody(RAPIER.RigidBodyDesc.fixed().setTranslation(CF.x, 0, CF.z))
        const groupes = (GROUPE_BALLON << 16) | GROUPE_BALLON
        const E = 0.5   // demi-épaisseur : la face intérieure est sur la ligne du mur
        const q = new THREE.Quaternion()
        const mur = (ax, az, bx, bz, bas = 0, haut = HAUT_PAROI) =>
        {
            const dx = bx - ax, dz = bz - az
            const longueur = Math.hypot(dx, dz)
            // normale vers l'extérieur
            let nx = dz / longueur, nz = - dx / longueur
            if(nx * (ax + bx) + nz * (az + bz) < 0)
            {
                nx = - nx
                nz = - nz
            }
            q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.atan2(- dz, dx))
            const desc = RAPIER.ColliderDesc.cuboid(longueur / 2 + 0.3, (haut - bas) / 2, E)
                .setTranslation((ax + bx) / 2 + nx * E, (bas + haut) / 2, (az + bz) / 2 + nz * E)
                .setRotation(q)
                .setCollisionGroups(groupes)
                .setRestitution(0.6)
                .setFriction(0.1)
            monde.createCollider(desc, corps)
        }
        const DX = CF.demiX, DZ = CF.demiZ, K = CF.coin
        const DB = CF.but.largeur / 2
        mur(DX, - (DZ - K), DX, DZ - K)        // est (entrées comprises)
        mur(- DX, - (DZ - K), - DX, DZ - K)    // ouest
        for(const sx of [ - 1, 1 ])
            for(const sz of [ - 1, 1 ])
            {
                mur(sx * DX, sz * (DZ - K), sx * (DX - K), sz * DZ)   // pan coupé
                mur(sx * (DX - K), sz * DZ, sx * DB, sz * DZ)         // de part et d'autre de la cage
            }
        for(const sz of [ - 1, 1 ])
            mur(- DB, sz * DZ, DB, sz * DZ, CF.but.hauteur, HAUT_PAROI)   // au-dessus de la barre
        // plafond
        monde.createCollider(
            RAPIER.ColliderDesc.cuboid(DX + 1, 0.5, DZ + 1).setTranslation(0, PLAFOND + 0.5, 0).setCollisionGroups(groupes).setRestitution(0.4),
            corps
        )
    }

    setTableau(zone)
    {
        const mesh = zone.images?.find((m) => m.name === 'imageScore')
        if(!mesh)
            return
        this.texture = toile(1024, 380, (ctx, w, h) => this.dessiner(ctx, w, h))
        materiauDehors(mesh, this.texture)
    }

    dessiner(ctx, w, h)
    {
        ctx.fillStyle = '#0d1326'
        ctx.fillRect(0, 0, w, h)
        ctx.textAlign = 'center'
        ctx.textBaseline = 'alphabetic'
        // étiquettes des deux cages
        ctx.font = `800 30px ${TEXTE}`
        ctx.fillStyle = '#7cdcff'
        ctx.fillText(anglais ? 'NORTH GOAL' : 'CAGE NORD', w * 0.24, 50)
        ctx.fillStyle = '#ff7a66'
        ctx.fillText(anglais ? 'SOUTH GOAL' : 'CAGE SUD', w * 0.76, 50)
        // score
        ctx.font = `400 230px ${POLICE}`
        ctx.fillStyle = '#7cdcff'
        ctx.fillText(String(this.score.nord), w * 0.24, 262)
        ctx.fillStyle = '#ff7a66'
        ctx.fillText(String(this.score.sud), w * 0.76, 262)
        ctx.fillStyle = '#e8eef9'
        ctx.fillRect(w / 2 - 34, 168, 68, 16)
        // tir le plus fort
        ctx.font = `700 36px ${TEXTE}`
        ctx.fillStyle = this.record ? '#f2cf4a' : '#8f9bb8'
        const tir = this.record
            ? (anglais ? `Hardest shot: ${Math.round(this.record)} km/h` : `Tir le plus fort : ${Math.round(this.record)} km/h`)
            : (anglais ? 'Push the ball into a goal' : 'Pousse le ballon dans une cage')
        ctx.fillText(tir, w / 2, 340)
    }

    // ------------------------------------------------------------------ jeu

    update()
    {
        if(!this.pret)
        {
            // la zone peut arriver tard : on regarde une fois sur trente
            this.essais = (this.essais ?? 0) + 1
            if(this.essais % 30 !== 1 || !this.brancher() || !this.pret)
                return
        }
        const game = this.game
        const maintenant = game.ticker.elapsed
        const dt = game.ticker.delta

        // l'éclair des projecteurs retombe en une seconde
        if(this.eclair.value > 0)
            this.eclair.value = Math.max(0, this.eclair.value - dt * 1.1)

        const joueur = game.pieton?.actif ? game.pieton.position : game.physicalVehicle.position
        const jx = joueur.x - CF.x, jz = joueur.z - CF.z
        const dedans = Math.abs(jx) < CF.demiX + 2 && Math.abs(jz) < CF.demiZ + CF.but.profondeur + 1
        if(dedans !== this.dedans)
        {
            this.dedans = dedans
            if(dedans)
                this.afficher()
        }

        const b = this.corps.translation()
        const x = b.x - CF.x, z = b.z - CF.z

        if(this.remiseA)
        {
            if(maintenant >= this.remiseA)
                this.remettre(false)
        }
        else
        {
            // but : le centre du ballon a passé la ligne de 0,7 m, entre les poteaux, sous la barre
            const profondeur = Math.abs(z) - CF.demiZ
            if(profondeur > 0.7 && Math.abs(x) < CF.but.largeur / 2 && b.y < CF.but.hauteur + 0.6)
                this.but(z < 0 ? 'nord' : 'sud', b)
            // échappé (au-delà des parois, ou sous le sol) : retour au centre
            else if(Math.abs(x) > CF.demiX + 2.5 || Math.abs(z) > CF.demiZ + CF.but.profondeur + 2.5 || b.y < - 1.5)
                this.remettre(false)
        }

        // le joueur est loin et le ballon n'est plus au centre : on range (il dort, ça ne coûte rien)
        if(!dedans && !this.remiseA && Math.hypot(jx, jz) > 70 && Math.hypot(x, z) > 1.5)
            this.remettre(false, true)

        if(this.messageJusqua && maintenant > this.messageJusqua)
        {
            this.messageJusqua = 0
            this.el.classList.remove('record')
            if(this.dedans)
                this.afficher()
        }
        if(!this.dedans && !this.messageJusqua)
            this.el.classList.remove('visible')
    }

    but(cage, b)
    {
        const game = this.game
        const v = this.corps.linvel()
        const tir = Math.hypot(v.x, v.y, v.z) * 3.6
        this.score[cage]++
        this.total++
        localStorage.setItem('yaniCarFootButs', String(this.total))
        this.dernierTir = tir
        const record = tir > this.record + 0.5
        if(record)
        {
            this.record = tir
            localStorage.setItem('yaniCarFootTir', String(Math.round(tir * 10) / 10))
        }
        this.remiseA = game.ticker.elapsed + DELAI_REMISE
        this.eclair.value = 1

        // confettis au-dessus de la cage, corne
        const zCage = CF.z + (cage === 'nord' ? - 1 : 1) * (CF.demiZ - 1)
        // sprint 4 : confettis de papier modélisés dans Blender, couleurs mates (Effets.js) ; repli sur ceux du moteur
        const sol = Math.max(0, (b.y ?? CF.ballon.rayon) - CF.ballon.rayon)
        if(game.effets)
        {
            game.effets.confettis(new THREE.Vector3(CF.x, sol, zCage), 5, 7, 110)
            game.effets.confettis(new THREE.Vector3(b.x, sol, CF.z + (cage === 'nord' ? - 1 : 1) * (CF.demiZ - 6)), 4, 6, 70)
        }
        else
        {
            game.world.confetti?.pop(new THREE.Vector3(CF.x, 0, zCage), 5, 7)
            game.world.confetti?.pop(new THREE.Vector3(b.x, 0, CF.z + (cage === 'nord' ? - 1 : 1) * (CF.demiZ - 6)), 4, 6)
        }
        game.sons?.jouer('butCarFoot')
        game.achievements?.setProgress('carFoot', Math.min(this.total, BUTS_SUCCES))

        this.texture?.userData.redessiner()
        this.afficher(
            t({ fr: 'But !', en: 'Goal!' }),
            record
                ? t({ fr: `Tir record : ${Math.round(tir)} km/h`, en: `Record shot: ${Math.round(tir)} km/h` })
                : t({ fr: `Tir à ${Math.round(tir)} km/h`, en: `Shot at ${Math.round(tir)} km/h` })
        )
        this.el.classList.add('record')
        this.messageJusqua = game.ticker.elapsed + DELAI_REMISE + 0.6
    }

    /** ballon au centre, à l'arrêt. demande : par le point « Remettre le ballon au centre » */
    remettre(demande = false, silence = false)
    {
        if(!this.pret)
            return
        this.remiseA = 0
        const corps = this.corps
        // la voiture est sur le rond central : le ballon se pose devant elle
        const voiture = this.game.physicalVehicle.position
        const cible = { ...this.depart }
        if(Math.hypot(voiture.x - cible.x, voiture.z - cible.z) < 3.2)
            cible.z += voiture.z < cible.z ? 4 : - 4
        corps.setTranslation(cible, true)
        corps.setLinvel({ x: 0, y: 0, z: 0 }, true)
        corps.setAngvel({ x: 0, y: 0, z: 0 }, true)
        if(!silence)
            this.game.sons?.jouer('remiseCarFoot')
        if(demande)
        {
            this.afficher(t({ fr: 'Ballon au centre', en: 'Ball on the centre spot' }))
            this.messageJusqua = this.game.ticker.elapsed + 2
        }
    }

    afficher(haut = null, bas = null)
    {
        const l = this.lignes
        l.haut.textContent = haut ?? 'Car-Foot'
        l.score.innerHTML = `<span class="nord">${this.score.nord}</span> – <span class="sud">${this.score.sud}</span>`
        l.bas.textContent = bas ?? (this.record
            ? t({ fr: `Tir le plus fort : ${Math.round(this.record)} km/h`, en: `Hardest shot: ${Math.round(this.record)} km/h` })
            : t({ fr: 'Pousse le ballon dans une cage', en: 'Push the ball into a goal' }))
        this.el.classList.add('visible')
    }
}
