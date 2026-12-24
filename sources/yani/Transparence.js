import * as THREE from 'three/webgpu'
import { cameraPosition, dot, float, floor, fract, max, screenCoordinate, uniform, vec2, vec3 } from 'three/tsl'
import { Game } from '../Game/Game.js'

/**
 * Le décor ne masque plus le joueur (Yani, sprint 6, suite) : en vue derrière le personnage comme en poursuite.
 *
 * Le rayon de View.js arrête la caméra devant les corps physiques. Mais beaucoup de décor n'a pas de collision
 * (lettres de l'arche, auvents, enseignes, troncs, branches, panneaux) : la caméra passait derrière ou dedans,
 * et une lettre pouvait remplir la moitié de l'écran. Plutôt qu'un rayon contre des milliers de triangles,
 * le matériau commun (MeshDefaultMaterial) écarte en trame les pixels :
 * - tout près de la caméra (une sphère, plus petite si la caméra est serrée contre le joueur) ;
 * - dans un tube autour de la ligne caméra → joueur, sans toucher au joueur lui-même : une boîte autour de
 *   lui (le piéton, ou la voiture dans son axe) reste intacte.
 * La trame (un pixel sur deux ou plus, selon la distance) laisse deviner l'objet sans le cacher tout à fait
 * au bord. Les ombres ne changent pas (passe d'ombre à part). Rien en vue du dessus, en cinématique ni en salle.
 * Le sol (Floor.js), le sol lointain et l'eau ne sont pas concernés.
 */
export class Transparence
{
    constructor()
    {
        this.game = Game.getInstance()

        this.force = uniform(0)
        this.sujet = uniform(new THREE.Vector3(0, -100, 0))
        this.pied = uniform(-100)
        this.marge = uniform(1.3)
        // boîte protégée autour du joueur : demi-longueur (dans l'axe « avant »), demi-largeur, hauteur
        this.avant = uniform(new THREE.Vector3(1, 0, 0))
        this.boite = uniform(new THREE.Vector3(0.55, 0.55, 2))
        this.rayonProche = uniform(0.05)
        this.rayonAxe = uniform(0.85)
    }

    /** vrai (bool TSL) quand le pixel doit être écarté */
    ecarte(position)
    {
        const axe = this.sujet.sub(cameraPosition)
        const long = axe.length().max(0.01)
        const dir = axe.div(long)
        const rel = position.sub(cameraPosition)
        const t = rel.dot(dir)
        const ecart = rel.sub(dir.mul(t)).length()

        // tube caméra → sujet
        const dansAxe = t.smoothstep(0.1, 0.6).mul(t.smoothstep(long.add(0.6), long))
        const axeFondu = ecart.smoothstep(this.rayonAxe, this.rayonAxe.mul(0.55)).mul(dansAxe)

        // sphère autour de la caméra
        const d = rel.length()
        const procheFondu = d.smoothstep(this.rayonProche, this.rayonProche.mul(0.55))

        // le sol du joueur et ce qui est plus bas ne bougent pas
        const audessus = position.y.smoothstep(this.pied.add(0.15), this.pied.add(0.45))

        // le joueur lui-même : hors de sa boîte seulement (35 cm de fondu)
        const relSujet = position.sub(this.sujet)
        const avant = this.avant
        const lateral = vec3(avant.z.negate(), 0, avant.x)
        const dehors = max(
            relSujet.dot(avant).abs().sub(this.boite.x),
            relSujet.dot(lateral).abs().sub(this.boite.y),
            position.y.sub(this.pied.add(this.boite.z))
        )
        const protege = dehors.smoothstep(0, 0.35)

        const fondu = axeFondu.max(procheFondu).mul(audessus).mul(protege).mul(this.force)
        // trame : bruit entrelacé sur les pixels de l'écran (stable d'une image à l'autre)
        const trame = fract(float(52.9829189).mul(fract(dot(floor(screenCoordinate.xy), vec2(0.06711056, 0.00583715)))))
        return trame.lessThan(fondu.mul(0.92))
    }

    /** appelé par View.js après le calcul de la caméra basse */
    update(view)
    {
        const tps = view.tps
        const salle = this.game.salle?.batiment
        const force = salle ? 0 : tps.force * (1 - (view.cinematic?.progress ?? 0))
        this.force.value = force
        if(force <= 0.001)
            return
        const aPied = !!this.game.pieton?.actif
        const camera = view.camera.position
        if(aPied)
        {
            const p = this.game.pieton.position
            this.sujet.value.set(p.x, p.y + 1.1, p.z)
            this.pied.value = p.y - 0.05
            this.marge.value = 1.1
            this.avant.value.set(1, 0, 0)
            this.boite.value.set(0.55, 0.55, 2.0)
        }
        else
        {
            const p = this.game.physicalVehicle.position
            this.sujet.value.set(p.x, p.y + 0.5, p.z)
            this.pied.value = p.y - 0.7
            this.marge.value = 2.9
            const f = this.game.physicalVehicle.forward
            this.avant.value.set(f.x, 0, f.z).normalize()
            // la voiture fait 4 à 5 m de long, 2 de large
            this.boite.value.set(2.5, 1.25, 1.9)
        }
        const distance = camera.distanceTo(this.sujet.value)
        // jamais 0 : le fondu diviserait par zéro et tout le décor partirait en trame, caméra serrée contre un mur
        this.rayonProche.value = THREE.MathUtils.clamp(distance - this.marge.value - 0.3, 0.05, 2.6)
    }
}
