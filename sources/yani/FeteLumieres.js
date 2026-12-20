import * as THREE from 'three/webgpu'
import { cameraPosition, color, cross, dFdx, dFdy, Fn, hash, If, mix, positionWorld, sin, texture, uniform, vec2, vec3, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import layout from '../../blender/layout.json'

/**
 * Fête des Lumières : à la nuit tombée, des projections lentes sur quelques façades, clin d'œil au 8 décembre
 * à Lyon. Et des lumignons (petites bougies dans un verre) aux fenêtres de quelques bâtiments.
 *
 * Projections. Le moteur n'a qu'une lumière directionnelle : un projecteur est donc calculé dans le matériau
 * du décor (MeshDefaultMaterial appelle noeud(), comme pour les halos de Halos.js). Pour chaque projecteur,
 * une boîte devant la façade : tout ce qui est dedans et tourné vers le projecteur reçoit sa lumière, la
 * pierre, les colonnes, les marches, la voiture qui passe ou le piéton. La lumière multiplie la couleur
 * propre de la surface, comme une vraie lumière : un mur blanc la prend franchement, un mur bleu nuit à
 * peine, et le relief garde ses ombres (face tournée de biais = moins de lumière).
 *
 * Pour que ça ressemble à une projection et pas à du néon :
 * - des couleurs passées (ambre, rose corail, lavande, bleu glacier, vert d'eau, or pâle), qui défilent
 *   lentement d'un bord à l'autre de la façade ;
 * - des motifs flous (scripts/fete_motifs.py : soierie de canut, vitrail, rubans, lucioles, rosace), un
 *   grain qui casse les aplats, des bords et un faisceau qui s'adoucissent ;
 * - des tableaux qui tiennent 10 s, puis un balayage de 3 s qui passe au suivant ;
 * - jamais au-dessus du seuil du bloom : la surface éclairée est plafonnée à PLAFOND.
 * Le jour, ou dans une salle, tout le calcul est sauté (force nulle).
 *
 * « Mouvements réduits » : les projections restent, figées (ni défilement, ni balayage, ni scintillement).
 *
 * Lumignons : matériaux lumignonVerre et lumignonFlamme, posés par blender/batiments.py sur l'appui de
 * quelques fenêtres. Éteints le jour (la flamme disparaît), ils s'allument avec les lampadaires.
 */

const PLAFOND = 0.9
const DOUX = 0.18 // part du bord de l'image qui s'estompe

// couleurs passées des projections (sRGB) : elles défilent dans cet ordre
const PALETTE = [ '#f2a65a', '#e2747e', '#b07ad8', '#5e9de0', '#62c2a2', '#e8bf5c', '#e07aa6', '#7f8ce6' ]

// tableaux : poids des motifs (soierie, vitrail, rubans, lucioles)
const TABLEAUX = {
    soierie: [ 1, 0, 0, 0.25 ],
    vitrail: [ 0, 1, 0, 0 ],
    rubans: [ 0, 0, 1, 0.3 ],
    lucioles: [ 0, 0, 0.15, 1 ],
}
// la nuit est courte (une minute environ) : quatre à cinq tableaux par nuit
const TENUE = 10
const BALAYAGE = 3

const HAUT = new THREE.Vector3(0, 1, 0)

/** une façade de bâtiment (layout.json) : centre, axes et taille de la zone éclairée */
function facade(id, face, { hauteur, bas = 0.3, avant = 2.4, arriere = 0.5, marge = 0.4, decalage = 0, ...reste } = {})
{
    const b = layout.buildings.find((b) => b.id === id)
    const a = THREE.MathUtils.degToRad(b.angle)
    // repère du bâtiment dans le jeu (blender/batiments.py, Bat.monde) : x local → droite, y local → -avant
    const droiteLocale = new THREE.Vector3(Math.cos(a), 0, Math.sin(a))
    const avantLocal = new THREE.Vector3(- Math.sin(a), 0, Math.cos(a))
    const [ normale, droite, demi, recul ] = {
        front: [ avantLocal, droiteLocale, b.w / 2, b.d / 2 ],
        back: [ avantLocal.clone().negate(), droiteLocale.clone().negate(), b.w / 2, b.d / 2 ],
        left: [ droiteLocale.clone().negate(), avantLocal, b.d / 2, b.w / 2 ],
        right: [ droiteLocale, avantLocal.clone().negate(), b.d / 2, b.w / 2 ],
    }[face]
    const centre = new THREE.Vector3(b.x, (bas + hauteur) / 2, b.z)
        .addScaledVector(normale, recul)
        .addScaledVector(droite, decalage)
    return { nom: `${id}-${face}`, centre, normale, droite, haut: HAUT.clone(), demiL: demi + marge, demiH: (hauteur - bas) / 2, avant, arriere, ...reste }
}

// Les projecteurs. echelle : taille d'une répétition du motif, en mètres. phase : décalage des couleurs et du
// programme, pour que deux façades voisines ne montrent pas la même chose. force : selon la clarté de la pierre.
const P = layout.portal
const R = { x: 4.0, z: 8.6, r: 3.6 } // ROSACE de blender/place.py
const PROJECTEURS = [
    // l'arche de la place, côté place (pierre bleue : il lui faut plus de lumière)
    { nom: 'arche', centre: new THREE.Vector3(P.x, 2.9, P.z), normale: new THREE.Vector3(0, 0, - 1), droite: new THREE.Vector3(- 1, 0, 0), haut: HAUT.clone(), demiL: 5.0, demiH: 2.9, avant: 1.2, arriere: 0.5, echelle: 2.2, phase: 0.0, force: 1.25, programme: [ 'soierie', 'rubans', 'vitrail', 'lucioles' ] },
    // la rosace du sol de la place, vue d'un projecteur haut placé : la grande rose tourne lentement
    { nom: 'rosace', sol: true, centre: new THREE.Vector3(R.x, 0, R.z), normale: HAUT.clone(), droite: new THREE.Vector3(1, 0, 0), haut: new THREE.Vector3(0, 0, - 1), demiL: R.r + 1.6, demiH: R.r + 1.6, avant: 2.2, arriere: 0.6, echelle: 1, phase: 0.35, force: 0.8, programme: [ 'lucioles' ] },
    // le cinéma, mur qui regarde la place
    facade('cine', 'right', { hauteur: 6.2, echelle: 3.2, phase: 0.55, force: 0.8, programme: [ 'vitrail', 'lucioles', 'soierie', 'rubans' ] }),
    // le musée : le portique (colonnes, entablement, fronton) comme la cathédrale Saint-Jean
    facade('musee', 'front', { hauteur: 8.6, avant: 3.4, arriere: 0.4, marge: 0.8, echelle: 2.6, phase: 0.2, force: 0.7, programme: [ 'soierie', 'vitrail', 'rubans', 'lucioles' ] }),
    // les écrits, façade
    facade('ecrits', 'front', { hauteur: 5.4, echelle: 2.4, phase: 0.75, force: 1.0, programme: [ 'rubans', 'soierie', 'lucioles', 'vitrail' ] }),
]

export class FeteLumieres
{
    constructor()
    {
        this.game = Game.getInstance()

        this.force = uniform(0)    // 0 le jour (tout est sauté), 1 la nuit
        this.temps = uniform(0)    // horloge des projections (figée en mouvements réduits)
        this.vacille = uniform(0)  // horloge des flammes (figée aussi)
        this.horloge = 0

        this.motifs = new THREE.TextureLoader().load('yani/fete/motifs.webp')
        this.motifs.colorSpace = THREE.NoColorSpace
        this.motifs.generateMipmaps = false
        this.motifs.minFilter = THREE.LinearFilter
        this.motifs.magFilter = THREE.LinearFilter

        // palette : une rangée de texels, en valeurs linéaires, filtrée et répétée (le défilement boucle)
        const data = new Uint8Array(PALETTE.length * 4)
        const c = new THREE.Color()
        PALETTE.forEach((hex, i) =>
        {
            c.set(hex)
            data.set([ c.r * 255, c.g * 255, c.b * 255, 255 ].map(Math.round), i * 4)
        })
        this.palette = new THREE.DataTexture(data, PALETTE.length, 1)
        this.palette.wrapS = THREE.RepeatWrapping
        this.palette.magFilter = THREE.LinearFilter
        this.palette.minFilter = THREE.LinearFilter
        this.palette.needsUpdate = true

        this.projecteurs = PROJECTEURS.map((p, i) =>
        {
            const lumiere = p.normale.clone().addScaledVector(HAUT, p.sol ? 0 : 0.35).normalize()
            return {
                ...p,
                lumiere,
                actuel: uniform(new THREE.Vector4(...TABLEAUX[p.programme[0]])),
                suivant: uniform(new THREE.Vector4(...TABLEAUX[p.programme[1 % p.programme.length]])),
                bascule: uniform(- 1),
                // chaque façade commence son programme à un moment différent
                decalage: i * 3.7,
            }
        })

        this.game.ticker.events.on('tick', () => this.update(), 9)
    }

    get reduits()
    {
        return !!this.game.conduite?.reduits
    }

    // ----------------------------------------------------------------- matériau du décor

    /** ajoute la lumière des projecteurs (appelé par MeshDefaultMaterial, après les halos) */
    noeud(sortie, base, position)
    {
        return Fn(() =>
        {
            const lumiere = vec3(0).toVar()
            // condition sur un uniforme : le jour, tout le bloc est sauté
            If(this.force.greaterThan(0.001), () =>
            {
                // normale de la face, en coordonnées du monde, tirée des dérivées de la position (le décor est à
                // facettes) et tournée vers la caméra. La normale reçue du matériau n'est pas dans ce repère :
                // une façade tournée vers -x ou -z ne s'éclairait pas.
                const normale = cross(dFdx(position), dFdy(position)).normalize().toVar()
                normale.assign(normale.dot(cameraPosition.sub(position)).lessThan(0).select(normale.negate(), normale))
                for(const p of this.projecteurs)
                {
                    const d = position.sub(vec3(p.centre.x, p.centre.y, p.centre.z))
                    const su = d.dot(vec3(p.droite.x, p.droite.y, p.droite.z)).div(p.demiL)
                    const sv = d.dot(vec3(p.haut.x, p.haut.y, p.haut.z)).div(p.demiH)
                    const prof = d.dot(vec3(p.normale.x, p.normale.y, p.normale.z))
                    const dedans = su.abs().lessThan(1)
                        .and(sv.abs().lessThan(1))
                        .and(prof.greaterThan(- p.arriere))
                        .and(prof.lessThan(p.avant))
                    If(dedans, () =>
                    {
                        lumiere.addAssign(this.projection(p, su, sv, prof, normale))
                    })
                }
            })
            // la lumière prend la couleur de la surface, mais un mur bleu nuit la renvoie quand même un peu :
            // sans ce fond neutre, une projection sur le cobalt des façades ne se verrait pas
            const ajout = base.mul(0.6).add(0.22).mul(lumiere).mul(this.force)
            // jamais au-dessus du seuil du bloom (une surface déjà plus claire, une lampe, reste telle quelle)
            return sortie.add(ajout).min(sortie.max(PLAFOND))
        })()
    }

    projection(p, su, sv, prof, normale)
    {
        const t = this.temps
        // bords de l'image et de la boîte, adoucis
        const bord = su.abs().smoothstep(1 - DOUX, 1).oneMinus().mul(sv.abs().smoothstep(1 - DOUX, 1).oneMinus())
        const profondeur = prof.smoothstep(p.avant * 0.55, p.avant).oneMinus().mul(prof.smoothstep(- p.arriere, - p.arriere * 0.4))
        // une face tournée vers le projecteur prend toute la lumière, une face de biais moins, un dos rien
        const incidence = normale.dot(vec3(p.lumiere.x, p.lumiere.y, p.lumiere.z)).max(0).pow(1.4)
        // le faisceau est plus fort au milieu
        const faisceau = su.mul(su).add(sv.mul(sv)).mul(- 0.45).add(1)

        // coordonnées sur la façade, en mètres
        const mx = su.mul(p.demiL)
        const my = sv.mul(p.demiH)

        // grain et lucioles (carré de droite de l'atlas) : les lucioles montent lentement
        const uvB = vec2(mx, my.sub(t.mul(0.09))).div(p.echelle * 1.4).fract().mul(vec2(0.49, 0.98)).add(vec2(0.505, 0.01))
        const droite = texture(this.motifs, uvB).level(0)
        const grain = droite.g

        let motif
        if(p.sol)
        {
            // la rosace : une seule, qui tourne sur elle-même (carré de droite, canal bleu), et des lucioles
            const a = t.mul(0.035)
            const ca = a.cos()
            const sa = a.sin()
            const r = vec2(su.mul(ca).sub(sv.mul(sa)), su.mul(sa).add(sv.mul(ca)))
            const uvR = r.mul(0.5).add(0.5).clamp(0.005, 0.995).mul(vec2(0.5, 1)).add(vec2(0.5, 0))
            const rose = texture(this.motifs, uvR).level(0).b
            motif = rose.mul(0.85).add(droite.r.mul(0.35)).min(1)
        }
        else
        {
            // motifs qui se répètent (carré de gauche) : un balancement lent, pas une rotation continue
            const a = sin(t.mul(0.045).add(p.phase * 6.28)).mul(0.22)
            const ca = a.cos()
            const sa = a.sin()
            const g = vec2(mx.mul(ca).sub(my.mul(sa)), mx.mul(sa).add(my.mul(ca)).add(t.mul(0.05)))
            const uvA = g.div(p.echelle).fract().mul(vec2(0.49, 0.98)).add(vec2(0.005, 0.01))
            const gauche = texture(this.motifs, uvA).level(0)
            const m = vec4(gauche.r, gauche.g, gauche.b, droite.r)
            // balayage : le front passe d'un bord à l'autre, un peu irrégulier (le grain le déforme)
            const front = su.mul(0.5).add(0.5).mul(0.78).add(grain.mul(0.22))
            const passe = front.smoothstep(p.bascule.sub(0.12), p.bascule.add(0.12)).oneMinus()
            motif = mix(m.dot(p.actuel), m.dot(p.suivant), passe).min(1)
        }

        // couleur : la palette défile lentement d'un bord à l'autre
        // et chaque partie claire du motif (une cellule de vitrail, une rosace) prend une teinte voisine
        const teinte = texture(this.palette, vec2(t.mul(0.011).add(su.mul(0.16)).add(motif.mul(0.3)).add(p.phase), 0.5)).rgb

        const intensite = motif.mul(0.96).add(0.04).mul(grain.mul(0.35).add(0.8))
        return teinte.mul(intensite).mul(bord).mul(profondeur).mul(incidence).mul(faisceau).mul(p.force)
    }

    // ----------------------------------------------------------------- lumignons

    /** matériaux des lumignons (appelé par creerMateriauxYani) */
    creerMateriaux(materials)
    {
        const game = this.game
        const allumage = game.halos?.allumage ?? uniform(0)
        // chaque lumignon vacille à son rythme : un hasard tiré de sa position
        const graine = hash(positionWorld.x.mul(13.7).add(positionWorld.z.mul(7.3)).floor())
        const vacille = sin(this.vacille.mul(9.0).add(graine.mul(40))).mul(sin(this.vacille.mul(5.7).add(graine.mul(17)))).mul(0.12).add(0.9)

        const finir = (couleur) =>
        {
            couleur.assign(game.fog.strength.mix(couleur, game.fog.color))
            const sortie = vec4(couleur, 1)
            sortie.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, sortie))
            return sortie
        }

        // verre : ambré et sombre le jour ; la nuit, la bougie l'éclaire du dedans
        const verre = new THREE.MeshBasicNodeMaterial()
        verre.outputNode = Fn(() =>
        {
            const couleur = mix(color('#8a5a3a'), color('#f0a764').mul(vacille).mul(0.88), allumage).toVar()
            return finir(couleur)
        })()
        verre.fog = false
        verre.userData.prevent = true
        materials.save('lumignonVerre', verre)

        // flamme : invisible le jour, blanc chaud la nuit (sous le seuil du bloom)
        const flamme = new THREE.MeshBasicNodeMaterial()
        flamme.outputNode = Fn(() =>
        {
            allumage.lessThan(0.3).discard()
            const couleur = color('#ffe7bd').mul(vacille.mul(0.98)).toVar()
            return finir(couleur)
        })()
        flamme.fog = false
        flamme.userData.prevent = true
        materials.save('lumignonFlamme', flamme)
    }

    // ----------------------------------------------------------------- chaque image

    update()
    {
        const halos = this.game.halos
        // dans une salle, les projecteurs du dehors n'ont rien à éclairer
        const cible = halos && halos.salle === null ? halos.allumage.value : 0
        // la fête suit l'état « nuit » du cycle (intervalle « eclairage », Halos.js), pas une heure : elle
        // apparaît en deux secondes environ après les lampadaires et s'éteint avec eux
        this.force.value = THREE.MathUtils.smoothstep(cible, 0.35, 1)

        if(this.force.value <= 0.001 || this.reduits)
            return

        const dt = this.game.ticker.delta
        this.horloge += dt
        this.temps.value = this.horloge
        this.vacille.value = this.horloge

        const periode = TENUE + BALAYAGE
        for(const p of this.projecteurs)
        {
            const n = p.programme.length
            if(n < 2)
                continue
            const t = this.horloge + p.decalage
            const k = Math.floor(t / periode)
            const dans = t - k * periode
            const actuel = TABLEAUX[p.programme[k % n]]
            const suivant = TABLEAUX[p.programme[(k + 1) % n]]
            p.actuel.value.set(...actuel)
            p.suivant.value.set(...suivant)
            // pendant la tenue, le front est avant le bord gauche ; pendant le balayage, il traverse la façade
            p.bascule.value = dans < TENUE ? - 0.3 : THREE.MathUtils.lerp(- 0.3, 1.3, (dans - TENUE) / BALAYAGE)
        }
    }
}
