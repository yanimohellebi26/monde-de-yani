import * as THREE from 'three/webgpu'
import { texture, uniform, vec2 } from 'three/tsl'
import gsap from 'gsap'
import { Game } from '../Game/Game.js'
import layout from '../../blender/layout.json'
import { Phares } from './Phares.js'

/**
 * Halos de lumière au sol et sur les murs : le moteur n'a qu'une lumière directionnelle, donc ni
 * lampadaire ni fenêtre n'éclaire rien. On peint leur lumière dans une carte vue du dessus
 * (scripts/lumieres.py → static/yani/lumieres/halos.webp) et chaque matériau l'ajoute à sa couleur.
 *
 * La carte a deux moitiés : à gauche l'extérieur (lampadaires, lanternes, fenêtres, enseignes), allumé
 * la nuit ; à droite l'intérieur des salles (lampes, néons, écrans), allumé quand on est dans une salle.
 */
const TAILLE_MONDE = layout.worldSize
const FORCE_NUIT = 1.25 // dehors, la nuit : assez pour réchauffer le sol sous les lampes sans délaver le bleu

export class Halos
{
    constructor()
    {
        this.game = Game.getInstance()
        // phares automatiques : leur lumière passe par noeud(), créée avant les matériaux
        this.game.phares = new Phares()

        this.carte = new THREE.TextureLoader().load('yani/lumieres/halos.webp')
        this.carte.flipY = false
        this.carte.colorSpace = THREE.SRGBColorSpace
        this.carte.generateMipmaps = false
        this.carte.minFilter = THREE.LinearFilter
        this.carte.magFilter = THREE.LinearFilter

        this.force = uniform(0)          // 0 le jour, FORCE_NUIT la nuit, la force de la salle dedans
        this.moitie = uniform(0)         // 0 : extérieur ; 0.5 : salles
        this.hauteur = uniform(9)        // au-dessus, la lumière s'éteint (les toits restent dans la nuit)
        this.allumage = uniform(0)       // lampes du dehors : 0 éteintes (jour), 1 allumées (Vitres.js : emissiveLanterne, emissiveVitre*)
        this.nuit = false
        this.salle = null

        // même signal que le verre des lampadaires : l'intervalle « eclairage » du cycle des jours
        this.game.dayCycles.events.on('eclairage', (allume) =>
        {
            this.nuit = allume
            this.appliquer(3)
        })
        this.nuit = this.game.dayCycles.intervalEvents.get('eclairage')?.inInterval ?? false
        this.appliquer(0)
    }

    /** ajoute la lumière des halos à une couleur : base = couleur propre de la surface */
    noeud(sortie, base, position)
    {
        const uv = vec2(position.x.div(TAILLE_MONDE).add(0.5).mul(0.5).add(this.moitie), position.z.div(TAILLE_MONDE).add(0.5))
        const lumiere = texture(this.carte, uv).rgb
        const attenuation = position.y.smoothstep(this.hauteur, 0.4)
        const resultat = sortie.add(base.mul(lumiere).mul(this.force.mul(attenuation)))
        // phares de la voiture, la nuit (sources/yani/Phares.js)
        return this.game.phares ? resultat.add(this.game.phares.noeud(base, position)) : resultat
    }

    /** en salle : la moitié « salles » de la carte, à la force voulue par la salle */
    entrer(force = 1)
    {
        this.salle = force
        this.appliquer(0)
    }

    sortir()
    {
        this.salle = null
        this.appliquer(0)
    }

    appliquer(duree)
    {
        const enSalle = this.salle !== null
        this.moitie.value = enSalle ? 0.5 : 0
        this.hauteur.value = enSalle ? 30 : 9
        const cible = enSalle ? this.salle : (this.nuit ? FORCE_NUIT : 0)
        gsap.killTweensOf(this.force)
        gsap.killTweensOf(this.allumage)
        if(duree === 0)
        {
            this.force.value = cible
            this.allumage.value = this.nuit ? 1 : 0
        }
        else
        {
            gsap.to(this.force, { value: cible, duration: duree, overwrite: true })
            gsap.to(this.allumage, { value: this.nuit ? 1 : 0, duration: duree, overwrite: true })
        }
    }
}
