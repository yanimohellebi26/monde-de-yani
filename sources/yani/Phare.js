import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { InteractivePoints } from '../Game/InteractivePoints.js'
import { t } from './langue.js'
import layout from '../../blender/layout.json'

/**
 * Le sommet du phare. Le passeport plein (dix tampons), la porte du phare s'ouvre ; « Monter au phare » mène à
 * la galerie, sous la lanterne (11 m), le temps d'un fondu : un ascenseur. La caméra monte le long du fût, puis
 * fait le tour de l'archipel depuis la galerie. On peut ensuite marcher sur la galerie, et « Redescendre ».
 * Un succès (« phare ») et un onzième tampon, hors compte, sur la page de garde du passeport.
 *
 * Le phare est sur l'îlot chargé à la demande (Archipel.js) : on attend que sa zone existe pour poser les points.
 * Le battant de la porte, les repères et les collisions de la galerie viennent de blender/archipel.py.
 */

// hauteur de l'œil sur la galerie (plancher à 11,1 m)
const OEIL = 12.8
const OUVERTURE = - 1.6     // le battant s'ouvre vers l'extérieur (radians)
const BALAYAGE = 1.2        // demi-angle balayé depuis la galerie (radians)

export class Phare
{
    constructor(passeport)
    {
        this.game = Game.getInstance()
        this.passeport = passeport
        this.zone = null
        this.ouverture = 0
        this.cible = 0
        this.panorama = null
        this.enHaut = false

        const ilot = layout.archipel?.ilots?.find((i) => i.id === 'no')
        if(!ilot?.phare)
            return
        this.centre = new THREE.Vector3(ilot.phare.x, 0, ilot.phare.z)
        // la porte regarde l'esplanade (blender/archipel.py, phare())
        this.dehors = new THREE.Vector3(ilot.esplanade.x - ilot.phare.x, 0, ilot.esplanade.z - ilot.phare.z).normalize()

        this.game.ticker.events.on('tick', () => this.update(), 15)
    }

    /** position du joueur, à pied ou en voiture */
    joueur()
    {
        const game = this.game
        return game.pieton?.actif ? game.pieton.position : game.player?.position
    }

    /** passeport plein : la porte s'ouvrira dès qu'on la verra */
    deverrouiller()
    {
        this.cible = 1
        this.game.interactivePoints.needsTest = true
    }

    update()
    {
        const archipel = this.game.archipel
        if(!this.zone)
        {
            const zone = archipel?.zones?.get('phare')
            if(zone)
                this.installer(zone)
            return
        }

        // la porte : elle s'ouvre quand on approche (on la voit pivoter), pas pendant qu'on est dans une salle
        if(this.passeport.complet)
            this.cible = 1
        if(this.porte && this.ouverture !== this.cible)
        {
            const p = this.joueur()
            const proche = p && Math.hypot(p.x - this.centre.x, p.z - this.centre.z) < 45 && !this.game.salle?.batiment
            if(proche || this.cible < this.ouverture)
            {
                const pas = this.game.ticker.delta / 1.4
                this.ouverture = this.cible > this.ouverture ? Math.min(this.cible, this.ouverture + pas) : Math.max(this.cible, this.ouverture - pas)
                if(this.ouverture > 0 && this.ouverture - pas <= 0)
                    this.game.sons?.jouer('porte')
                this.poserPorte()
            }
        }

        // sur la galerie ? (on peut en redescendre par le point, ou en tombant, ou par la carte)
        const p = this.joueur()
        if(this.enHaut && (!p || p.y < 6 || !this.game.pieton?.actif))
            this.enHaut = false
        // contre le garde-corps, le piéton se croit coincé au bord d'une falaise (11 m de vide devant) et
        // saute tout seul (Pieton.js, « coince ») : pas de saut automatique sur la galerie
        if(this.enHaut && this.game.pieton)
            this.game.pieton.coince = 0

        this.updatePanorama()
    }

    installer(zone)
    {
        this.zone = zone
        const refs = zone.references.items
        this.porte = refs.get('porteBattant')?.[0] ?? null
        this.base = this.porte?.quaternion.clone()

        // repères de blender/archipel.py ; à défaut (ancien modèle), calculés depuis le layout
        const devant = refs.get('portePhare')?.[0]?.position.clone() ?? this.centre.clone().addScaledVector(this.dehors, 3.4).setY(0.3)
        const sommet = refs.get('sommetPhare')?.[0]?.position.clone() ?? this.centre.clone().addScaledVector(this.dehors, 2.05).setY(11.4)
        this.devant = devant
        this.sommetPos = sommet
        this.galerie = !!refs.get('sommetPhare')

        this.ouverture = this.cible = this.passeport.complet ? 1 : 0
        this.poserPorte()

        const points = this.game.interactivePoints
        const avant = points.items.length
        const boutons = [
            () => { this.game.inputs.interactiveButtons.addItems(['interact']) },
            () => { this.game.inputs.interactiveButtons.removeItems(['interact']) },
            () => { this.game.inputs.interactiveButtons.removeItems(['interact']) },
        ]
        const auSol = () =>
        {
            const p = this.joueur()
            return this.game.archipel?.etat === 'complet' && !this.game.salle?.batiment && !!p && p.y < 4
        }

        // porte fermée : elle dit ce qu'il manque et ouvre le passeport
        const ferme = points.create(
            devant.clone().setY(1.3),
            t({ fr: 'Porte du phare', en: 'Lighthouse door' }),
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () =>
            {
                this.game.inputs.interactiveButtons.clearItems()
                const reste = 10 - this.passeport.nombre
                this.game.pieton?.montrerIndice(t({
                    fr: `Fermée. Il manque ${reste} tampon${reste > 1 ? 's' : ''} au passeport`,
                    en: `Locked. Your passport needs ${reste} more stamp${reste > 1 ? 's' : ''}`,
                }), 3)
                this.passeport.ouvrir()
            },
            ...boutons
        )
        ferme.rayon = 2.4
        ferme.disponible = () => auSol() && !this.passeport.complet

        const monter = points.create(
            devant.clone().setY(1.3),
            t({ fr: 'Monter au phare', en: 'Climb the lighthouse' }),
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () => this.monter(),
            ...boutons
        )
        monter.rayon = 2.6
        monter.disponible = () => auSol() && this.passeport.complet && this.galerie

        // contre la porte de la lanterne, pas au-dessus du piéton : la caméra, posée derrière lui sur la
        // galerie, est trop près pour un losange à hauteur de tête
        const lanterne = sommet.clone().sub(this.centre).setY(0).setLength(1.45).add(this.centre).setY(sommet.y + 0.5)
        const descendre = points.create(
            lanterne,
            t({ fr: 'Redescendre', en: 'Go back down' }),
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () => this.descendre(),
            ...boutons
        )
        descendre.rayon = 1.8
        descendre.disponible = () =>
        {
            const p = this.joueur()
            return this.game.archipel?.etat === 'complet' && !!this.game.pieton?.actif && !!p && p.y > 9 && !this.panorama
                && this.game.ticker.elapsed > (this.finPanorama ?? 0) + 1.5
        }
        this.points = [ ferme, monter, descendre ]

        // un point créé après l'ouverture du jeu naît caché : on le montre comme Archipel.js le fait pour le labo
        if(!points.temporaryHidden)
            for(const item of points.items.slice(avant))
                item.show()
        for(const item of points.items.slice(avant))
            item.group.rotation.y = this.game.view.spherical.theta
        points.needsTest = true
    }

    poserPorte()
    {
        if(!this.porte || !this.base)
            return
        // ouverture adoucie : le battant ralentit en fin de course
        const k = 1 - Math.pow(1 - this.ouverture, 3)
        this.porte.quaternion.copy(this.base).premultiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), OUVERTURE * k))
        this.porte.updateMatrix()
        this.porte.updateMatrixWorld(true)
    }

    // ------------------------------------------------------------------ monter, redescendre

    monter()
    {
        const game = this.game
        const pieton = game.pieton
        if(!pieton || !game.salle || game.salle.occupe)
            return
        game.inputs.interactiveButtons.clearItems()
        game.autopilote?.arreter?.()
        game.salle.transition(() =>
        {
            if(!pieton.actif)
                pieton.descendre(true)
            pieton.placer(this.sommetPos)
            // de dos à la lanterne, face à l'esplanade
            pieton.cap = Math.atan2(this.dehors.x, this.dehors.z)
            game.salle.recadrer()
            this.enHaut = true
            this.arrivee = this.sommetPos.clone()
        })
        // le fondu dure un quart de seconde : la caméra part ensuite
        setTimeout(() => this.lancerPanorama(), 320)
        setTimeout(() =>
        {
            game.achievements?.setProgress('phare', 1)
            this.passeport.sommet()
        }, 2800)
    }

    descendre()
    {
        const game = this.game
        const pieton = game.pieton
        if(!pieton || !game.salle || game.salle.occupe)
            return
        game.inputs.interactiveButtons.clearItems()
        this.finirPanorama()
        game.salle.transition(() =>
        {
            pieton.placer(this.devant.clone().setY(this.devant.y + 0.1))
            // face à la porte : en troisième personne, la caméra se met dans son dos, côté esplanade (de dos
            // à la porte, elle se collerait au mur du phare)
            pieton.cap = Math.atan2(- this.dehors.x, - this.dehors.z)
            game.salle.recadrer()
            if(game.view.tpsVoulu?.())
                game.view.recalerDerriere?.()
            this.enHaut = false
        })
    }

    // ------------------------------------------------------------------ la vue

    /**
     * La caméra monte le long du fût jusqu'à la galerie (2,6 s), passe sur la galerie, puis balaie l'île et
     * les îlots en 12 s (près de 200°, côté terre), l'œil à 12,8 m. Un pas ou un geste de déplacement rend la vue tout de suite.
     * Avec « mouvements réduits », pas de vol de caméra : on arrive en haut, la vue reste celle du jeu.
     */
    lancerPanorama()
    {
        const vue = this.game.view
        if(!vue.cinematic || this.game.accessibilite?.reduits || this.game.conduite?.reduits)
            return
        const c = this.centre
        const d = this.dehors
        const a0 = Math.atan2(d.z, d.x)
        // vers le centre de l'île principale
        const a1 = Math.atan2(- c.z, - c.x)
        const position = new THREE.Vector3()
        const cible = new THREE.Vector3()
        // le balayage part du côté le plus proche de la porte (là où l'on arrive)
        const ecart = (x) => Math.abs(Math.atan2(Math.sin(x - a0), Math.cos(x - a0)))
        const sens = ecart(a1 - BALAYAGE) <= ecart(a1 + BALAYAGE) ? 1 : - 1
        this.panorama = { debut: this.game.ticker.elapsed, a0, a1, sens, position, cible }
        this.calculerPanorama(0)
        vue.cinematic.start(position, cible)
    }

    calculerPanorama(temps)
    {
        const P = this.panorama
        const c = this.centre
        const lisse = (x) => x * x * (3 - 2 * x)
        const anneau = (a, r, y, v) => v.set(c.x + Math.cos(a) * r, y, c.z + Math.sin(a) * r)
        const MONTEE = 2.6, PASSAGE = 1.6, TOUR = 12

        // 1. le long du fût, depuis l'esplanade : de la porte jusqu'à la galerie
        const montee = (k, pos, vise) =>
        {
            const e = lisse(k)
            anneau(P.a1 - P.sens * BALAYAGE, 20 - 9 * e, 2.5 + e * 13, pos)
            vise.set(c.x, 2 + e * 10, c.z)
        }
        // 2. sur la galerie, le regard balaie l'archipel côté terre (côté mer, le brouillard ne montre rien),
        //    en plongée douce : l'œil suit la galerie, côté vide
        const tour = (k, pos, vise) =>
        {
            const a = P.a1 + P.sens * (lisse(k) * 2 - 1) * BALAYAGE
            anneau(a, 2.15, OEIL, pos)
            anneau(a, 32, - 2.5, vise)
        }
        if(temps < MONTEE)
            montee(temps / MONTEE, P.position, P.cible)
        else if(temps < MONTEE + PASSAGE)
        {
            const k = lisse((temps - MONTEE) / PASSAGE)
            const p1 = new THREE.Vector3(), v1 = new THREE.Vector3()
            const p2 = new THREE.Vector3(), v2 = new THREE.Vector3()
            montee(1, p1, v1)
            tour(0, p2, v2)
            P.position.lerpVectors(p1, p2, k)
            P.cible.lerpVectors(v1, v2, k)
        }
        else
            tour(Math.min(1, (temps - MONTEE - PASSAGE) / TOUR), P.position, P.cible)

        return temps < MONTEE + PASSAGE + TOUR
    }

    updatePanorama()
    {
        const P = this.panorama
        if(!P)
            return
        const vue = this.game.view
        const temps = this.game.ticker.elapsed - P.debut
        const encore = this.calculerPanorama(temps)
        // la cinématique lit sa position à chaque image (View.js) : on la déplace sur place
        vue.cinematic.position.copy(P.position)
        vue.cinematic.target.copy(P.cible)

        // un pas sur la galerie, un menu ou un panneau rendent la main
        const p = this.joueur()
        const bouge = p && this.arrivee && Math.hypot(p.x - this.arrivee.x, p.z - this.arrivee.z) > 0.35
        const ailleurs = !this.game.inputs.filters.has('wandering')
        if(!encore || bouge || ailleurs || !this.enHaut)
            this.finirPanorama()
    }

    finirPanorama()
    {
        if(!this.panorama)
            return
        this.panorama = null
        // la caméra revient derrière le piéton en traversant le losange « Redescendre » : on ne le montre
        // qu'une fois la caméra revenue
        this.finPanorama = this.game.ticker.elapsed
        // le piéton, de dos à la lanterne pendant le tour, se tourne dans le sens de la galerie : en troisième
        // personne, la caméra dans son dos suit la galerie. Face au vide ou face à la lanterne, elle se
        // collerait à lui (la lanterne derrière, ou le garde-corps de 1,8 m)
        const pieton = this.game.pieton
        if(this.enHaut && pieton?.actif && this.arrivee && pieton.position.distanceTo(this.arrivee) < 0.35)
        {
            pieton.cap = Math.atan2(this.dehors.z, - this.dehors.x)
            if(this.game.view.tpsVoulu?.())
                this.game.view.recalerDerriere?.()
        }
        this.game.view.cinematic?.end()
        this.game.interactivePoints.needsTest = true
        setTimeout(() => { this.game.interactivePoints.needsTest = true }, 1600)
        if(this.enHaut)
            this.game.pieton?.montrerIndice(t({ fr: 'La galerie fait le tour du phare', en: 'The gallery goes all the way round' }), 3)
    }
}
