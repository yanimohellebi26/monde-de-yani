import * as THREE from 'three/webgpu'
import { color, float, Fn, instancedDynamicBufferAttribute, mix, texture, uniform, uv, vec2, vec3, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'

/**
 * Effets visuels (sprint 4) : ils ne sont plus dessinés en shader à la main, ils viennent de Blender.
 *
 * Yani : « les halos lumineux (autour de la voiture par exemple) et les effets spéciaux programmés avec beaucoup
 * d'IA doivent être refaits avec un vrai outil fait pour ça ». L'outil retenu est Blender (Cycles, sur RunPod) :
 * blender/effets.py rend des textures et des planches d'animation (flipbooks) avec de vrais volumes, et modélise
 * les confettis, les feuilles et les pétales. Ici, on ne fait que les afficher :
 *
 * - Lot : des sprites instanciés (SpriteNodeMaterial, une seule passe de dessin par lot) qui lisent une texture
 *   ou une planche 4×4. Les couleurs restent sous le seuil du bloom (1) : plus de lueur fluo qui bave.
 * - lueurs : halos doux des lampadaires la nuit, des phares de la voiture, impacts du LiDAR ;
 * - fumee : bouffées volumiques (drift, turbo, poussière du klaxon), éclairées comme le décor (jour, nuit) ;
 * - etincelles : traits de braise du mini-turbo, orientés dans le sens du mouvement à l'écran ;
 * - onde : anneau de poussière au sol (klaxon), planche de 16 images ;
 * - confettis, feuilles, pétales : les maillages de Blender, instanciés, éclairés, qui tournoient en tombant.
 */

const DOSSIER = 'yani/effets/'
const TMP = new THREE.Vector3()
const TMP2 = new THREE.Vector3()
const M = new THREE.Matrix4()
const Q = new THREE.Quaternion()
const E = new THREE.Euler()
const S = new THREE.Vector3()

/** couleurs mates des confettis (palette, cases 167 à 191) */
const CONFETTIS = [ '#c87650', '#c99a3e', '#8aa38a', '#7f9cc0', '#d9a0a6', '#efe2c4', '#a94a3c' ]

class Lot
{
    /**
     * n sprites ; grille = 1 (une image) ou 4 (planche 4×4) ; masque : la texture est en niveaux de gris (alpha = r) ;
     * eclaire : la couleur suit la lumière du jour (fumée), sinon elle est propre (lueurs) ; additif : mélange additif
     */
    constructor(game, carte, n, { grille = 1, masque = false, eclaire = false, additif = false, ordre = 3 } = {})
    {
        this.n = n
        this.libre = 0
        const attribut = (taille) =>
        {
            const a = new THREE.InstancedBufferAttribute(new Float32Array(n * taille), taille)
            a.setUsage(THREE.DynamicDrawUsage)
            return a
        }
        this.pos = attribut(3)
        this.taille = attribut(1)
        this.rot = attribut(1)
        this.teinte = attribut(4)
        this.image = attribut(1)

        const materiau = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false })
        if(additif)
            materiau.blending = THREE.AdditiveBlending
        materiau.positionNode = instancedDynamicBufferAttribute(this.pos)
        materiau.scaleNode = instancedDynamicBufferAttribute(this.taille)
        materiau.rotationNode = instancedDynamicBufferAttribute(this.rot)
        const teinte = instancedDynamicBufferAttribute(this.teinte)
        const image = instancedDynamicBufferAttribute(this.image)
        const g = float(grille)
        const k = image.floor()
        const uvImage = uv().add(vec2(k.mod(g), g.sub(1).sub(k.div(g).floor()))).div(g)
        const tx = texture(carte, uvImage)
        const lumiere = eclaire ? game.lighting.colorUniform.mul(game.lighting.intensityUniform).mul(0.75).min(1.0) : vec3(1)
        materiau.colorNode = masque ? teinte.rgb.mul(lumiere) : tx.rgb.mul(teinte.rgb).mul(lumiere)
        materiau.opacityNode = masque ? tx.r.mul(teinte.a) : tx.a.mul(teinte.a)
        materiau.fog = false

        this.sprite = new THREE.Sprite(materiau)
        this.sprite.count = n
        this.sprite.frustumCulled = false
        this.sprite.renderOrder = ordre
        game.scene.add(this.sprite)
        this.particules = []
    }

    /** écrit un sprite : i, position, taille, rotation, couleur [r, g, b, a], image */
    ecrire(i, p, taille, rot, c, image = 0)
    {
        this.pos.array[i * 3] = p.x
        this.pos.array[i * 3 + 1] = p.y
        this.pos.array[i * 3 + 2] = p.z
        this.taille.array[i] = taille
        this.rot.array[i] = rot
        this.teinte.array.set(c, i * 4)
        this.image.array[i] = image
    }

    sale()
    {
        this.pos.needsUpdate = this.taille.needsUpdate = this.rot.needsUpdate = this.teinte.needsUpdate = this.image.needsUpdate = true
    }

    /** particules qui vivent seules à partir de l'indice « debut » */
    animer(dt, debut, camera)
    {
        let vivantes = 0
        for(let i = debut; i < this.n; i++)
        {
            const p = this.particules[i - debut]
            if(!p || p.vie <= 0)
            {
                if(this.taille.array[i] !== 0)
                    this.taille.array[i] = 0
                continue
            }
            vivantes++
            p.vie -= dt
            const k = Math.min(1, 1 - p.vie / p.duree)
            p.v.y -= p.gravite * dt
            p.v.multiplyScalar(Math.max(0, 1 - p.frein * dt))
            p.p.addScaledVector(p.v, dt)
            let rot = p.rot + p.spin * k
            if(p.etire && camera)
            {
                // un trait suit sa vitesse à l'écran
                TMP.copy(p.v).transformDirection(camera.matrixWorldInverse)
                rot = Math.atan2(TMP.y, TMP.x) - Math.PI / 2
            }
            const taille = p.taille[0] + (p.taille[1] - p.taille[0]) * Math.sqrt(k)
            const a = p.couleur[3] * (k < 0.12 ? k / 0.12 : 1) * (1 - k) ** p.fondu
            this.ecrire(i, p.p, p.vie > 0 ? taille : 0, rot, [ p.couleur[0], p.couleur[1], p.couleur[2], a ], p.images ? Math.min(p.images - 1, Math.floor(k * p.images)) : 0)
        }
        return vivantes
    }
}

export class Effets
{
    constructor()
    {
        this.game = Game.getInstance()
        const charger = (nom) =>
        {
            const t = new THREE.TextureLoader().load(`${DOSSIER}${nom}.webp?cb=${__EMPREINTE__}`)
            t.colorSpace = THREE.NoColorSpace
            t.generateMipmaps = true
            return t
        }
        this.textures = {}
        for(const nom of [ 'halo', 'fumee', 'onde', 'etincelle', 'lidar' ])
            this.textures[nom] = charger(nom)
        this.textures.fumee.colorSpace = THREE.SRGBColorSpace
        this.textures.onde.colorSpace = THREE.SRGBColorSpace
        // l'éventail du LiDAR est vu en biais : filtrage anisotrope pour garder ses points nets
        this.textures.lidar.anisotropy = 8

        this.allumage = this.game.halos?.allumage ?? uniform(0)
        this.ralenti = 1

        this.setLueurs()
        this.setFumee()
        this.setEtincelles()
        this.setOndes()
        this.setModeles()

        this.game.ticker.events.on('tick', () => this.update(), 8)
    }

    // ------------------------------------------------------------------ lueurs : lampes, phares, LiDAR

    setLueurs()
    {
        // fixes : une lueur par lampadaire et par lanterne, posée une fois (allumée avec l'éclairage)
        const fixes = []
        const vitres = []
        const pole = this.game.world.poleLights
        if(pole?.glass)
            vitres.push([ pole.glass, 1.9, [ 1.0, 0.78, 0.52 ] ])
        for(const [ mesh, taille, c ] of vitres)
        {
            mesh.geometry.computeBoundingBox()
            const centre = mesh.geometry.boundingBox.getCenter(new THREE.Vector3())
            for(let i = 0; i < mesh.count; i++)
            {
                mesh.getMatrixAt(i, M)
                fixes.push({ p: centre.clone().applyMatrix4(M).applyMatrix4(mesh.matrixWorld), taille, c })
            }
        }
        this.nFixes = fixes.length
        // dynamiques : 4 phares, 13 impacts du LiDAR
        this.lueurs = new Lot(this.game, this.textures.halo, this.nFixes + 20, { masque: true, additif: true, ordre: 4 })
        fixes.forEach((f, i) => this.lueurs.ecrire(i, f.p, f.taille, 0, [ ...f.c, 0 ]))
        this.lueursFixes = fixes
        this.lueursForce = -1
        this.lueurs.sale()
    }

    majLueurs()
    {
        const L = this.lueurs
        // force de la nuit : 0 le jour, 0,55 au plus (sous le seuil du bloom, même à deux lueurs qui se croisent)
        const force = this.allumage.value * 0.5
        if(Math.abs(force - this.lueursForce) > 0.002)
        {
            this.lueursForce = force
            this.lueursFixes.forEach((f, i) => { L.teinte.array[i * 4 + 3] = force })
            L.teinte.needsUpdate = true
        }

        // phares de la voiture, la nuit : deux lueurs devant, à la hauteur des optiques
        let j = this.nFixes
        const vv = this.game.world.visualVehicle
        const phares = this.phares(vv)
        // allumées avec les phares de la voiture conduite (Phares.js : tombée de la nuit, pas à pied ni en salle)
        const nuit = this.game.phares ? this.game.phares.force.value : this.allumage.value
        const voiture = !this.game.pieton?.actif && !this.game.salle?.batiment
        for(let k = 0; k < 2; k++)
        {
            if(phares && voiture && nuit > 0.01)
            {
                TMP.copy(phares.local[k]).applyMatrix4(phares.mesh.matrixWorld)
                L.ecrire(j, TMP, 1.05, 0, [ 1.0, 0.93, 0.8, 0.42 * nuit ])
            }
            else
                L.taille.array[j] = 0
            j++
        }
        // impacts du LiDAR (Autopilote.js renseigne lidarImpacts)
        const impacts = this.game.autopilote?.lidarImpacts
        for(let k = 0; k < 13; k++)
        {
            const imp = impacts?.[k]
            if(imp && this.game.autopilote?.actif)
                L.ecrire(j, imp, imp.taille ?? 0.45, 0, [ 0.72, 0.9, 0.92, imp.force ?? 0.35 ])
            else
                L.taille.array[j] = 0
            j++
        }
        L.sale()
    }

    /** les deux optiques avant de la voiture visible (repère local du maillage « headlights ») */
    phares(vv)
    {
        const chassis = vv?.parts?.chassis
        if(!chassis)
            return null
        if(this._phares?.chassis === chassis)
            return this._phares.mesh ? this._phares : null
        let mesh = null
        chassis.traverse((o) => { if(!mesh && o.isMesh && /^headlights/i.test(o.name)) mesh = o })
        this._phares = { chassis, mesh }
        if(!mesh)
            return null
        mesh.geometry.computeBoundingBox()
        const b = mesh.geometry.boundingBox
        const c = b.getCenter(new THREE.Vector3())
        const ecart = (b.max.z - b.min.z) / 2 - 0.08
        this._phares = { chassis, mesh, local: [ new THREE.Vector3(b.max.x + 0.06, c.y, c.z - ecart), new THREE.Vector3(b.max.x + 0.06, c.y, c.z + ecart) ] }
        return this._phares
    }

    // ------------------------------------------------------------------ fumée et étincelles

    setFumee()
    {
        this.fumee = new Lot(this.game, this.textures.fumee, 140, { grille: 4, eclaire: true, ordre: 3 })
        this.fumee.particules = []
        this.fumeeIndex = 0
    }

    setEtincelles()
    {
        this.etincelles = new Lot(this.game, this.textures.etincelle, 90, { masque: true, additif: true, ordre: 4 })
        this.etincellesIndex = 0
    }

    static SORTES = {
        // fumée blanche du drift : la bouffée occupe 40 % de son image, le sprite va de 1 à 3,6 m ; elle monte doucement
        fumee: { lot: 'fumee', duree: [ 0.9, 1.4 ], taille: [ 1.0, 3.6 ], couleur: [ 1, 1, 1, 0.7 ], vitesse: [ 0.7, 0.7, 0.7 ], gravite: -0.35, frein: 1.2, images: 16, fondu: 1.2 },
        // bouffée du mini-turbo, plus dense et plus courte
        turbo: { lot: 'fumee', duree: [ 0.55, 0.9 ], taille: [ 0.8, 2.6 ], couleur: [ 0.92, 0.9, 0.88, 0.7 ], vitesse: [ 1.2, 0.8, 1.2 ], gravite: -0.4, frein: 2.5, images: 16, fondu: 1 },
        // poussière soulevée par l'onde du klaxon
        poussiere: { lot: 'fumee', duree: [ 0.7, 1.0 ], taille: [ 1.2, 3.2 ], couleur: [ 0.96, 0.9, 0.8, 0.45 ], vitesse: [ 5, 0.6, 5 ], gravite: -0.2, frein: 3.2, images: 16, fondu: 1.3 },
        // étincelles du mini-turbo : palier 1 blanc bleuté, palier 2 orangé, sans saturation
        bleue: { lot: 'etincelles', duree: [ 0.22, 0.38 ], taille: [ 0.5, 0.28 ], couleur: [ 0.78, 0.88, 1.0, 0.8 ], vitesse: [ 2.6, 2.2, 2.6 ], gravite: 9, frein: 0.5, etire: true, fondu: 1 },
        orange: { lot: 'etincelles', duree: [ 0.24, 0.42 ], taille: [ 0.55, 0.3 ], couleur: [ 1.0, 0.78, 0.5, 0.85 ], vitesse: [ 3.0, 2.6, 3.0 ], gravite: 9, frein: 0.5, etire: true, fondu: 1 },
    }

    /** une particule : sorte (fumee, turbo, poussiere, bleue, orange), position, direction de recul (facultative) */
    emettre(sorte, position, recul = null, force = 1)
    {
        const s = Effets.SORTES[sorte]
        const lot = this[s.lot]
        const cle = s.lot + 'Index'
        const i = this[cle]
        this[cle] = (i + 1) % lot.n
        let p = lot.particules[i]
        if(!p)
            p = lot.particules[i] = { p: new THREE.Vector3(), v: new THREE.Vector3() }
        p.duree = s.duree[0] + Math.random() * (s.duree[1] - s.duree[0])
        p.vie = p.duree
        p.p.set(position.x, position.y + 0.1, position.z)
        p.v.set((Math.random() - 0.5) * s.vitesse[0], Math.random() * s.vitesse[1], (Math.random() - 0.5) * s.vitesse[2]).multiplyScalar(force)
        if(recul)
            p.v.addScaledVector(recul, -s.vitesse[0] * 0.45)
        p.taille = s.taille
        p.couleur = s.couleur
        p.gravite = s.gravite
        p.frein = s.frein
        p.images = s.images
        p.etire = s.etire
        p.fondu = s.fondu
        p.rot = Math.random() * Math.PI * 2
        p.spin = (Math.random() - 0.5) * 1.2
        lot.actif = true
        return p
    }

    // ------------------------------------------------------------------ onde du klaxon

    setOndes()
    {
        const geometrie = new THREE.PlaneGeometry(2, 2)
        geometrie.rotateX(-Math.PI / 2)
        this.ondes = []
        const lumiere = this.game.lighting.colorUniform.mul(this.game.lighting.intensityUniform).mul(0.75).min(1.0)
        for(let i = 0; i < 3; i++)
        {
            const image = uniform(0)
            const opacite = uniform(0)
            const g = float(4)
            const uvImage = uv().add(vec2(image.mod(g), g.sub(1).sub(image.div(g).floor()))).div(g)
            const tx = texture(this.textures.onde, uvImage)
            const materiau = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false })
            materiau.polygonOffset = true
            materiau.polygonOffsetFactor = -3
            materiau.polygonOffsetUnits = -3
            materiau.outputNode = vec4(tx.rgb.mul(color('#f3e6cf')).mul(lumiere), tx.a.mul(opacite).mul(1.6).min(1)) // l'alpha de la planche plafonne à 0,6
            materiau.fog = false
            const mesh = new THREE.Mesh(geometrie, materiau)
            mesh.visible = false
            mesh.frustumCulled = false
            mesh.renderOrder = 2
            this.game.scene.add(mesh)
            // Yani : la poussière crème se perdait sur le sol ocre de la place. Un liseré de terre sombre, mat,
            // un peu plus large, la détache du sol sans rien d'émissif (même planche, teinte brun foncé)
            const materiauOmbre = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false })
            materiauOmbre.polygonOffset = true
            materiauOmbre.polygonOffsetFactor = -2
            materiauOmbre.polygonOffsetUnits = -2
            materiauOmbre.outputNode = vec4(color('#4a3020').mul(lumiere), tx.a.mul(opacite).mul(0.9).min(0.55))
            materiauOmbre.fog = false
            const ombre = new THREE.Mesh(geometrie, materiauOmbre)
            ombre.scale.setScalar(1.09)
            ombre.frustumCulled = false
            ombre.renderOrder = 1
            mesh.add(ombre)
            this.ondes.push({ mesh, image, opacite, t: 1, rayon: 8 })
        }
    }

    /** anneau de poussière au sol, de rayon final « rayon », en « duree » secondes ; quelques bouffées autour */
    onde(position, rayon = 8, duree = 0.7)
    {
        const o = this.ondes.reduce((a, b) => (a.t > b.t ? a : b))
        o.t = 0
        o.duree = duree
        o.rayon = rayon
        o.mesh.position.set(position.x, position.y - 0.7, position.z)
        o.mesh.scale.setScalar(rayon * 1.05)
        o.mesh.visible = true
        for(let k = 0; k < 10; k++)
        {
            const a = k / 10 * Math.PI * 2
            TMP.set(position.x + Math.cos(a) * 1.4, position.y - 0.75, position.z + Math.sin(a) * 1.4)
            const p = this.emettre('poussiere', TMP)
            p.v.set(Math.cos(a) * 7, 0.4, Math.sin(a) * 7)
        }
    }

    majOndes(dt)
    {
        for(const o of this.ondes)
        {
            if(o.t >= 1)
                continue
            o.t = Math.min(1, o.t + dt / o.duree)
            o.image.value = Math.min(15, Math.floor(o.t * 16))
            o.opacite.value = 0.95 * (o.t < 0.08 ? o.t / 0.08 : 1)
            if(o.t >= 1)
                o.mesh.visible = false
        }
    }

    // ------------------------------------------------------------------ confettis, feuilles, pétales

    setModeles()
    {
        this.morceaux = []
        const url = `yani/effets-draco.glb?cb=${__EMPREINTE__}`
        this.game.resourcesLoader.load([ [ 'effets', url, 'gltf' ] ]).then(({ effets }) =>
        {
            const geo = {}
            effets.scene.traverse((o) =>
            {
                if(o.isMesh)
                {
                    o.updateWorldMatrix(true, false)
                    geo[o.name] = o.geometry.clone().applyMatrix4(new THREE.Matrix4().makeRotationFromQuaternion(o.getWorldQuaternion(new THREE.Quaternion())))
                }
            })
            this.groupes = {}
            const creer = (nom, geometries, n, echelle) =>
            {
                const couleurs = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3)
                const teinte = instancedDynamicBufferAttribute(couleurs)
                const materiau = new MeshDefaultMaterial({ colorNode: teinte, side: THREE.DoubleSide, hasWater: false, hasLightBounce: false, hasDropShadows: false, hasCoreShadows: false })
                const meshes = geometries.filter(Boolean).map((g) =>
                {
                    const mesh = new THREE.InstancedMesh(g, materiau, n)
                    mesh.frustumCulled = false
                    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
                    M.makeScale(0, 0, 0)
                    for(let i = 0; i < n; i++)
                        mesh.setMatrixAt(i, M)
                    mesh.count = 0
                    this.game.scene.add(mesh)
                    return mesh
                })
                this.groupes[nom] = { meshes, couleurs, n, echelle, liste: [], index: 0 }
            }
            creer('confettis', [ geo.confettiCarre, geo.confettiRond, geo.serpentin ], 140, 0.13)
            creer('feuille', [ geo.feuille ], 70, 0.22)
            creer('petale', [ geo.petale ], 70, 0.16)
        }).catch((e) => console.warn('Effets > modèles des effets absents', e))
    }

    /** un morceau (confetti, feuille ou pétale) ; couleur : [r, g, b] linéaire */
    morceau(groupe, position, vitesse, couleur, duree, sol = position.y - 0.1)
    {
        const G = this.groupes?.[groupe]
        if(!G)
            return
        const total = G.n * G.meshes.length
        const i = G.index
        G.index = (i + 1) % total
        let m = G.liste[i]
        if(!m)
            m = G.liste[i] = { p: new THREE.Vector3(), v: new THREE.Vector3(), r: new THREE.Euler(), w: new THREE.Vector3() }
        m.p.copy(position)
        m.v.copy(vitesse)
        m.r.set(Math.random() * 6.3, Math.random() * 6.3, Math.random() * 6.3)
        m.w.set((Math.random() - 0.5) * 9, (Math.random() - 0.5) * 9, (Math.random() - 0.5) * 9)
        m.vie = m.duree = duree
        m.sol = sol
        m.phase = Math.random() * 6.3
        const mesh = G.meshes[i % G.meshes.length]
        const j = Math.floor(i / G.meshes.length)
        G.couleurs.array.set(couleur, j * 3)
        G.couleurs.needsUpdate = true
        G.actif = true
    }

    /** gerbe de confettis : centre au sol, rayon et hauteur de la gerbe (CarFoot.js) */
    confettis(centre, rayon = 5, hauteur = 7, nombre = 120)
    {
        for(let k = 0; k < nombre; k++)
        {
            const a = Math.random() * Math.PI * 2
            const r = Math.random() * rayon * 0.35
            TMP.set(centre.x + Math.cos(a) * r, (centre.y ?? 0) + 0.8, centre.z + Math.sin(a) * r)
            const h = Math.sqrt(2 * 9.8 * hauteur) * (0.65 + Math.random() * 0.4)
            TMP2.set(Math.cos(a) * rayon * (0.3 + Math.random() * 0.5), h, Math.sin(a) * rayon * (0.3 + Math.random() * 0.5))
            const c = new THREE.Color(CONFETTIS[k % CONFETTIS.length])
            this.morceau('confettis', TMP, TMP2, [ c.r, c.g, c.b ], 3.5 + Math.random() * 2, (centre.y ?? 0) + 0.02)
        }
    }

    /** une feuille rousse ou un pétale soulevé par une roue (Conduite.js) */
    feuillage(sorte, position, recul)
    {
        const automne = [ '#b8652e', '#c99a3e', '#a94a3c', '#c87650' ]
        const sakura = [ '#d9a0a6', '#efd3d3', '#e4b5bb' ]
        const liste = sorte === 'feuille' ? automne : sakura
        const c = new THREE.Color(liste[Math.floor(Math.random() * liste.length)])
        TMP.set(position.x, position.y + 0.1, position.z)
        TMP2.set((Math.random() - 0.5) * 1.8, 1.4 + Math.random() * 1.6, (Math.random() - 0.5) * 1.8)
        if(recul)
            TMP2.addScaledVector(recul, -0.9)
        this.morceau(sorte === 'feuille' ? 'feuille' : 'petale', TMP, TMP2, [ c.r, c.g, c.b ], 1.6 + Math.random() * 1.2)
    }

    majModeles(dt)
    {
        if(!this.groupes)
            return
        const t = this.game.ticker.elapsed
        for(const G of Object.values(this.groupes))
        {
            if(!G.actif)
                continue
            let vivantes = 0
            const compte = G.meshes.map(() => 0)
            for(let i = 0; i < G.liste.length; i++)
            {
                const m = G.liste[i]
                const mesh = G.meshes[i % G.meshes.length]
                const j = Math.floor(i / G.meshes.length)
                if(!m || m.vie <= 0)
                {
                    continue
                }
                m.vie -= dt
                vivantes++
                compte[i % G.meshes.length] = Math.max(compte[i % G.meshes.length], j + 1)
                // chute freinée par l'air, avec un balancement de feuille morte
                m.v.y -= 9.8 * dt
                const frein = m.v.y < 0 ? 3.2 : 0.6
                m.v.multiplyScalar(Math.max(0, 1 - frein * dt))
                m.v.y = Math.max(m.v.y, -1.6)
                m.p.addScaledVector(m.v, dt)
                m.p.x += Math.sin(t * 2.3 + m.phase) * 0.6 * dt
                m.p.z += Math.cos(t * 1.9 + m.phase) * 0.6 * dt
                if(m.p.y < m.sol)
                {
                    m.p.y = m.sol
                    m.v.set(0, 0, 0)
                    m.w.multiplyScalar(0.9)
                }
                m.r.x += m.w.x * dt
                m.r.y += m.w.y * dt
                m.r.z += m.w.z * dt
                const k = m.vie / m.duree
                const e = G.echelle * Math.min(1, k * 4)
                Q.setFromEuler(m.r)
                S.setScalar(m.vie > 0 ? e : 0)
                M.compose(m.p, Q, S)
                mesh.setMatrixAt(j, M)
            }
            G.meshes.forEach((mesh, k) =>
            {
                mesh.count = Math.max(mesh.count, compte[k])
                mesh.instanceMatrix.needsUpdate = true
            })
            if(!vivantes)
            {
                G.actif = false
                G.meshes.forEach((mesh) => { mesh.count = 0 })
            }
        }
    }

    // ------------------------------------------------------------------ boucle

    update()
    {
        // ralenti : 1 en jeu ; les outils de capture le baissent pour photographier un effet bref
        const dt = this.game.ticker.delta * this.ralenti
        const camera = this.game.view.camera
        this.majLueurs()
        for(const lot of [ this.fumee, this.etincelles ])
        {
            if(!lot.actif)
                continue
            const vivantes = lot.animer(dt, 0, camera)
            lot.sale()
            if(!vivantes)
                lot.actif = false
        }
        this.majOndes(dt)
        this.majModeles(dt)
    }
}
