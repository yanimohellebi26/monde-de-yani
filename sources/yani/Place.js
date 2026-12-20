import * as THREE from 'three/webgpu'
import { attribute, cameraPosition, dot, float, floor, fract, Fn, fwidth, length, max, min, mix, normalWorld, positionWorld, sin, smoothstep, texture, uniform, uv, vec2, vec3, vec4 } from 'three/tsl'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import { Sons } from './Sons.js'
import { references } from './placements.js'
import layout from '../../blender/layout.json'

/**
 * La place centrale, en vie (sprint 6, « place »). Le décor lui-même est modélisé dans blender/place.py ;
 * ici, ce qui ne se fait pas dans Blender :
 *
 * - Le sol. L'esplanade est une stabilisé ocre, comme le gravier rouge de Bellecour : des grains, des taches
 *   plus claires ou plus foncées, une piste tassée là où passent les voitures (autour de la rosace, de l'arche
 *   au CV, à la sortie du paddock) et un peu de poussière le long des bordures. Les pavés de la promenade
 *   prennent un grain de pierre. Tout est calculé dans le matériau du sol (positions du monde) : aucune image.
 *   Le grain s'efface quand il devient plus fin qu'un pixel, sinon il scintillerait en roulant.
 * - Des pigeons. Quatre petits groupes picorent sur la place ; à pied ou en voiture, quand on passe trop
 *   près, ils s'envolent dans un battement d'ailes (bruit synthétisé, sons de Sons.js) et reviennent se
 *   poser une vingtaine de secondes plus tard, si on s'est éloigné.
 * - Des feuilles de platane qui tombent de temps en temps quand on est sur la place (Effets.js).
 * - La nuit, les six projecteurs du panneau du CV dessinent un faisceau de lumière chaude sur l'affiche : un
 *   cône très léger, additif, plus clair au cœur qu'aux bords, qui ne dépasse jamais le seuil du bloom.
 *
 * « Mouvements réduits » : les pigeons restent posés et ne s'envolent plus, aucune feuille ne tombe.
 */

const P = layout.place
const X0 = P.x - P.demiX, X1 = P.x + P.demiX
const Z0 = P.z - P.demiZ, Z1 = P.z + P.demiZ
const BORD = P.bordure

// groupes de pigeons : centre (x, z), nombre. Là où l'on passe sans écraser personne.
const GROUPES = [
    { x: 14.2, z: 4.6, n: 5 },     // à la sortie du paddock : le premier envol du visiteur
    { x: -7.6, z: 2.0, n: 4 },     // près de la terrasse du café
    { x: 2.0, z: 14.6, n: 3 },     // devant l'arche
    { x: -11.0, z: 15.2, n: 3 },   // coin sud-ouest, sous les platanes
]
const PEUR_PIETON = 3.2
const PEUR_VOITURE = 6.5
const RETOUR = [ 16, 26 ]        // secondes avant de revenir
const COULEURS_FEUILLES = [ '#9c8b3a', '#b5803a', '#8a7a33', '#a8642f' ]

// ------------------------------------------------------------------ bruit dans le matériau

const hash2 = Fn(([ p ]) => fract(sin(dot(p, vec2(127.1, 311.7))).mul(43758.5453)))

/** bruit de valeur, lissé, entre 0 et 1 */
const bruit = Fn(([ p ]) =>
{
    const i = floor(p)
    const f = fract(p)
    const u = f.mul(f).mul(f.mul(-2).add(3))
    const a = hash2(i)
    const b = hash2(i.add(vec2(1, 0)))
    const c = hash2(i.add(vec2(0, 1)))
    const d = hash2(i.add(vec2(1, 1)))
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y)
})

/** 1 dans une bande de largeur l autour d'un segment (a, b), adouci sur 1,5 m */
const bande = Fn(([ p, a, b, l ]) =>
{
    const pa = p.sub(a)
    const ba = b.sub(a)
    const h = dot(pa, ba).div(dot(ba, ba)).clamp(0, 1)
    const d = length(pa.sub(ba.mul(h)))
    return smoothstep(l.add(1.5), l, d)
})

export class Place
{
    constructor()
    {
        this.game = Game.getInstance()
        this.temps = 0

        this.setSol()
        this.setPigeons()
        this.setFeuilles()
        this.setFaisceaux()

        this.game.ticker.events.on('tick', () => this.update(), 11)
    }

    get reduits()
    {
        return !!this.game.conduite?.reduits
    }

    /** position du joueur (piéton ou voiture) et vitesse horizontale */
    joueur()
    {
        const pieton = this.game.pieton
        if(pieton?.actif)
            return { p: pieton.position, v: Math.hypot(pieton.vitesse?.x ?? 0, pieton.vitesse?.z ?? 0), voiture: false }
        const v = this.game.physicalVehicle
        return { p: v.position, v: v.xzSpeed ?? 0, voiture: true }
    }

    // ------------------------------------------------------------------ sol

    setSol()
    {
        let sol = null
        this.game.scene.traverse((o) => { if(o.isMesh && o.name === 'placePlat') sol = o })
        if(!sol)
        {
            console.warn('Place > sol de la place introuvable')
            return
        }
        const palette = this.game.resources.yaniPaletteTexture
        const couleur = Fn(() =>
        {
            const base = texture(palette, uv()).rgb.toVar()
            const p = positionWorld.xz
            // ocre (le stabilisé) : rouge nettement au-dessus du bleu ; le reste (pavés, pierre, lignes) est gris ou blanc
            const ocre = smoothstep(0.28, 0.4, base.r.sub(base.b))

            // grain : il s'efface quand un grain fait moins d'un pixel et demi
            const finesse = fwidth(p.x).add(fwidth(p.y))
            const net = smoothstep(0.09, 0.03, finesse)          // grains de 6 cm
            const netLarge = smoothstep(0.25, 0.1, finesse)     // taches de 30 cm
            const g1 = bruit(p.mul(17))
            const g2 = bruit(p.mul(37).add(vec2(13.1, 7.7)))
            const clairs = smoothstep(0.66, 0.86, g1).mul(net)
            const sombres = smoothstep(0.72, 0.9, g2).mul(net)
            const moyen = bruit(p.mul(3.1)).sub(0.5).mul(netLarge)
            const large = bruit(p.mul(0.33).add(vec2(3.7, 1.3))).sub(0.5)

            // usure : piste tassée (plus claire, plus lisse) là où passent les voitures
            const anneau = smoothstep(2.2, 0.6, length(p.sub(vec2(4.0, 8.6))).sub(5.6).abs())
            const axe = bande(p, vec2(4.0, 16.5), vec2(4.0, 0.0), float(1.6))
            const sortie = bande(p, vec2(15.0, 7.5), vec2(15.0, 0.0), float(3.4))
            const piste = max(anneau, max(axe, sortie)).mul(bruit(p.mul(0.9)).mul(0.5).add(0.5))
            // poussière contre les bordures de la promenade
            const dx = min(p.x.sub(X0 + BORD), p.x.negate().add(X1 - BORD))
            const dz = p.y.negate().add(Z1 - BORD)
            const bordure = smoothstep(0.9, 0.0, min(dx, dz)).mul(0.6)

            const lum = large.mul(0.1).add(moyen.mul(0.1)).add(clairs.mul(0.16)).sub(sombres.mul(0.2))
                .mul(piste.mul(-0.45).add(1))
                .add(piste.mul(0.07)).sub(bordure.mul(0.08))
            // les taches larges tirent un peu vers le jaune (sable) ou vers le rouge (brique pilée)
            const teinte = vec3(1.0, large.mul(0.12).add(1), large.mul(0.2).add(1))
            const ocreFinal = base.mul(teinte).mul(lum.add(1))

            // pavés et pierres : un grain de pierre discret
            const pierre = base.mul(bruit(p.mul(23)).sub(0.5).mul(net).mul(0.12).add(bruit(p.mul(4)).sub(0.5).mul(0.06)).add(1))
            return mix(pierre, ocreFinal, ocre)
        })()
        const materiau = new MeshDefaultMaterial({ colorNode: couleur })
        materiau.name = 'solPlace'
        sol.material = materiau
        this.sol = sol
    }

    // ------------------------------------------------------------------ pigeons

    geometriePigeon()
    {
        const morceaux = []
        const piece = (g, couleur, x, y, z, sx = 1, sy = 1, sz = 1, rx = 0) =>
        {
            g.scale(sx, sy, sz)
            g.rotateX(rx)
            g.translate(x, y, z)
            const c = new THREE.Color(couleur)
            const n = g.attributes.position.count
            const tab = new Float32Array(n * 3)
            for(let i = 0; i < n; i++)
                tab.set([ c.r, c.g, c.b ], i * 3)
            g.setAttribute('color', new THREE.BufferAttribute(tab, 3))
            for(const nom of Object.keys(g.attributes))
                if(nom !== 'position' && nom !== 'normal' && nom !== 'color')
                    g.deleteAttribute(nom)
            morceaux.push(g.index ? g.toNonIndexed() : g)
        }
        // le pigeon regarde +z ; pieds en y = 0
        piece(new THREE.SphereGeometry(0.1, 7, 5), '#9aa1ad', 0, 0.16, -0.01, 0.78, 0.8, 1.45)          // corps
        piece(new THREE.SphereGeometry(0.1, 6, 4), '#6f7787', 0, 0.185, -0.03, 0.82, 0.45, 1.25)        // ailes repliées
        piece(new THREE.SphereGeometry(0.06, 6, 4), '#5f7a72', 0, 0.225, 0.08, 1, 1, 1)                 // cou irisé
        piece(new THREE.SphereGeometry(0.048, 6, 4), '#8d94a3', 0, 0.27, 0.115, 1, 1, 1.1)              // tête
        piece(new THREE.ConeGeometry(0.014, 0.045, 4), '#3d3a3a', 0, 0.262, 0.172, 1, 1, 1, Math.PI / 2)  // bec
        piece(new THREE.BoxGeometry(0.075, 0.018, 0.12), '#4b5160', 0, 0.17, -0.16, 1, 1, 1, -0.35)      // queue
        piece(new THREE.CylinderGeometry(0.008, 0.008, 0.09, 4), '#c06a68', 0.03, 0.045, 0.0)            // pattes
        piece(new THREE.CylinderGeometry(0.008, 0.008, 0.09, 4), '#c06a68', -0.03, 0.045, 0.0)
        const corps = mergeGeometries(morceaux)
        corps.computeBoundingSphere()

        // une aile : plaque en éventail, attachée à l'épaule (x = 0), vers +x ; l'autre aile est la même, miroir
        const aile = new THREE.BoxGeometry(0.22, 0.014, 0.12)
        aile.translate(0.11, 0, 0)
        const c = new THREE.Color('#7d8595')
        const n = aile.attributes.position.count
        const tab = new Float32Array(n * 3)
        for(let i = 0; i < n; i++)
            tab.set([ c.r, c.g, c.b ], i * 3)
        aile.setAttribute('color', new THREE.BufferAttribute(tab, 3))
        aile.deleteAttribute('uv')
        return { corps, aile }
    }

    setPigeons()
    {
        const { corps, aile } = this.geometriePigeon()
        const materiau = new MeshDefaultMaterial({ colorNode: attribute('color', 'vec3') })
        const total = GROUPES.reduce((s, g) => s + g.n, 0)
        this.corps = new THREE.InstancedMesh(corps, materiau, total)
        this.ailes = new THREE.InstancedMesh(aile, materiau, total * 2)
        for(const m of [ this.corps, this.ailes ])
        {
            m.name = 'pigeons'
            m.frustumCulled = false
            m.castShadow = true
            m.receiveShadow = false
            m.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
            this.game.scene.add(m)
        }

        this.groupes = GROUPES.map((g) => ({ ...g, etat: 'sol', minuteur: 0, oiseaux: [] }))
        let k = 0
        for(const g of this.groupes)
            for(let i = 0; i < g.n; i++)
            {
                const a = (i / g.n) * Math.PI * 2 + Math.random()
                const r = 0.4 + Math.random() * 0.8
                const o = {
                    index: k++,
                    p: new THREE.Vector3(g.x + Math.cos(a) * r, 0.02, g.z + Math.sin(a) * r),
                    v: new THREE.Vector3(),
                    cap: Math.random() * Math.PI * 2,
                    cible: null,
                    phase: Math.random() * 10,
                    picore: 0,
                    vole: false,
                    visible: true,
                }
                g.oiseaux.push(o)
            }
        this.m4 = new THREE.Matrix4()
        this.q = new THREE.Quaternion()
        this.e = new THREE.Euler(0, 0, 0, 'YXZ')
        this.s = new THREE.Vector3(1, 1, 1)
        this.zero = new THREE.Matrix4().makeScale(0, 0, 0)

        // bruitage : un battement d'ailes, des souffles de bruit filtré en rafale
        Sons.recettes.envolPigeons ??= function(t, niveau = 1)
        {
            for(let k = 0; k < 14; k++)
                this.souffle(t + k * 0.055 + Math.random() * 0.02, { filtre: 'bandpass', freq: 700 + Math.random() * 900, q: 0.9, duree: 0.05, niveau: 0.06 * niveau * (1 - k / 16), attaque: 0.003 })
        }
    }

    envol(g, depuis)
    {
        g.etat = 'envol'
        g.minuteur = 0
        for(const o of g.oiseaux)
        {
            const dx = o.p.x - depuis.x
            const dz = o.p.z - depuis.z
            const d = Math.hypot(dx, dz) || 1
            const a = Math.atan2(dz, dx) + (Math.random() - 0.5) * 1.2
            const vh = 2.6 + Math.random() * 1.6
            o.v.set(Math.cos(a) * vh, 2.4 + Math.random() * 1.4, Math.sin(a) * vh)
            o.vole = true
            o.retard = Math.random() * 0.25
            void d
        }
        const sons = this.game.sons ?? this.game.audio?.sons
        const j = this.joueur()
        const dist = Math.hypot(j.p.x - g.x, j.p.z - g.z)
        sons?.jouer('envolPigeons', Math.max(0.25, 1 - dist / 14))
    }

    retour(g)
    {
        g.etat = 'retour'
        g.minuteur = 0
        const a0 = Math.random() * Math.PI * 2
        for(const o of g.oiseaux)
        {
            const a = Math.random() * Math.PI * 2
            const r = 0.4 + Math.random() * 0.8
            o.sol = new THREE.Vector3(g.x + Math.cos(a) * r, 0.02, g.z + Math.sin(a) * r)
            const ad = a0 + (Math.random() - 0.5) * 0.8
            o.depart = new THREE.Vector3(o.sol.x + Math.cos(ad) * 14, 9 + Math.random() * 3, o.sol.z + Math.sin(ad) * 14)
            o.p.copy(o.depart)
            o.duree = 2.6 + Math.random() * 0.8
            o.visible = true
            o.vole = true
        }
    }

    majPigeons(dt)
    {
        const j = this.joueur()
        const reduits = this.reduits
        const t = this.temps
        for(const g of this.groupes)
        {
            g.minuteur += dt
            const d = Math.hypot(j.p.x - g.x, j.p.z - g.z)
            const peur = j.voiture ? (j.v > 1 ? PEUR_VOITURE : 3.5) : PEUR_PIETON + Math.min(2, j.v * 0.5)
            if(g.etat === 'sol' && d < peur && !reduits)
                this.envol(g, j.p)
            else if(g.etat === 'envol' && g.minuteur > 4.5)
            {
                g.etat = 'parti'
                g.minuteur = 0
                g.attente = RETOUR[0] + Math.random() * (RETOUR[1] - RETOUR[0])
                for(const o of g.oiseaux)
                    o.visible = false
            }
            else if(g.etat === 'parti' && g.minuteur > g.attente && d > peur + 7)
                this.retour(g)
            else if(g.etat === 'retour' && g.minuteur > 3.6)
            {
                g.etat = 'sol'
                for(const o of g.oiseaux)
                {
                    o.vole = false
                    o.p.copy(o.sol)
                }
            }

            for(const o of g.oiseaux)
            {
                let tangage = 0
                let battement = 0
                if(g.etat === 'sol')
                {
                    // marche à petits pas et picore
                    o.phase += dt
                    if(!o.cible || o.p.distanceTo(o.cible) < 0.05)
                    {
                        if(Math.random() < dt * 0.6 && !reduits)
                        {
                            const a = Math.random() * Math.PI * 2
                            const r = Math.random() * 1.2
                            o.cible = new THREE.Vector3(g.x + Math.cos(a) * r, 0.02, g.z + Math.sin(a) * r)
                        }
                        // picorer : le corps bascule vers l'avant, deux ou trois coups
                        tangage = reduits ? 0 : Math.max(0, Math.sin(o.phase * 7)) * 0.45 * (Math.sin(o.phase * 0.9 + o.index) > 0.2 ? 1 : 0)
                    }
                    else
                    {
                        const dx = o.cible.x - o.p.x
                        const dz = o.cible.z - o.p.z
                        const l = Math.hypot(dx, dz)
                        const pas = Math.min(l, dt * 0.35)
                        o.p.x += dx / l * pas
                        o.p.z += dz / l * pas
                        o.cap = Math.atan2(dx, dz)
                        tangage = Math.abs(Math.sin(o.phase * 14)) * 0.12
                        o.p.y = 0.02
                    }
                }
                else if(g.etat === 'envol')
                {
                    if(g.minuteur > o.retard)
                    {
                        o.v.y += dt * 2.2
                        o.p.addScaledVector(o.v, dt)
                        o.cap = Math.atan2(o.v.x, o.v.z)
                        tangage = -0.5
                        battement = Math.sin((t + o.index) * 26) * 0.9
                    }
                }
                else if(g.etat === 'retour')
                {
                    const f = Math.min(1, g.minuteur / o.duree)
                    const e = 1 - (1 - f) * (1 - f)
                    o.p.lerpVectors(o.depart, o.sol, e)
                    o.p.y = o.sol.y + (o.depart.y - o.sol.y) * (1 - e) * (1 - e)
                    o.cap = Math.atan2(o.sol.x - o.depart.x, o.sol.z - o.depart.z)
                    tangage = f < 0.85 ? -0.2 : 0.3
                    battement = f < 0.85 ? Math.sin((t + o.index) * 9) * 0.35 + 0.2 : Math.sin((t + o.index) * 30) * 0.9
                    if(f >= 1)
                        o.vole = false
                }

                if(!o.visible)
                {
                    this.corps.setMatrixAt(o.index, this.zero)
                    this.ailes.setMatrixAt(o.index * 2, this.zero)
                    this.ailes.setMatrixAt(o.index * 2 + 1, this.zero)
                    continue
                }
                this.e.set(tangage, o.cap, 0)
                this.q.setFromEuler(this.e)
                this.m4.compose(o.p, this.q, this.s)
                this.corps.setMatrixAt(o.index, this.m4)
                if(o.vole)
                {
                    for(const cote of [ 1, -1 ])
                    {
                        // l'aile part de l'épaule et bat autour de l'axe du corps
                        this.e.set(tangage, o.cap, cote * battement)
                        this.q.setFromEuler(this.e)
                        const epaule = new THREE.Vector3(cote * 0.06, 0.19, 0.0).applyQuaternion(this.q).add(o.p)
                        this.s.set(cote, 1, 1)
                        this.m4.compose(epaule, this.q, this.s)
                        this.ailes.setMatrixAt(o.index * 2 + (cote > 0 ? 0 : 1), this.m4)
                    }
                    this.s.set(1, 1, 1)
                }
                else
                {
                    this.ailes.setMatrixAt(o.index * 2, this.zero)
                    this.ailes.setMatrixAt(o.index * 2 + 1, this.zero)
                }
            }
        }
        this.corps.instanceMatrix.needsUpdate = true
        this.ailes.instanceMatrix.needsUpdate = true
    }

    // ------------------------------------------------------------------ feuilles de platane

    setFeuilles()
    {
        this.platanes = references('platane')
            .map((r) => r.position)
            .filter((p) => p.x > X0 - 6 && p.x < X1 + 6 && p.z > Z0 - 6 && p.z < Z1 + 6)
        this.prochaineFeuille = 2
        this.vFeuille = new THREE.Vector3()
    }

    majFeuilles(dt)
    {
        if(this.reduits || !this.platanes.length || !this.game.effets?.morceau)
            return
        const j = this.joueur()
        if(j.p.x < X0 - 10 || j.p.x > X1 + 10 || j.p.z < Z0 - 10 || j.p.z > Z1 + 10)
            return
        this.prochaineFeuille -= dt
        if(this.prochaineFeuille > 0)
            return
        this.prochaineFeuille = 0.9 + Math.random() * 1.8
        // un platane pas trop loin du joueur
        const proches = this.platanes.filter((p) => Math.hypot(p.x - j.p.x, p.z - j.p.z) < 22)
        if(!proches.length)
            return
        const arbre = proches[Math.floor(Math.random() * proches.length)]
        const a = Math.random() * Math.PI * 2
        const r = 0.8 + Math.random() * 2
        const pos = new THREE.Vector3(arbre.x + Math.cos(a) * r, arbre.y + 3.6 + Math.random() * 1.8, arbre.z + Math.sin(a) * r)
        this.vFeuille.set((Math.random() - 0.5) * 0.6 + 0.4, -0.2, (Math.random() - 0.5) * 0.6)
        const c = new THREE.Color(COULEURS_FEUILLES[Math.floor(Math.random() * COULEURS_FEUILLES.length)])
        this.game.effets.morceau('feuille', pos, this.vFeuille, [ c.r, c.g, c.b ], 7 + Math.random() * 3, arbre.y + 0.04)
    }

    // ------------------------------------------------------------------ faisceaux du panneau du CV

    setFaisceaux()
    {
        // mêmes cotes que blender/place.py (panneau_cv) : repère du panneau, x le long de l'affiche, y vers sa
        // face nord, z vers le haut ; puis tourné de l'angle du panneau et posé à sa place
        const a = layout.affiches?.cv
        if(!a)
            return
        const rz = a.angle * Math.PI / 180
        const W = 7.5, zb = 1.34, H = 5.0
        const z_proj = zb + H + 0.36 + 0.1 + 0.19
        const versMonde = (x, y, z) => new THREE.Vector3(a.x + x * Math.cos(rz) - y * Math.sin(rz), z, a.z - (x * Math.sin(rz) + y * Math.cos(rz)))
        const morceaux = []
        for(const cote of [ -1, 1 ])
            for(const xx of [ -W / 3, 0, W / 3 ])
            {
                const sommet = versMonde(xx, cote * 1.05, z_proj)
                const cible = versMonde(xx, cote * 0.17, zb + H * 0.42)
                const axe = cible.clone().sub(sommet)
                const longueur = axe.length()
                // cône ouvert, pointe au projecteur ; la tache sur l'affiche fait ~2,6 m de large
                const g = new THREE.ConeGeometry(1.3, longueur, 18, 1, true)
                g.translate(0, - longueur / 2, 0)        // pointe en (0, 0, 0), base vers -y
                const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, -1, 0), axe.normalize())
                g.applyQuaternion(q)
                g.translate(sommet.x, sommet.y, sommet.z)
                // distance relative à la pointe (0 → 1), pour faire naître le faisceau en douceur
                const pos = g.attributes.position
                const t = new Float32Array(pos.count)
                for(let i = 0; i < pos.count; i++)
                    t[i] = Math.min(1, new THREE.Vector3().fromBufferAttribute(pos, i).distanceTo(sommet) / longueur)
                g.setAttribute('loin', new THREE.BufferAttribute(t, 1))
                g.deleteAttribute('uv')
                morceaux.push(g)
            }
        const geometrie = mergeGeometries(morceaux)
        const allumage = this.game.halos?.allumage ?? uniform(0)
        const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide })
        m.blending = THREE.AdditiveBlending
        m.outputNode = Fn(() =>
        {
            const loin = attribute('loin', 'float')
            // bords du cône estompés : on regarde la surface de biais là où le faisceau est mince
            const vue = cameraPosition.sub(positionWorld).normalize()
            const face = dot(normalWorld, vue).abs()
            const coeur = face.pow(1.5)
            const naissance = smoothstep(0.0, 0.35, loin).mul(smoothstep(1.0, 0.8, loin))
            const force = coeur.mul(naissance).mul(allumage).mul(0.075)
            return vec4(vec3(1.0, 0.78, 0.5).mul(force), 1)
        })()
        m.userData.prevent = true
        this.faisceaux = new THREE.Mesh(geometrie, m)
        this.faisceaux.name = 'faisceauxCv'
        this.faisceaux.frustumCulled = true
        this.faisceaux.renderOrder = 5
        this.game.scene.add(this.faisceaux)
    }

    // ------------------------------------------------------------------ boucle

    update()
    {
        const dt = Math.min(0.05, this.game.ticker.delta)
        this.temps += dt
        if(this.groupes)
            this.majPigeons(dt)
        this.majFeuilles(dt)
        if(this.faisceaux)
            this.faisceaux.visible = (this.game.halos?.allumage?.value ?? 0) > 0.01 && this.game.halos?.salle === null
    }
}
